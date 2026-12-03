#define _GNU_SOURCE
#include <errno.h>
#include <poll.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <sys/ioctl.h>
#include <time.h>
#include <unistd.h>

#ifdef __ARM_NEON
#include <arm_neon.h>
#endif

enum { HEIGHT = 480, STRIDE = 800 * 4 };

/* Row kernels from the fx60-neon benchmark. */
static void copy_span(uint8_t *dst, const uint8_t *src, size_t size)
{
#ifdef __ARM_NEON
    if (size >= 128) {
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
            vst1q_u8(dst, vld1q_u8(src));
            vst1q_u8(dst + 16, vld1q_u8(src + 16));
            vst1q_u8(dst + 32, vld1q_u8(src + 32));
            vst1q_u8(dst + 48, vld1q_u8(src + 48));
        }
    }
#endif
    if (size)
        memcpy(dst, src, size);
}

static void slide_row(uint8_t *out, const uint8_t *old, const uint8_t *next,
                      unsigned bytes, unsigned shift, unsigned reverse)
{
    const unsigned moved = shift * 4;
    const unsigned rest = bytes - moved;
    if (reverse) {
        copy_span(out, old + moved, rest);
        copy_span(out + rest, next, moved);
    } else {
        copy_span(out, next + rest, moved);
        copy_span(out + moved, old, rest);
    }
}

#ifdef __ARM_NEON
static inline uint8x16_t blend16(const uint8_t *old, const uint8_t *next,
                                  uint8x8_t old_weight, uint8x8_t next_weight)
{
    uint8x16_t x = vld1q_u8(old);
    uint8x16_t y = vld1q_u8(next);
    uint16x8_t lo = vmlal_u8(vmull_u8(vget_low_u8(x), old_weight), vget_low_u8(y), next_weight);
    uint16x8_t hi = vmlal_u8(vmull_u8(vget_high_u8(x), old_weight), vget_high_u8(y), next_weight);
    return vcombine_u8(vrshrn_n_u16(lo, 8), vrshrn_n_u16(hi, 8));
}
#endif

static void fade_row(uint8_t *out, const uint8_t *old, const uint8_t *next,
                     unsigned bytes, unsigned alpha)
{
    if (alpha == 0 || alpha == 256) {
        copy_span(out, alpha ? next : old, bytes);
        return;
    }
#ifdef __ARM_NEON
    const uint8x8_t old_weight = vdup_n_u8(256 - alpha);
    const uint8x8_t next_weight = vdup_n_u8(alpha);
    for (; bytes >= 64; out += 64, old += 64, next += 64, bytes -= 64) {
        if (bytes >= 320) {
            __builtin_prefetch(old + 256);
            __builtin_prefetch(next + 256);
        }
        uint8x16_t y0 = blend16(old, next, old_weight, next_weight);
        uint8x16_t y1 = blend16(old + 16, next + 16, old_weight, next_weight);
        uint8x16_t y2 = blend16(old + 32, next + 32, old_weight, next_weight);
        uint8x16_t y3 = blend16(old + 48, next + 48, old_weight, next_weight);
        vst1q_u8(out, y0);
        vst1q_u8(out + 16, y1);
        vst1q_u8(out + 32, y2);
        vst1q_u8(out + 48, y3);
    }
    for (; bytes >= 16; out += 16, old += 16, next += 16, bytes -= 16)
        vst1q_u8(out, blend16(old, next, old_weight, next_weight));
#endif
    for (unsigned i = 0; i < bytes; ++i)
        out[i] = (old[i] * (256 - alpha) + next[i] * alpha + 128) >> 8;
}

unsigned fx_dirty_rows(const uint8_t *old, const uint8_t *next, unsigned width, uint8_t *dirty)
{
    unsigned count = 0;
    for (unsigned row = 0; row < HEIGHT; ++row, old += STRIDE, next += STRIDE) {
        dirty[row] = memcmp(old, next, width * 4) != 0;
        count += dirty[row];
    }
    return count;
}

void fx_paint(uint8_t *out, const uint8_t *old, const uint8_t *next, unsigned width,
              unsigned fade, unsigned progress, unsigned reverse, unsigned initial,
              const uint8_t *dirty)
{
    const unsigned bytes = width * 4;
    for (unsigned row = 0; row < HEIGHT; ++row, out += STRIDE, old += STRIDE, next += STRIDE) {
        if (!fade)
            slide_row(out, old, next, bytes, progress, reverse);
        else if (!dirty || dirty[row])
            fade_row(out, old, next, bytes, progress);
        else if (initial)
            copy_span(out, next, bytes);
        if (initial)
            copy_span(out + bytes, next + bytes, STRIDE - bytes);
    }
#ifdef __ARM_NEON
    __asm__ volatile("dsb st" ::: "memory");
#endif
}

enum { RAIL_PAGES = 3, RAIL_SLOTS = 7 };

struct fx_slide_frame {
    uint64_t confirmed_ns, seen_ns, queued_ns, returned_ns;
    uint64_t poll_begin_ns, poll_return_ns, cpu_ns, run_delay_ns;
    uint32_t sequence, fb, slot;
    unsigned schedstat_ok;
};

struct fx_slide_state {
    uint8_t *pixels[RAIL_PAGES];
    uint32_t fb[RAIL_PAGES];
    int front, pending, prepared;
    unsigned pending_slot, prepared_slot, next_slot, filled;
    uint64_t queued_ns, returned_ns, deadline_ns;
    uint64_t first_deadline_ns;
    struct fx_slide_frame frames[RAIL_SLOTS];
    unsigned count;
    int schedstat_fd;
    unsigned first_timed_out;
};

static uint64_t monotonic_ns(void)
{
    struct timespec now;
    clock_gettime(CLOCK_MONOTONIC, &now);
    return (uint64_t)now.tv_sec * 1000000000 + now.tv_nsec;
}

static int consume_flip(int fd, struct fx_slide_frame *frame)
{
    uint32_t data[1024];
    ssize_t size = read(fd, data, sizeof(data));
    if (size < 0)
        return errno == EAGAIN || errno == EINTR ? 0 : -errno;
    if (!size)
        return -EIO;
    for (size_t at = 0; at + 8 <= (size_t)size;) {
        const uint32_t *event = data + at / 4;
        if (event[1] < 8 || event[1] % 4 || event[1] > (size_t)size - at)
            break;
        if (event[0] == 2 && event[1] >= 32) {
            frame->seen_ns = monotonic_ns();
            frame->confirmed_ns = (uint64_t)event[4] * 1000000000 + event[5] * 1000;
            frame->sequence = event[6];
            return 1;
        }
        at += event[1];
        if (at == (size_t)size)
            return 0;
    }
    return -EPROTO;
}

static int queue_flip(int fd, uint32_t crtc, uint32_t fb)
{
#ifdef FX_TEST_DRM
    /* The host DRM fixture uses a local datagram socket in place of ioctl. */
    (void)crtc;
    return write(fd, &fb, sizeof(fb)) == sizeof(fb) ? 0 : -errno;
#else
    struct {
        uint32_t crtc, fb, flags, reserved;
        uint64_t user_data;
    } request = {crtc, fb, 1, 0, 0};
    int status;
    do {
        status = ioctl(fd, 0xc01864b0, &request);
    } while (status < 0 && errno == EINTR);
    return status == 0 ? 0 : -errno;
#endif
}

static void prepare_slide(struct fx_slide_state *state, const uint8_t *old, const uint8_t *next,
                          unsigned width, unsigned reverse, const unsigned shifts[RAIL_SLOTS])
{
    if (state->prepared >= 0 || state->next_slot > RAIL_SLOTS)
        return;
    for (int page = 0; page < RAIL_PAGES; ++page) {
        if (page == state->front || page == state->pending)
            continue;
        unsigned slot = state->next_slot++;
        unsigned initial = !(state->filled & (1u << page));
        fx_paint(state->pixels[page], old, next, width, 0, shifts[slot - 1], reverse, initial, NULL);
        state->filled |= 1u << page;
        state->prepared = page;
        state->prepared_slot = slot;
        return;
    }
}

static void sample_schedstat(int fd, struct fx_slide_frame *frame)
{
    if (fd < 0)
        return;
    char line[128];
    ssize_t length = pread(fd, line, sizeof(line) - 1, 0);
    if (length <= 0)
        return;
    line[length] = '\0';
    unsigned long long cpu, delay;
    if (sscanf(line, "%llu %llu", &cpu, &delay) == 2) {
        frame->cpu_ns = cpu;
        frame->run_delay_ns = delay;
        frame->schedstat_ok = 1;
    }
}

static int submit_prepared(int fd, uint32_t crtc, struct fx_slide_state *state)
{
    if (state->prepared < 0)
        return -EINVAL;
    uint64_t start = monotonic_ns();
    int status = queue_flip(fd, crtc, state->fb[state->prepared]);
    if (status)
        return status;
    state->returned_ns = monotonic_ns();
    state->queued_ns = start;
    state->deadline_ns = state->returned_ns + 500000000;
    state->pending = state->prepared;
    state->pending_slot = state->prepared_slot;
    state->prepared = -1;
    return 0;
}

/* Start or continue a slide with at most one flip in flight. Python owns all pages
 * before and after this call. The two other fds are watched, never consumed. */
int fx_slide(int fd, uint32_t crtc, int input_fd, int wake_fd, struct fx_slide_state *state,
             const uint8_t *old, const uint8_t *next, unsigned width, unsigned reverse,
             const unsigned shifts[RAIL_SLOTS])
{
    struct pollfd fds[] = {{fd, POLLIN, 0}, {input_fd, POLLIN, 0}, {wake_fd, POLLIN, 0}};
    if (state->pending < 0) {
        /* Leave an already-readable safety or touch wake with the UI loop.
         * Hand off without putting a flip in flight during its processing. */
        int ready = poll(fds + 1, 2, 0);
        if (ready < 0)
            return errno == EINTR ? 4 : -errno;
        if (ready)
            return !!fds[1].revents + 2 * !!fds[2].revents;
        if (state->next_slot < RAIL_SLOTS && state->first_deadline_ns
            && monotonic_ns() >= state->first_deadline_ns) {
            state->next_slot = RAIL_SLOTS;
            state->first_timed_out = 1;
        }
        prepare_slide(state, old, next, width, reverse, shifts);
        if (state->prepared_slot != RAIL_SLOTS && state->first_deadline_ns
            && monotonic_ns() >= state->first_deadline_ns) {
            /* Neither the front nor a submitted page has been changed. */
            state->next_slot = RAIL_SLOTS;
            state->prepared = -1;
            state->first_timed_out = 1;
            prepare_slide(state, old, next, width, reverse, shifts);
        }
        int status = submit_prepared(fd, crtc, state);
        if (status)
            return status;
    }
    while (state->pending >= 0) {
        prepare_slide(state, old, next, width, reverse, shifts);
        uint64_t now = monotonic_ns();
        unsigned left_ns = now >= state->deadline_ns ? 0 : state->deadline_ns - now;
        int timeout = (left_ns + 999999) / 1000000;
        int ready = poll(fds, 3, timeout);
        if (ready < 0)
            return errno == EINTR ? 4 : -errno;
        if (!ready)
            return -ETIMEDOUT;
        if (fds[0].revents & POLLIN) {
            struct fx_slide_frame *frame = &state->frames[state->count];
            frame->poll_begin_ns = now;
            frame->poll_return_ns = monotonic_ns();
            int status = consume_flip(fd, frame);
            if (status < 0)
                return status;
            if (status > 0) {
                frame->fb = state->fb[state->pending];
                frame->slot = state->pending_slot;
                frame->queued_ns = state->queued_ns;
                frame->returned_ns = state->returned_ns;
                ++state->count;
                state->front = state->pending;
                state->pending = -1;
                if (state->prepared >= 0) {
                    status = submit_prepared(fd, crtc, state);
                    if (status)
                        return status;
                }
                sample_schedstat(state->schedstat_fd, frame);
            }
        } else if (fds[0].revents) {
            return -EIO;
        }
        if (fds[1].revents || fds[2].revents)
            return !!fds[1].revents + 2 * !!fds[2].revents;
    }
    return 0;
}
