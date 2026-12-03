#define _GNU_SOURCE
#include "fx60.h"

#ifdef __ARM_NEON
#include <arm_neon.h>
#endif
#include <errno.h>
#include <poll.h>
#include <stdlib.h>
#include <string.h>
#include <sys/eventfd.h>
#include <sys/ioctl.h>
#include <time.h>
#include <unistd.h>

enum { NS_MS = 1000000, NS_SEC = 1000000000, CONTENT = 696 };
enum { VBLANK_EVENT = 0x4000000, EVENT_VBLANK = 1, EVENT_FLIP = 2 };

/* DRM_IOCTL_WAIT_VBLANK from the kernel UAPI. Use native long for the time fields. */
union wait_vblank {
    struct { uint32_t type, sequence; unsigned long signal; } request;
    struct { uint32_t type, sequence; long sec, usec; } reply;
};
#define WAIT_VBLANK _IOWR('d', 0x3a, union wait_vblank)

struct page_flip {
    uint32_t crtc, fb, flags, reserved;
    uint64_t token;
};
#define PAGE_FLIP _IOWR('d', 0xb0, struct page_flip)

struct drm_event {
    uint32_t type, length;
    uint64_t token;
    uint32_t sec, usec, sequence, crtc;
};

struct fx60 {
    int cancel;
    uint32_t token;
};

static uint64_t now_ns(clockid_t clock)
{
    struct timespec ts;
    clock_gettime(clock, &ts);
    return (uint64_t)ts.tv_sec * NS_SEC + ts.tv_nsec;
}

static void writes_complete(void)
{
#ifdef __ARM_NEON
    __asm__ __volatile__("dsb st" ::: "memory");
#else
    __sync_synchronize();
#endif
}

static void copy_span(uint8_t *dst, const uint8_t *src, size_t size, unsigned bursts)
{
#ifdef __ARM_NEON
    if (bursts && size >= 128) {
        size_t lead = (-(uintptr_t)dst) & 63;
        if (lead) {
            memcpy(dst, src, lead);
            dst += lead;
            src += lead;
            size -= lead;
        }
        for (; size >= 64; dst += 64, src += 64, size -= 64) {
            if (size >= 320)
                __builtin_prefetch(src + 256);
            uint8x16_t a = vld1q_u8(src);
            uint8x16_t b = vld1q_u8(src + 16);
            uint8x16_t c = vld1q_u8(src + 32);
            uint8x16_t d = vld1q_u8(src + 48);
            vst1q_u8(dst, a);
            vst1q_u8(dst + 16, b);
            vst1q_u8(dst + 32, c);
            vst1q_u8(dst + 48, d);
        }
    }
#else
    (void)bursts;
#endif
    if (size)
        memcpy(dst, src, size);
}

void fx_slide_row(uint8_t *out, const uint8_t *a, const uint8_t *b,
                  unsigned width, unsigned shift, unsigned reverse, unsigned bursts)
{
    unsigned moved = shift * 4;
    unsigned rest = width * 4 - moved;
    if (reverse) {
        copy_span(out, a + moved, rest, bursts);
        copy_span(out + rest, b, moved, bursts);
    } else {
        copy_span(out, b + rest, moved, bursts);
        copy_span(out + moved, a, rest, bursts);
    }
}

#ifdef __ARM_NEON
static inline uint8x16_t blend16(const uint8_t *a, const uint8_t *b, uint8x8_t old, uint8x8_t next)
{
    uint8x16_t x = vld1q_u8(a);
    uint8x16_t y = vld1q_u8(b);
    uint16x8_t lo = vmlal_u8(vmull_u8(vget_low_u8(x), old), vget_low_u8(y), next);
    uint16x8_t hi = vmlal_u8(vmull_u8(vget_high_u8(x), old), vget_high_u8(y), next);
    return vcombine_u8(vrshrn_n_u16(lo, 8), vrshrn_n_u16(hi, 8));
}
#endif

void fx_fade_row(uint8_t *out, const uint8_t *a, const uint8_t *b, unsigned bytes, unsigned alpha)
{
    if (alpha == 0 || alpha == 256) {
        copy_span(out, alpha ? b : a, bytes, 1);
        return;
    }
#ifdef __ARM_NEON
    {
        uint8x8_t old = vdup_n_u8(256 - alpha);
        uint8x8_t next = vdup_n_u8(alpha);
        for (; bytes >= 64; out += 64, a += 64, b += 64, bytes -= 64) {
            if (bytes >= 320) {
                __builtin_prefetch(a + 256);
                __builtin_prefetch(b + 256);
            }
            uint8x16_t y0 = blend16(a, b, old, next);
            uint8x16_t y1 = blend16(a + 16, b + 16, old, next);
            uint8x16_t y2 = blend16(a + 32, b + 32, old, next);
            uint8x16_t y3 = blend16(a + 48, b + 48, old, next);
            vst1q_u8(out, y0);
            vst1q_u8(out + 16, y1);
            vst1q_u8(out + 32, y2);
            vst1q_u8(out + 48, y3);
        }
        for (; bytes >= 16; out += 16, a += 16, b += 16, bytes -= 16)
            vst1q_u8(out, blend16(a, b, old, next));
    }
#endif
    for (unsigned i = 0; i < bytes; ++i)
        out[i] = (a[i] * (256 - alpha) + b[i] * alpha + 128) >> 8;
}

fx60 *fx_create(void)
{
    fx60 *fx = calloc(1, sizeof(*fx));
    if (!fx)
        return NULL;
    fx->cancel = eventfd(0, EFD_CLOEXEC | EFD_NONBLOCK);
    if (fx->cancel < 0) {
        int error = errno;
        free(fx);
        errno = error;
        return NULL;
    }
    return fx;
}

void fx_close(fx60 *fx)
{
    close(fx->cancel);
    free(fx);
}

void fx_reset(fx60 *fx)
{
    uint64_t value;
    while (read(fx->cancel, &value, sizeof(value)) < 0 && errno == EINTR) {}
}

void fx_cancel(fx60 *fx)
{
    uint64_t value = 1;
    while (write(fx->cancel, &value, sizeof(value)) < 0 && errno == EINTR) {}
}

static int canceled(fx60 *fx)
{
    struct pollfd fd = {.fd = fx->cancel, .events = POLLIN};
    return poll(&fd, 1, 0) == 1;
}

/* Only this worker reads the KMS fd while a transition is active. Old canceled vblank
 * events can still arrive and are discarded by token. A queued flip is always drained. */
static int read_event(fx60 *fx, int drm, unsigned type, uint32_t token, struct drm_event *result)
{
    struct pollfd fds[] = {{.fd = drm, .events = POLLIN},
                          {.fd = type == EVENT_VBLANK ? fx->cancel : -1, .events = POLLIN}};
    uint64_t deadline = now_ns(CLOCK_MONOTONIC) + 100 * NS_MS;
    for (;;) {
        uint64_t now = now_ns(CLOCK_MONOTONIC);
        if (now >= deadline)
            return ETIMEDOUT;
        int ready = poll(fds, 2, (deadline - now + NS_MS - 1) / NS_MS);
        if (ready < 0) {
            if (errno == EINTR)
                continue;
            return errno;
        }
        if (fds[1].revents & POLLIN)
            return ECANCELED;
        if (fds[0].revents & (POLLERR | POLLHUP | POLLNVAL))
            return EIO;
        if (!(fds[0].revents & POLLIN))
            continue;
        struct drm_event event;
        ssize_t got = read(drm, &event, sizeof(event));
        if (got < 0 && (errno == EINTR || errno == EAGAIN))
            continue;
        if (got != sizeof(event) || event.length != sizeof(event))
            return EPROTO;
        if (event.token == token && event.type == type) {
            *result = event;
            return 0;
        }
    }
}

static int wait_vblank(fx60 *fx, int drm, uint32_t sequence, unsigned relative, struct drm_event *event)
{
    uint32_t token = ++fx->token;
    union wait_vblank vb = {.request = {VBLANK_EVENT | relative, sequence, token}};
    if (ioctl(drm, WAIT_VBLANK, &vb) < 0)
        return errno;
    return read_event(fx, drm, EVENT_VBLANK, token, event);
}

static uint64_t event_time(const struct drm_event *event)
{
    return (uint64_t)event->sec * NS_SEC + (uint64_t)event->usec * 1000;
}

static void paint(const fx_scanout *display, unsigned back, unsigned effect, unsigned width,
                  unsigned reverse, unsigned bursts, const uint8_t *dirty, unsigned first, fx_frame *frame)
{
    const unsigned bytes = width * 4;
    frame->start = now_ns(CLOCK_MONOTONIC);
    uint64_t start_cpu = now_ns(CLOCK_THREAD_CPUTIME_ID);
    for (unsigned y = 0; y < FX_HEIGHT; ++y) {
        uint8_t *d = display->page[back] + y * FX_STRIDE;
        const uint8_t *a = display->old + y * FX_STRIDE;
        const uint8_t *b = display->next + y * FX_STRIDE;
        if (effect == FX_SLIDE)
            fx_slide_row(d, a, b, width, frame->value, reverse, bursts);
        else if (dirty[y])
            fx_fade_row(d, a, b, bytes, frame->value);
        else if (first)
            copy_span(d, b, bytes, bursts);
        if (first && width != FX_WIDTH)
            copy_span(d + bytes, b + bytes, FX_STRIDE - bytes, bursts);
    }
    writes_complete();
    frame->cpu = now_ns(CLOCK_THREAD_CPUTIME_ID) - start_cpu;
    frame->end = now_ns(CLOCK_MONOTONIC);
}

void fx_run(fx60 *fx, const fx_scanout *display, unsigned effect, unsigned content, unsigned reverse,
            unsigned bursts, fx_trace *trace)
{
    unsigned width = content ? CONTENT : FX_WIDTH;
    unsigned slots = effect == FX_SLIDE ? 22 : 17;
    unsigned limit = effect == FX_SLIDE ? width : 256;
    unsigned last = 0;
    unsigned initialized[2] = {0};
    unsigned back = display->back;
    int drm = display->fd;
    uint8_t dirty[FX_HEIGHT];
    memset(dirty, 1, sizeof(dirty));
    memset(trace, 0, sizeof(*trace));
    uint64_t start_cpu = now_ns(CLOCK_THREAD_CPUTIME_ID);
    for (unsigned y = 0; y < FX_HEIGHT; ++y) {
        if (effect == FX_FADE && display->dirty_only)
            dirty[y] = memcmp(display->old + y * FX_STRIDE, display->next + y * FX_STRIDE, width * 4) != 0;
        trace->dirty_rows += dirty[y];
    }
    trace->slots = slots;
    trace->front = 1 - back;
    struct drm_event event = {0};
    int error = wait_vblank(fx, drm, 1, 1, &event);
    if (error && error != ECANCELED)
        goto done;
    trace->origin_sequence = event.sequence;
    trace->start = error ? now_ns(CLOCK_MONOTONIC) : event_time(&event);
    unsigned sequence = event.sequence;
    for (unsigned slot = 1; slot <= slots; ++slot) {
        uint64_t offset = (uint64_t)slot * display->period_ns;
        uint32_t target = trace->origin_sequence + slot;
        fx_frame *frame = &trace->frame[trace->count++];
        frame->due = trace->start + offset;
        frame->slot = slot;
        frame->target_sequence = target;
        int cut = canceled(fx);
        if (!cut && slot < slots && (int32_t)(target - sequence) <= 0) {
            frame->flags = FX_EXPIRED;
            continue;
        }
        unsigned rest = slots - slot;
        unsigned denom = slots * slots * slots;
        unsigned value = limit - (limit * rest * rest * rest + denom / 2) / denom;
        /* Leave one representable position or opacity for each remaining refresh. */
        if (value > limit - rest)
            value = limit - rest;
        if (value <= last)
            value = last + 1;
        frame->value = cut ? limit : value;
        paint(display, back, effect, width, reverse, bursts, dirty, !initialized[back], frame);
        initialized[back] = 1;
        if (!cut && (int32_t)(target - 1 - sequence) > 0) {
            error = wait_vblank(fx, drm, target - 1, 0, &event);
            if (error && error != ECANCELED)
                goto done;
            if (!error)
                sequence = event.sequence;
        }
        if (!cut && canceled(fx)) {
            cut = 1;
            frame->value = limit;
            paint(display, back, effect, width, reverse, bursts, dirty, 0, frame);
        }
        if (cut)
            frame->flags = FX_CANCELED;
        frame->wake = now_ns(CLOCK_MONOTONIC);
        struct page_flip flip = {display->crtc, display->id[back], 1, 0, ++fx->token};
        if (ioctl(drm, PAGE_FLIP, &flip) < 0) {
            error = errno;
            goto done;
        }
        error = read_event(fx, drm, EVENT_FLIP, flip.token, &event);
        if (error)
            goto done;
        if (event.crtc && event.crtc != display->crtc) {
            error = EPROTO;
            goto done;
        }
        frame->vblank = event_time(&event);
        frame->sequence = sequence = event.sequence;
        frame->fb_id = flip.fb;
        trace->front = back;
        back = 1 - back;
        last = frame->value;
        if (cut)
            break;
    }
    error = 0;
done:
    trace->error = error;
    trace->end = now_ns(CLOCK_MONOTONIC);
    trace->cpu = now_ns(CLOCK_THREAD_CPUTIME_ID) - start_cpu;
}

void fx_bandwidth(uint8_t *dst, const uint8_t *src, unsigned bursts, unsigned repeats,
                  uint64_t *wall, uint64_t *cpu)
{
    copy_span(dst, src, FX_BYTES, bursts); /* Warm mappings before timing. */
    writes_complete();
    uint64_t start = now_ns(CLOCK_MONOTONIC);
    uint64_t start_cpu = now_ns(CLOCK_THREAD_CPUTIME_ID);
    for (unsigned i = 0; i < repeats; ++i) {
        copy_span(dst, src, FX_BYTES, bursts);
        writes_complete();
    }
    *cpu = now_ns(CLOCK_THREAD_CPUTIME_ID) - start_cpu;
    *wall = now_ns(CLOCK_MONOTONIC) - start;
}
