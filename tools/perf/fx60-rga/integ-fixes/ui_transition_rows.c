#include <stdint.h>
#include <string.h>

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
