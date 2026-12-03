/* Query current fbdev mode and DRM plane properties, with optional ioctl tests. */
#include <errno.h>
#include <fcntl.h>
#include <linux/fb.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <sys/ioctl.h>
#include <time.h>
#include <unistd.h>
#include <xf86drm.h>
#include <xf86drmMode.h>

static void test_ioctl(int fd, unsigned long request, void *arg, const char *name)
{
    int result = ioctl(fd, request, arg);
    printf("%s: %s\n", name, result < 0 ? strerror(errno) : "success");
}

int main(int argc, char **argv)
{
    struct fb_fix_screeninfo fix;
    struct fb_var_screeninfo var;
    int fd = open("/dev/fb0", O_RDWR);
    if (fd < 0 || ioctl(fd, FBIOGET_FSCREENINFO, &fix) < 0 ||
        ioctl(fd, FBIOGET_VSCREENINFO, &var) < 0) {
        perror("fbdev");
        return 1;
    }
    printf("%s %u x %u virtual %u x %u, stride %u, smem %u; pan step %u x %u, wrap %u; rotate %u\n",
           fix.id, var.xres, var.yres, var.xres_virtual, var.yres_virtual,
           fix.line_length, fix.smem_len, fix.xpanstep, fix.ypanstep, fix.ywrapstep, var.rotate);
    printf("pixclock %u ps; RGBX offsets %u/%u/%u/%u; lengths %u/%u/%u/%u\n",
           var.pixclock, var.red.offset, var.green.offset, var.blue.offset, var.transp.offset,
           var.red.length, var.green.length, var.blue.length, var.transp.length);
    if (argc == 2 && strcmp(argv[1], "--test") == 0) {
        struct fb_var_screeninfo query = var;
        unsigned int crtc = 0;
        query.activate = FB_ACTIVATE_TEST;
        query.rotate = FB_ROTATE_UD;
        test_ioctl(fd, FBIOPUT_VSCREENINFO, &query, "rotation test");
        printf("mode returned rotate=%u\n", query.rotate);
        query = var;
        query.activate = FB_ACTIVATE_TEST;
        query.yres_virtual = 2 * var.yres;
        test_ioctl(fd, FBIOPUT_VSCREENINFO, &query, "2-page virtual size test");
        printf("mode returned yres_virtual=%u\n", query.yres_virtual);
        query = var;
        query.yoffset = var.yres;
        /* An out-of-bounds pan is rejected for a single-page scanout. */
        if (var.yres_virtual < 2 * var.yres)
            test_ioctl(fd, FBIOPAN_DISPLAY, &query, "pan to second page");
        test_ioctl(fd, FBIO_WAITFORVSYNC, &crtc, "wait for vsync");
        for (int i = 0; i < 5; i++) {
            struct timespec before, after;
            clock_gettime(CLOCK_MONOTONIC, &before);
            if (ioctl(fd, FBIO_WAITFORVSYNC, &crtc) != 0) break;
            clock_gettime(CLOCK_MONOTONIC, &after);
            printf("vsync %.3f ms\n", (after.tv_sec - before.tv_sec) * 1000.0 +
                   (after.tv_nsec - before.tv_nsec) / 1000000.0);
        }
    }
    close(fd);

    fd = open("/dev/dri/card0", O_RDWR);
    if (fd < 0 || drmSetClientCap(fd, DRM_CLIENT_CAP_UNIVERSAL_PLANES, 1) < 0) {
        perror("universal planes");
        return 1;
    }
    if (drmSetClientCap(fd, DRM_CLIENT_CAP_ATOMIC, 1) < 0)
        perror("atomic properties");
    drmModePlaneRes *planes = drmModeGetPlaneResources(fd);
    if (!planes) {
        perror("drmModeGetPlaneResources");
        return 1;
    }
    for (uint32_t i = 0; i < planes->count_planes; i++) {
        uint32_t id = planes->planes[i];
        drmModeObjectProperties *props = drmModeObjectGetProperties(fd, id, DRM_MODE_OBJECT_PLANE);
        printf("DRM plane %u\n", id);
        if (!props) continue;
        for (uint32_t j = 0; j < props->count_props; j++) {
            drmModePropertyRes *p = drmModeGetProperty(fd, props->props[j]);
            if (!p) continue;
            printf("  %s=%llu", p->name, (unsigned long long)props->prop_values[j]);
            for (int k = 0; k < p->count_enums; k++) printf(" %s", p->enums[k].name);
            puts("");
            drmModeFreeProperty(p);
        }
        drmModeFreeObjectProperties(props);
    }
    drmModeFreePlaneResources(planes);
    close(fd);
    return 0;
}
