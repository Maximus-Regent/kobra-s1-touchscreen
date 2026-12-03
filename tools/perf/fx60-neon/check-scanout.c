/* Simulate DRM completion events and verify page ownership across native flips. */
#include "fx60.h"

#include <assert.h>
#include <stdarg.h>
#include <stdio.h>
#include <string.h>
#include <sys/ioctl.h>
#include <unistd.h>

struct drm_event {
    uint32_t type, length;
    uint64_t token;
    uint32_t sec, usec, sequence, crtc;
};

static fx60 *compositor;
static uint8_t images[4][FX_BYTES];
static int pipe_fd[2];
static unsigned active, sequence, flips, cancel_after;

int fx_test_ioctl(int fd, unsigned long request, ...)
{
    assert(fd == pipe_fd[0]);
    va_list args;
    va_start(args, request);
    const uint32_t *data = va_arg(args, void *);
    va_end(args);
    struct drm_event event = {.length = sizeof(event), .sec = 123};
    if (_IOC_NR(request) == 0x3a) {
        unsigned target = data[1] + ((data[0] & 1) ? sequence : 0);
        assert(data[0] & 0x4000000);
        if (target > sequence)
            sequence = target;
        event.type = 1;
        event.token = data[2];
    } else {
        assert(_IOC_NR(request) == 0xb0);
        assert(data[0] == 7 && data[2] == 1);
        assert(data[1] == 31 - active);
        ++sequence;
        active = 1 - active;
        event.type = 2;
        event.token = data[4];
        event.crtc = 7;
        ++flips;
        if (cancel_after && flips == cancel_after)
            fx_cancel(compositor);
    }
    event.sequence = sequence;
    assert(write(pipe_fd[1], &event, sizeof(event)) == sizeof(event));
    return 0;
}

static void check(unsigned effect, unsigned content, unsigned cancel_at)
{
    assert(pipe(pipe_fd) == 0);
    active = 0;
    sequence = 1234;
    flips = 0;
    cancel_after = cancel_at;
    memset(images, 11, sizeof(images[0]));
    memcpy(images[1], images[0], FX_BYTES);
    memset(images[1], 53, FX_STRIDE * 40);
    memset(images[2], 33, FX_BYTES);
    memset(images[3], 77, FX_BYTES);
    fx_scanout display = {
        .old = images[0], .next = images[1], .page = {images[2], images[3]},
        .id = {30, 31}, .crtc = 7, .back = 1, .period_ns = 13120000, .dirty_only = 1, .fd = pipe_fd[0]
    };
    fx_reset(compositor);
    fx_trace trace;
    fx_run(compositor, &display, effect, content, 1, 1, &trace);
    assert(trace.error == 0);
    assert(trace.front == active);
    assert(memcmp(images[active + 2], images[1], FX_BYTES) == 0);
    for (unsigned i = 1; i < trace.count; ++i)
        assert(trace.frame[i].value > trace.frame[i - 1].value);
    if (cancel_at) {
        assert(flips == cancel_at + 1);
        assert(trace.frame[trace.count - 1].flags == FX_CANCELED);
    } else {
        assert(flips == (effect == FX_SLIDE ? 22u : 17u));
        assert(trace.dirty_rows == (effect == FX_SLIDE ? FX_HEIGHT : 40));
    }
    close(pipe_fd[0]);
    close(pipe_fd[1]);
}

int main(void)
{
    compositor = fx_create();
    assert(compositor);
    for (unsigned content = 0; content <= 1; ++content) {
        check(FX_SLIDE, content, 0);
        check(FX_FADE, content, 0);
        check(FX_SLIDE, content, 1);
        check(FX_FADE, content, 1);
    }
    fx_close(compositor);
    puts("Flip simulation matched KMS page ownership, final pixels, and cancellation");
}
