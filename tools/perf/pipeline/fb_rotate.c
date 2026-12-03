/* Test a fused, forward-writing XRGB8888 180-degree copy to the framebuffer. */
#include <stdint.h>
#ifdef __ARM_NEON
#include <arm_neon.h>
#endif

void pipeline_rotate_180(const uint32_t *src, uint32_t *dst, int width, int height,
                         int src_stride, int dst_stride)
{
    for (int y = 0; y < height; ++y) {
        const uint32_t *right = src + (height - 1 - y) * src_stride + width;
        uint32_t *out = dst + y * dst_stride;
        int remaining = width;
#ifdef __ARM_NEON
        /* Four pixels per vector, reverse within and then across the lanes.
         * Group four vectors to allow a contiguous 64-byte burst to fbdev. */
        while (remaining >= 16) {
            right -= 16;
            uint32x4_t a = vrev64q_u32(vld1q_u32(right + 12));
            uint32x4_t b = vrev64q_u32(vld1q_u32(right + 8));
            uint32x4_t c = vrev64q_u32(vld1q_u32(right + 4));
            uint32x4_t d = vrev64q_u32(vld1q_u32(right));
            vst1q_u32(out, vcombine_u32(vget_high_u32(a), vget_low_u32(a)));
            vst1q_u32(out + 4, vcombine_u32(vget_high_u32(b), vget_low_u32(b)));
            vst1q_u32(out + 8, vcombine_u32(vget_high_u32(c), vget_low_u32(c)));
            vst1q_u32(out + 12, vcombine_u32(vget_high_u32(d), vget_low_u32(d)));
            out += 16;
            remaining -= 16;
        }
#endif
        while (remaining-- > 0) *out++ = *--right;
    }
}

/* Mirror just the committed damage into the next KMS back buffer. */
void pipeline_copy_rect(const uint32_t *restrict src, uint32_t *restrict dst,
                        int width, int height, int src_stride, int dst_stride)
{
    for (int y = 0; y < height; ++y) {
        for (int x = 0; x < width; ++x) dst[x] = src[x];
        src += src_stride;
        dst += dst_stride;
    }
}
