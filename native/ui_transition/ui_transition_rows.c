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
#ifdef __ARM_NEON
static void copy_tail(uint8_t *dst, const uint8_t *src, size_t size)
{
    for (; size >= 16; dst += 16, src += 16, size -= 16)
        vst1q_u8(dst, vld1q_u8(src));
    if (size >= 8) {
        vst1_u8(dst, vld1_u8(src));
        dst += 8;
        src += 8;
        size -= 8;
    }
    if (size)
        memcpy(dst, src, size);
}
#endif

static void copy_span(uint8_t *dst, const uint8_t *src, size_t size)
{
#ifdef __ARM_NEON
    if (size >= 128) {
        size_t lead = (-(uintptr_t)dst) & 63;
        copy_tail(dst, src, lead);
        dst += lead;
        src += lead;
        size -= lead;
        for (; size >= 64; size -= 64) {
            if (size >= 320)
                __builtin_prefetch(src + 256);
            /* Load the whole burst before the dependent WC stores. Only the
             * destination is aligned. Each post-increment advances 32 bytes. */
            __asm__ volatile(
                "vld1.8 {d16-d19}, [%[src]]!\n\t"
                "vld1.8 {d20-d23}, [%[src]]!\n\t"
                "vst1.8 {d16-d19}, [%[dst]:256]!\n\t"
                "vst1.8 {d20-d23}, [%[dst]:256]!"
                : [dst] "+&r"(dst), [src] "+&r"(src)
                :
                : "d16", "d17", "d18", "d19", "d20", "d21", "d22", "d23", "memory");
        }
    }
    copy_tail(dst, src, size);
#else
    if (size)
        memcpy(dst, src, size);
#endif
}

/* Copy packed damage rows from the shadow to a scanout page. */
void fx_copy_damage(uint8_t *dst, const uint8_t *src, unsigned width, unsigned height)
{
    if (width * 4 == STRIDE) {
        copy_span(dst, src, (size_t)height * STRIDE);
        return;
    }
    for (unsigned y = 0; y < height; ++y)
        copy_span(dst + y * STRIDE, src + y * STRIDE, width * 4);
}

#ifdef __ARM_NEON
static inline uint32x4_t reverse_pixels(const uint32_t *src)
{
    uint32x4_t pairs = vrev64q_u32(vld1q_u32(src));
    return vcombine_u32(vget_high_u32(pairs), vget_low_u32(pairs));
}
#endif

/* Rotate XRGB8888 damage into the cached shadow and its writable page. */
void fx_rotate_damage(uint32_t *page, uint32_t *shadow, const uint32_t *src,
                      unsigned width, unsigned height, unsigned src_stride)
{
    const unsigned dst_stride = STRIDE / sizeof(uint32_t);
    src_stride /= sizeof(uint32_t);
    for (unsigned y = 0; y < height; ++y) {
        const uint32_t *in = src + (height - y - 1) * src_stride;
        uint32_t *out = page + y * dst_stride;
        uint32_t *cache = shadow + y * dst_stride;
        unsigned x = 0;
#ifdef __ARM_NEON
        unsigned lead = ((-(uintptr_t)out) & 31) / sizeof(uint32_t);
        for (; x < width && x < lead; ++x)
            out[x] = cache[x] = in[width - x - 1];
        /* Work backward through the source in bursts and stream both
         * destinations forward. Keep sub-vector pixels in the scalar tail. */
        for (; x + 16 <= width; x += 16) {
            const uint32_t *block = in + width - x - 16;
            if (x + 80 <= width)
                __builtin_prefetch(block - 64);
            uint32x4_t a = reverse_pixels(block + 12);
            uint32x4_t b = reverse_pixels(block + 8);
            uint32x4_t c = reverse_pixels(block + 4);
            uint32x4_t d = reverse_pixels(block);
            vst1q_u32(cache + x, a);
            vst1q_u32(cache + x + 4, b);
            vst1q_u32(cache + x + 8, c);
            vst1q_u32(cache + x + 12, d);
            vst1q_u32(out + x, a);
            vst1q_u32(out + x + 4, b);
            vst1q_u32(out + x + 8, c);
            vst1q_u32(out + x + 12, d);
        }
        for (; x + 4 <= width; x += 4) {
            uint32x4_t pixels = reverse_pixels(in + width - x - 4);
            vst1q_u32(cache + x, pixels);
            vst1q_u32(out + x, pixels);
        }
#endif
        for (; x < width; ++x)
            out[x] = cache[x] = in[width - x - 1];
    }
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

static int row_differs(const uint8_t *old, const uint8_t *next, unsigned bytes)
{
#ifdef __ARM_NEON
    for (; bytes >= 64; old += 64, next += 64, bytes -= 64) {
        uint8x16_t diff0 = veorq_u8(vld1q_u8(old), vld1q_u8(next));
        uint8x16_t diff1 = veorq_u8(vld1q_u8(old + 16), vld1q_u8(next + 16));
        uint8x16_t diff2 = veorq_u8(vld1q_u8(old + 32), vld1q_u8(next + 32));
        uint8x16_t diff3 = veorq_u8(vld1q_u8(old + 48), vld1q_u8(next + 48));
        uint64x2_t diff = vreinterpretq_u64_u8(vorrq_u8(vorrq_u8(diff0, diff1), vorrq_u8(diff2, diff3)));
        if (vgetq_lane_u64(diff, 0) | vgetq_lane_u64(diff, 1))
            return 1;
    }
#endif
    return bytes && memcmp(old, next, bytes) != 0;
}

unsigned fx_dirty_rows(const uint8_t *old, const uint8_t *next, unsigned width, uint8_t *dirty)
{
    unsigned count = 0;
    for (unsigned row = 0; row < HEIGHT; ++row, old += STRIDE, next += STRIDE) {
        dirty[row] = row_differs(old, next, width * 4);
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

enum { RAIL_PAGES = 3, ENDPOINT_PAGE = RAIL_PAGES, MAX_SLOTS = 17 };

struct fx_transition_frame {
    uint64_t confirmed_ns, seen_ns, queued_ns, returned_ns;
    uint64_t poll_begin_ns, poll_return_ns, cpu_ns, run_delay_ns;
    uint32_t sequence, fb, slot;
    unsigned schedstat_ok;
};

struct fx_transition_paint {
    uint64_t begin_ns, end_ns, cpu_ns;
    unsigned slot;
};

struct fx_transition_state {
    uint8_t *pixels[RAIL_PAGES];
    uint32_t fb[RAIL_PAGES + 1];
    int front, pending, prepared;
    unsigned pending_slot, prepared_slot, next_slot, filled;
    uint64_t queued_ns, returned_ns, deadline_ns;
    uint64_t first_deadline_ns, first_frame_ns;
    uint32_t period_ns;
    uint8_t *dirty;
    unsigned slots, fade, classified;
    struct fx_transition_frame frames[MAX_SLOTS];
    unsigned count;
    int schedstat_fd;
    unsigned first_timed_out, trace_paint, paint_count;
    struct fx_transition_paint paints[MAX_SLOTS];
};

static uint64_t clock_ns(clockid_t clock)
{
    struct timespec now;
    if (clock_gettime(clock, &now))
        return 0;
    return (uint64_t)now.tv_sec * 1000000000 + now.tv_nsec;
}

static uint64_t monotonic_ns(void)
{
    return clock_ns(CLOCK_MONOTONIC);
}

static int consume_flip(int fd, struct fx_transition_frame *frame)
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

static unsigned next_presentable_slot(const struct fx_transition_state *state)
{
    if (!state->fade || !state->first_frame_ns)
        return 1;
    uint64_t now = monotonic_ns();
    uint64_t elapsed = now > state->first_frame_ns ? now - state->first_frame_ns : 0;
    if (elapsed > UINT32_MAX || elapsed >= (uint64_t)state->slots * state->period_ns)
        return state->slots;
    unsigned slot = 2 + (uint32_t)elapsed / state->period_ns + (state->pending >= 0);
    return slot < state->slots ? slot : state->slots;
}

static void prepare_transition(struct fx_transition_state *state, const uint8_t *old,
                               const uint8_t *next, unsigned width, unsigned reverse,
                               const unsigned *progress)
{
    if (state->prepared >= 0 || state->next_slot > state->slots)
        return;
    unsigned late_slot = next_presentable_slot(state);
    unsigned slot = state->next_slot > late_slot ? state->next_slot : late_slot;
    if (slot == state->slots && state->fb[ENDPOINT_PAGE]) {
        /* The imported destination was rendered and synchronized before navigation. */
        state->prepared = ENDPOINT_PAGE;
    } else {
        int page;
        for (page = 0; page < RAIL_PAGES; ++page)
            if (page != state->front && page != state->pending)
                break;
        unsigned initial = !(state->filled & (1u << page));
        struct fx_transition_paint *timing = NULL;
        uint64_t cpu_start = 0;
        if (state->trace_paint && state->paint_count < MAX_SLOTS) {
            timing = &state->paints[state->paint_count++];
            timing->slot = slot;
            timing->begin_ns = monotonic_ns();
            cpu_start = clock_ns(CLOCK_THREAD_CPUTIME_ID);
        }
        if (state->fade && slot > 1 && slot < state->slots && !state->classified) {
            fx_dirty_rows(old, next, width, state->dirty);
            state->classified = 1;
        }
        fx_paint(state->pixels[page], old, next, width, state->fade, progress[slot - 1],
                 reverse, initial, state->classified ? state->dirty : NULL);
        if (timing) {
            uint64_t cpu_end = clock_ns(CLOCK_THREAD_CPUTIME_ID);
            timing->cpu_ns = cpu_start && cpu_end ? cpu_end - cpu_start : 0;
            timing->end_ns = monotonic_ns();
        }
        state->filled |= 1u << page;
        state->prepared = page;
    }
    state->prepared_slot = slot;
    state->next_slot = slot + 1;
}

static void sample_schedstat(int fd, struct fx_transition_frame *frame)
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

static int submit_prepared(int fd, uint32_t crtc, struct fx_transition_state *state)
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

/* Start or continue a transition with at most one flip in flight. Python owns all pages
 * before and after this call. The two other fds are watched, never consumed. */
int fx_transition(int fd, uint32_t crtc, int input_fd, int wake_fd,
                  struct fx_transition_state *state, const uint8_t *old,
                  const uint8_t *next, unsigned width, unsigned reverse,
                  const unsigned *progress)
{
    if (!state->slots || state->slots > MAX_SLOTS || !state->period_ns)
        return -EINVAL;
    struct pollfd fds[] = {{fd, POLLIN, 0}, {input_fd, POLLIN, 0}, {wake_fd, POLLIN, 0}};
    if (state->pending < 0) {
        /* Leave an already-readable safety or touch wake with the UI loop.
         * Hand off without putting a flip in flight during its processing. */
        int ready = poll(fds + 1, 2, 0);
        if (ready < 0)
            return errno == EINTR ? 4 : -errno;
        if (ready)
            return !!fds[1].revents + 2 * !!fds[2].revents;
        if (state->next_slot < state->slots && state->first_deadline_ns
            && monotonic_ns() >= state->first_deadline_ns) {
            state->next_slot = state->slots;
            state->first_timed_out = 1;
        }
        prepare_transition(state, old, next, width, reverse, progress);
        if (state->prepared_slot != state->slots && state->first_deadline_ns
            && monotonic_ns() >= state->first_deadline_ns) {
            /* Neither the front nor a submitted page has been changed. */
            state->next_slot = state->slots;
            state->prepared = -1;
            state->first_timed_out = 1;
            prepare_transition(state, old, next, width, reverse, progress);
        }
        int status = submit_prepared(fd, crtc, state);
        if (status)
            return status;
    }
    while (state->pending >= 0) {
        prepare_transition(state, old, next, width, reverse, progress);
        uint64_t now = monotonic_ns();
        unsigned left_ns = now >= state->deadline_ns ? 0 : state->deadline_ns - now;
        int timeout = (left_ns + 999999) / 1000000;
        int ready = poll(fds, 3, timeout);
        if (ready < 0)
            return errno == EINTR ? 4 : -errno;
        if (!ready)
            return -ETIMEDOUT;
        if (fds[0].revents & POLLIN) {
            struct fx_transition_frame *frame = &state->frames[state->count];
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
                if (!state->first_frame_ns)
                    state->first_frame_ns = frame->confirmed_ns;
                if (state->prepared >= 0 && state->prepared_slot < next_presentable_slot(state)) {
                    state->prepared = -1;
                    prepare_transition(state, old, next, width, reverse, progress);
                }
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
