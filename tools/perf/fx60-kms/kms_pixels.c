#include <stdint.h>
#ifdef __ARM_NEON
#include <arm_neon.h>
#endif

#define WIDTH 800
#define HEIGHT 480

void kms_flush_stores(void)
{
#ifdef __ARM_NEON
    __asm__ __volatile__("dsb st" ::: "memory");
#endif
}

static void copy_pixels(uint32_t *dst, const uint32_t *src, unsigned count)
{
    unsigned x = 0;
#ifdef __ARM_NEON
    for (; x + 16 <= count; x += 16) {
        vst1q_u32(dst + x, vld1q_u32(src + x));
        vst1q_u32(dst + x + 4, vld1q_u32(src + x + 4));
        vst1q_u32(dst + x + 8, vld1q_u32(src + x + 8));
        vst1q_u32(dst + x + 12, vld1q_u32(src + x + 12));
    }
#endif
    for (; x < count; ++x)
        dst[x] = src[x];
}

void kms_copy(uint32_t *dst, unsigned stride, const uint32_t *src)
{
    for (unsigned y = 0; y < HEIGHT; ++y)
        copy_pixels(dst + y * stride, src + y * WIDTH, WIDTH);
}

void kms_slide(uint32_t *dst, unsigned stride, const uint32_t *left,
               const uint32_t *right, unsigned x)
{
    for (unsigned y = 0; y < HEIGHT; ++y) {
        uint32_t *row = dst + y * stride;
        copy_pixels(row, left + y * WIDTH + x, WIDTH - x);
        copy_pixels(row + WIDTH - x, right + y * WIDTH, x);
    }
}

void kms_fade(uint32_t *dst, unsigned stride, const uint32_t *from,
              const uint32_t *to, unsigned weight)
{
    if (weight == 0 || weight == 256) {
        kms_copy(dst, stride, weight == 0 ? from : to);
        return;
    }
    for (unsigned y = 0; y < HEIGHT; ++y) {
        uint8_t *out = (uint8_t *)(dst + y * stride);
        const uint8_t *old = (const uint8_t *)(from + y * WIDTH);
        const uint8_t *next = (const uint8_t *)(to + y * WIDTH);
#ifdef __ARM_NEON
        uint8x8_t a = vdup_n_u8(256 - weight);
        uint8x8_t b = vdup_n_u8(weight);
        for (unsigned x = 0; x < WIDTH * 4; x += 16) {
            uint8x16_t p = vld1q_u8(old + x);
            uint8x16_t q = vld1q_u8(next + x);
            uint16x8_t lo = vmlal_u8(vmull_u8(vget_low_u8(p), a), vget_low_u8(q), b);
            uint16x8_t hi = vmlal_u8(vmull_u8(vget_high_u8(p), a), vget_high_u8(q), b);
            vst1q_u8(out + x, vcombine_u8(vrshrn_n_u16(lo, 8), vrshrn_n_u16(hi, 8)));
        }
#else
        for (unsigned x = 0; x < WIDTH * 4; ++x)
            out[x] = (old[x] * (256 - weight) + next[x] * weight + 128) >> 8;
#endif
    }
}
