// Reuse the flush track's RGA allocator, DMA cache synchronization and ABI.
#include "fb_rga.cpp"

#include <ctime>
#include <sys/socket.h>
#include "fx_blend_probe.h"

struct FxBuffer {
    rga_buffer_handle_t handle = 0;

    ~FxBuffer() {
        if (handle)
            releasebuffer_handle(handle);
    }

    bool import(int dma_fd) {
        im_handle_param_t layout = {width, height, format};
        handle = importbuffer_fd(dma_fd, &layout);
        return handle != 0;
    }

    rga_buffer_t buffer() const {
        return wrapbuffer_handle_t(handle, width, height, width, height, format);
    }
};

struct Fx {
    FxBuffer snapshots[2];
    FxBuffer pages[2];
};

API int fx_sync(int fd, int start, int write)
{
    return sync_cpu(fd, (start ? DMA_BUF_SYNC_START : DMA_BUF_SYNC_END) |
                        (write ? DMA_BUF_SYNC_WRITE : DMA_BUF_SYNC_READ)) < 0 ? -errno : 0;
}

static int64_t clock_ns(clockid_t clock = CLOCK_MONOTONIC)
{
    timespec now;
    clock_gettime(clock, &now);
    return static_cast<int64_t>(now.tv_sec) * 1000000000 + now.tv_nsec;
}

static int blit(const FxBuffer &a, const FxBuffer &b, im_rect source, im_rect dest, int op,
                int64_t *elapsed)
{
    const int64_t start = clock_ns();
    const auto result = improcess(a.buffer(), b.buffer(), {}, source, dest, {}, IM_SYNC | op);
    *elapsed = clock_ns() - start;
    return result == IM_STATUS_SUCCESS ? 0 : result;
}

static int rotate(Fx *ctx, int page, int64_t *elapsed)
{
    if (page < 0 || page >= 2)
        return -EINVAL;
    const im_rect full = {0, 0, width, height};
    return blit(ctx->snapshots[1], ctx->pages[page], full, full, IM_HAL_TRANSFORM_ROT_180, elapsed);
}

static int capture(Fx *ctx, int page, int snapshot, int64_t *elapsed)
{
    if (page < 0 || page >= 2 || snapshot < 0 || snapshot >= 2)
        return -EINVAL;
    const im_rect full = {0, 0, width, height};
    return blit(ctx->pages[page], ctx->snapshots[snapshot], full, full, 0, elapsed);
}

static int copy(Fx *ctx, int source, int page, int sx, int dx, int y, int w, int h, int64_t *elapsed)
{
    if (source < 0 || source >= 2 || page < 0 || page >= 2 || w < 2 || h < 2 ||
        w > width || h > height || sx < 0 || sx > width - w || dx < 0 || dx > width - w ||
        y < 0 || y > height - h)
        return -EINVAL;
    return blit(ctx->snapshots[source], ctx->pages[page], {sx, y, w, h}, {dx, y, w, h}, 0, elapsed);
}

static int blend(Fx *ctx, int page, int x, int y, int w, int h, int alpha, int64_t *elapsed,
                 int transform = 0)
{
    if (page < 0 || page >= 2 || w < 2 || h < 2 || w > width || h > height ||
        x < 0 || x > width - w || y < 0 || y > height - h || alpha < 1 || alpha > 254)
        return -EINVAL;
    const im_rect rect = {x, y, w, h};
    auto over = ctx->snapshots[1].buffer();
    auto under = ctx->snapshots[0].buffer();
    // The panel's framebuffer padding has unspecified alpha. Treat it as opaque.
    over.format = RK_FORMAT_BGRX_8888;
    under.format = RK_FORMAT_BGRX_8888;
    over.global_alpha = alpha;
    const int64_t start = clock_ns();
    const auto result = improcess(over, ctx->pages[page].buffer(), under, rect, rect, rect,
                                 IM_SYNC | IM_ALPHA_BLEND_SRC_OVER | transform);
    *elapsed = clock_ns() - start;
    return result == IM_STATUS_SUCCESS ? 0 : result;
}

static int slide(Fx *ctx, int page, int extent, int shift, int direction, bool rail, int64_t *elapsed)
{
    if (page < 0 || page >= 2 || (extent != 696 && extent != width) ||
        shift < 0 || shift > extent || shift == 1 || shift == extent - 1 ||
        (direction != 1 && direction != -1) || (rail && extent == width))
        return -EINVAL;

    const int64_t start = clock_ns();
#if FX_RGA_BATCH
    const auto job = imbeginJob();
    if (job <= 0)
        return -EIO;
#endif
    auto dst = ctx->pages[page].buffer();
    const auto enqueue = [&](int source, int sx, int dx, int w) {
        if (w == 0)
            return IM_STATUS_SUCCESS;
#if FX_RGA_BATCH
        return improcessTask(job, ctx->snapshots[source].buffer(), dst, {},
                             {sx, 0, w, height}, {dx, 0, w, height}, {}, nullptr, 0);
#else
        return improcess(ctx->snapshots[source].buffer(), dst, {},
                         {sx, 0, w, height}, {dx, 0, w, height}, {}, IM_SYNC);
#endif
    };
    const int old = extent - shift;
    const bool forward = direction > 0;
    auto status = enqueue(0, forward ? 0 : shift, forward ? shift : 0, old);
    if (status == IM_STATUS_SUCCESS)
        status = enqueue(1, forward ? old : 0, forward ? 0 : old, shift);
    if (status == IM_STATUS_SUCCESS && rail)
        status = enqueue(1, extent, extent, width - extent);
#if FX_RGA_BATCH
    if (status == IM_STATUS_SUCCESS)
        status = imendJob(job, IM_SYNC);
    else
        imcancelJob(job);
#endif
    *elapsed = clock_ns() - start;
    return status == IM_STATUS_SUCCESS ? 0 : status;
}

static int blend_probe(Fx *ctx, int variant, int page, int w, int h, int alpha, int64_t *elapsed)
{
    if (variant < 0 || variant > 2 || page < 0 || page >= 2 || alpha < 1 || alpha > 254 ||
        !((w == 64 && h == 64) || ((w == 696 || w == width) && h == height)))
        return -EINVAL;
    const auto p = pack_blend_probe(variant, ctx->snapshots[1].buffer(), ctx->pages[page].buffer(),
                                   ctx->snapshots[0].buffer(), {0, 0, w, h}, static_cast<uint8_t>(alpha));
    const int64_t start = clock_ns();
    const auto status = improcess(p.foreground, p.destination, p.background, p.roi, p.roi, p.roi, p.usage);
    *elapsed = clock_ns() - start;
    return status == IM_STATUS_SUCCESS ? 0 : status;
}

struct Reply {
    int64_t elapsed = 0;
    int64_t cpu = 0;
    int64_t worker_start = 0;
    int64_t worker_done = 0;
    int32_t status = 0;
    int32_t reserved = 0;
};
static_assert(sizeof(Reply) == 40);

static bool report_setup(int sock, Reply &reply, const int (&fds)[2])
{
    if (reply.status)
        return send(sock, &reply, sizeof(reply), MSG_NOSIGNAL) == sizeof(reply);
    iovec payload = {&reply, sizeof(reply)};
    alignas(cmsghdr) unsigned char ancillary[CMSG_SPACE(sizeof(fds))] = {};
    msghdr msg = {};
    msg.msg_iov = &payload;
    msg.msg_iovlen = 1;
    msg.msg_control = ancillary;
    msg.msg_controllen = sizeof(ancillary);
    auto *control = CMSG_FIRSTHDR(&msg);
    control->cmsg_len = CMSG_LEN(sizeof(fds));
    control->cmsg_level = SOL_SOCKET;
    control->cmsg_type = SCM_RIGHTS;
    memcpy(CMSG_DATA(control), fds, sizeof(fds));
    return sendmsg(sock, &msg, MSG_NOSIGNAL) == sizeof(reply);
}

API int fx_serve(int sock, int page0, int page1)
{
    Fx ctx;
    Reply reply;
    int maps[2] = {alloc_source(), alloc_source()};
    if (maps[0] < 0 || maps[1] < 0 || !ctx.snapshots[0].import(maps[0]) ||
        !ctx.snapshots[1].import(maps[1]) || !ctx.pages[0].import(page0) || !ctx.pages[1].import(page1))
        reply.status = -EIO;
    const bool sent = report_setup(sock, reply, maps);
    for (int fd : maps) {
        if (fd >= 0)
            close(fd);
    }
    if (!sent || reply.status)
        return 1;

    int32_t command[8];
    while (recv(sock, command, sizeof(command), MSG_TRUNC) == sizeof(command)) {
        reply = {};
        reply.worker_start = clock_ns();
        const int64_t start = clock_ns(CLOCK_THREAD_CPUTIME_ID);
        const auto *a = command + 1;
        switch (command[0]) {
        case 1: reply.status = rotate(&ctx, a[0], &reply.elapsed); break;
        case 2: reply.status = capture(&ctx, a[0], a[1], &reply.elapsed); break;
        case 3: reply.status = copy(&ctx, a[0], a[1], a[2], a[3], a[4], a[5], a[6], &reply.elapsed); break;
        case 4: reply.status = blend(&ctx, a[0], a[1], a[2], a[3], a[4], a[5], &reply.elapsed); break;
        case 5: reply.status = slide(&ctx, a[0], a[1], a[2], a[3], a[4] != 0, &reply.elapsed); break;
        case 6: reply.status = blend(&ctx, a[0], a[1], a[2], a[3], a[4], a[5], &reply.elapsed,
                                     IM_HAL_TRANSFORM_ROT_180); break;
        case 7: reply.status = blend_probe(&ctx, a[0], a[1], a[2], a[3], a[4], &reply.elapsed); break;
        default: reply.status = -EINVAL;
        }
        reply.cpu = clock_ns(CLOCK_THREAD_CPUTIME_ID) - start;
        reply.worker_done = clock_ns();
        if (send(sock, &reply, sizeof(reply), MSG_NOSIGNAL) != sizeof(reply) || reply.status)
            return 1;
    }
    return 0;
}
