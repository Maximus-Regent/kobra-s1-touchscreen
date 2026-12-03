#include <cerrno>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fcntl.h>
#include <new>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <unistd.h>

#include <drm/drm.h>
#include <drm/drm_fourcc.h>
#include <linux/dma-buf.h>
#include <linux/fb.h>
#include "rk-dma-heap.h"
#include "im2d.h"

#define API extern "C" __attribute__((visibility("default")))

static constexpr int width = 800;
static constexpr int height = 480;
static constexpr int stride = width * 4;
static constexpr int bytes = stride * height;
// Little-endian XRGB8888 uses the same byte lanes as BGRA8888. Treat X as
// alpha with blending off so a copy can also preserve the unused high byte.
static constexpr int format = RK_FORMAT_BGRA_8888;

struct kobra_rga {
    int src_fd = -1;
    int dst_fd[2] = {-1, -1};
    rga_buffer_handle_t src = 0;
    rga_buffer_handle_t dst[2] = {};
    unsigned char *pixels = nullptr;
    bool cpu_access = false;
    bool failed = false;
};

static int sync_cpu(int fd, uint64_t flags)
{
    dma_buf_sync sync = {flags};
    int ret;
    do {
        ret = ioctl(fd, DMA_BUF_IOCTL_SYNC, &sync);
    } while (ret < 0 && (errno == EINTR || errno == EAGAIN));
    return ret;
}

static int export_framebuffer(int drm, uint32_t fb_id)
{
    drm_mode_fb_cmd2 fb = {};
    drm_prime_handle prime = {};
    prime.flags = DRM_CLOEXEC | DRM_RDWR;
    prime.fd = -1;
    fb.fb_id = fb_id;
    if (ioctl(drm, DRM_IOCTL_MODE_GETFB2, &fb) == 0) {
        // A PRIME export starts at the GEM object base.
        if (fb.pixel_format == DRM_FORMAT_XRGB8888 && fb.width == width && fb.height == height &&
            fb.pitches[0] == stride && !fb.offsets[0] && !fb.modifier[0])
            prime.handle = fb.handles[0];
        else if (fb.handles[0]) {
            drm_gem_close gem = {fb.handles[0], 0};
            ioctl(drm, DRM_IOCTL_GEM_CLOSE, &gem);
        }
    } else if (errno == ENOTTY || errno == EINVAL) {
        // With GETFB on Linux 5.10 the caller establishes a linear zero-offset
        // layout: the Rockchip fbdev page or its own XRGB8888 dumb buffers.
        drm_mode_fb_cmd legacy = {};
        legacy.fb_id = fb_id;
        if (ioctl(drm, DRM_IOCTL_MODE_GETFB, &legacy) < 0)
            return -1;
        if (legacy.width == width && legacy.height == height && legacy.pitch == stride &&
            legacy.bpp == 32 && legacy.depth == 24)
            prime.handle = legacy.handle;
        else if (legacy.handle) {
            drm_gem_close gem = {legacy.handle, 0};
            ioctl(drm, DRM_IOCTL_GEM_CLOSE, &gem);
        }
    } else {
        return -1;
    }
    if (!prime.handle) {
        errno = ENOTSUP;
        return -1;
    }
    int result = ioctl(drm, DRM_IOCTL_PRIME_HANDLE_TO_FD, &prime);
    int error = errno;
    drm_gem_close gem = {prime.handle, 0};
    ioctl(drm, DRM_IOCTL_GEM_CLOSE, &gem);
    if (result < 0) {
        errno = error;
        return -1;
    }
    return prime.fd;
}

static int active_fb()
{
    int fbdev = open("/dev/fb0", O_RDONLY | O_CLOEXEC);
    if (fbdev < 0)
        return -1;
    fb_var_screeninfo var = {};
    fb_fix_screeninfo fix = {};
    bool valid = ioctl(fbdev, FBIOGET_VSCREENINFO, &var) == 0 &&
                 ioctl(fbdev, FBIOGET_FSCREENINFO, &fix) == 0 &&
                 strncmp(fix.id, "rockchipdrmfb", sizeof(fix.id)) == 0 &&
                 var.xres == width && var.yres == height &&
                 var.xres_virtual == width && var.yres_virtual == height &&
                 var.xoffset == 0 && var.yoffset == 0 && var.bits_per_pixel == 32 &&
                 fix.line_length == stride && fix.smem_len >= bytes &&
                 var.red.offset == 16 && var.green.offset == 8 && var.blue.offset == 0 &&
                 var.red.length == 8 && var.green.length == 8 && var.blue.length == 8;
    close(fbdev);
    if (!valid) {
        errno = ENOTSUP;
        return -1;
    }

    int drm = open("/dev/dri/card0", O_RDWR | O_CLOEXEC);
    if (drm < 0)
        return -1;
    uint32_t crtc_id = 0;
    drm_mode_card_res res = {};
    res.count_crtcs = 1;
    res.crtc_id_ptr = reinterpret_cast<uintptr_t>(&crtc_id);
    drm_mode_crtc crtc = {};
    int error = ENOTSUP;
    int exported = -1;
    if (ioctl(drm, DRM_IOCTL_MODE_GETRESOURCES, &res) < 0 || res.count_crtcs != 1)
        goto done;
    crtc.crtc_id = crtc_id;
    if (ioctl(drm, DRM_IOCTL_MODE_GETCRTC, &crtc) < 0 || !crtc.mode_valid ||
        crtc.x || crtc.y || crtc.mode.hdisplay != width || crtc.mode.vdisplay != height)
        goto done;
    exported = export_framebuffer(drm, crtc.fb_id);
    error = errno;
done:
    close(drm);
    if (exported < 0)
        errno = error;
    return exported;
}

static int alloc_source()
{
    int heap = open("/dev/rk_dma_heap/rk-dma-heap-cma", O_RDWR | O_CLOEXEC);
    if (heap < 0)
        return -1;
    rk_dma_heap_allocation_data request = {};
    request.len = bytes;
    request.fd_flags = O_RDWR | O_CLOEXEC;
    int rc = ioctl(heap, RK_DMA_HEAP_IOCTL_ALLOC, &request);
    int error = errno;
    close(heap);
    if (rc < 0) {
        errno = error;
        return -1;
    }
    return request.fd;
}

API void kobra_rga_close(kobra_rga *ctx)
{
    if (!ctx)
        return;
    if (ctx->cpu_access)
        sync_cpu(ctx->src_fd, DMA_BUF_SYNC_END | DMA_BUF_SYNC_RW);
    if (ctx->src)
        releasebuffer_handle(ctx->src);
    for (int i = 0; i < 2; ++i) {
        if (ctx->dst[i])
            releasebuffer_handle(ctx->dst[i]);
        if (ctx->dst_fd[i] >= 0)
            close(ctx->dst_fd[i]);
    }
    if (ctx->pixels)
        munmap(ctx->pixels, bytes);
    if (ctx->src_fd >= 0)
        close(ctx->src_fd);
    delete ctx;
}

API kobra_rga *kobra_rga_open(char *message, size_t message_size, int drm,
                              uint32_t first_fb, uint32_t second_fb)
{
    auto *ctx = new (std::nothrow) kobra_rga;
    if (!ctx) {
        snprintf(message, message_size, "allocate RGA context: %s", strerror(ENOMEM));
        return nullptr;
    }
    const char *step = "export active framebuffer";
    const char *detail = nullptr;
    im_handle_param_t layout = {width, height, format};
    ctx->dst_fd[0] = drm < 0 ? active_fb() : export_framebuffer(drm, first_fb);
    if (ctx->dst_fd[0] < 0)
        goto failed;
    step = "export second framebuffer";
    if (drm >= 0 && (ctx->dst_fd[1] = export_framebuffer(drm, second_fb)) < 0)
        goto failed;
    step = "allocate Rockchip DMA buffer";
    ctx->src_fd = alloc_source();
    if (ctx->src_fd < 0)
        goto failed;
    step = "map Rockchip DMA buffer";
    void *map;
    map = mmap(nullptr, bytes, PROT_READ | PROT_WRITE, MAP_SHARED, ctx->src_fd, 0);
    if (map == MAP_FAILED)
        goto failed;
    ctx->pixels = static_cast<unsigned char *>(map);
    step = "import DMA buffers into librga";
    ctx->src = importbuffer_fd(ctx->src_fd, &layout);
    if (ctx->src)
        ctx->dst[0] = importbuffer_fd(ctx->dst_fd[0], &layout);
    if (ctx->dst[0] && ctx->dst_fd[1] >= 0)
        ctx->dst[1] = importbuffer_fd(ctx->dst_fd[1], &layout);
    if (!ctx->src || !ctx->dst[0] || (ctx->dst_fd[1] >= 0 && !ctx->dst[1])) {
        detail = imStrError_t(IM_STATUS_FAILED);
        goto failed;
    }
    step = "start CPU access to draw buffer";
    if (sync_cpu(ctx->src_fd, DMA_BUF_SYNC_START | DMA_BUF_SYNC_RW) < 0)
        goto failed;
    ctx->cpu_access = true;
    return ctx;

failed:
    snprintf(message, message_size, "%s: %s", step, detail ? detail : strerror(errno));
    kobra_rga_close(ctx);
    return nullptr;
}

API unsigned char *kobra_rga_pixels(kobra_rga *ctx)
{
    return ctx->pixels;
}

API int kobra_rga_rotate(kobra_rga *ctx, const unsigned char *pixels, int page, int x, int y,
                         int w, int h, int source_stride)
{
    if (ctx->failed || page < 0 || page >= 2 || !ctx->dst[page] || pixels != ctx->pixels ||
        x < 0 || y < 0 ||
        w < 2 || h < 2 || w > width || h > height || x > width - w || y > height - h ||
        source_stride % 4 || source_stride < w * 4 || source_stride > bytes / h)
        return -EINVAL;

    if (sync_cpu(ctx->src_fd, DMA_BUF_SYNC_END | DMA_BUF_SYNC_RW) < 0) {
        ctx->failed = true;
        return -errno;
    }
    ctx->cpu_access = false;
    auto src = wrapbuffer_handle_t(ctx->src, w, h, source_stride / 4, h, format);
    auto dst = wrapbuffer_handle_t(ctx->dst[page], width, height, width, height, format);
    im_rect source = {0, 0, w, h};
    im_rect destination = {width - x - w, height - y - h, w, h};
    IM_STATUS rc = improcess(src, dst, {}, source, destination, {},
                             IM_SYNC | IM_HAL_TRANSFORM_ROT_180);
    int start = sync_cpu(ctx->src_fd, DMA_BUF_SYNC_START | DMA_BUF_SYNC_RW);
    ctx->cpu_access = start == 0;
    ctx->failed = rc != IM_STATUS_SUCCESS || start < 0;
    return start < 0 ? -errno : rc == IM_STATUS_SUCCESS ? 0 : rc;
}
