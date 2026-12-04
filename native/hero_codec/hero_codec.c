#include <limits.h>
#include <stddef.h>
#include <stdint.h>

#include "lz4.h"

#ifdef __ARM_NEON
#include <arm_neon.h>
#endif

#define EXPORT __attribute__((visibility("default")))

EXPORT int kobra_lz4_decode(const void *src, size_t src_bytes, void *dst, size_t dst_bytes)
{
    if (!src_bytes || !dst_bytes || src_bytes > INT_MAX || dst_bytes > INT_MAX)
        return -1;
    int size = LZ4_decompress_safe(src, dst, (int)src_bytes, (int)dst_bytes);
    return size == (int)dst_bytes ? 0 : -1;
}

EXPORT int kobra_lz4_encode(const void *src, size_t src_bytes, void *dst, size_t dst_bytes)
{
    if (!src_bytes || !dst_bytes || src_bytes > LZ4_MAX_INPUT_SIZE || dst_bytes > INT_MAX)
        return 0;
    return LZ4_compress_default(src, dst, (int)src_bytes, (int)dst_bytes);
}

EXPORT void kobra_expand_mask(uint8_t *dst, const uint8_t *alpha, unsigned width, unsigned height, int dark)
{
    unsigned color = dark < 0 ? 0xffffffu : (unsigned)dark;
    for (unsigned y = 0; y < height; ++y) {
        for (unsigned x = 0; x < width; ++x, ++alpha, dst += 4) {
            if (dark >= 0 && *alpha < 40 && x > 0 && x + 1 < width && y > 0 && y + 1 < height &&
                (alpha[-1] >= 40 || alpha[1] >= 40 || *(alpha - width) >= 40 || alpha[width] >= 40)) {
                dst[0] = 0xd6;
                dst[1] = 0xbf;
                dst[2] = 0xac;
                dst[3] = 0x50;
            } else {
                dst[0] = (uint8_t)color;
                dst[1] = (uint8_t)(color >> 8);
                dst[2] = (uint8_t)(color >> 16);
                dst[3] = *alpha;
            }
        }
    }
}

static unsigned byte_at(uint32_t color, unsigned channel)
{
    return (color >> (8 * channel)) & 255;
}

static unsigned tone_scalar(unsigned numerator, unsigned divisor)
{
    unsigned quotient = numerator / divisor;
    unsigned twice_remainder = 2 * (numerator - quotient * divisor);
    quotient += twice_remainder > divisor || (twice_remainder == divisor && (quotient & 1));
    return quotient < 255 ? quotient : 255;
}

#ifdef __ARM_NEON
static float32x4_t reciprocal(uint32x4_t divisor)
{
    float32x4_t d = vcvtq_f32_u32(divisor);
    float32x4_t r = vrecpeq_f32(d);
    r = vmulq_f32(r, vrecpsq_f32(d, r));
    return vmulq_f32(r, vrecpsq_f32(d, r));
}

static uint16x4_t tone_neon(uint32x4_t numerator, uint32x4_t divisor, float32x4_t inverse)
{
    numerator = vminq_u32(numerator, vmulq_n_u32(divisor, 255));
    uint32x4_t q = vcvtq_u32_f32(vmulq_f32(vcvtq_f32_u32(numerator), inverse));
    // At most one integer boundary can be crossed by the reciprocal error.
    // If q is one above the true floor, the signed remainder is negative
    // and q is already the nearest integer. Compare exact half steps.
    int32x4_t rem = vreinterpretq_s32_u32(vsubq_u32(numerator, vmulq_u32(q, divisor)));
    int32x4_t twice = vshlq_n_s32(rem, 1);
    uint32x4_t above = vcgtq_s32(twice, vreinterpretq_s32_u32(divisor));
    uint32x4_t tie = vceqq_s32(twice, vreinterpretq_s32_u32(divisor));
    uint32x4_t increment = vandq_u32(vorrq_u32(above, vandq_u32(tie, q)), vdupq_n_u32(1));
    return vmovn_u32(vaddq_u32(q, increment));
}

// Exact round-to-nearest division by 255 for sums of byte products.
static uint8x8_t blend8(uint8x8_t front, uint8x8_t back, uint8x8_t alpha)
{
    uint16x8_t sum = vmlal_u8(vmull_u8(front, alpha), back, vmvn_u8(alpha));
    sum = vaddq_u16(sum, vdupq_n_u16(128));
    return vshrn_n_u16(vaddq_u16(sum, vshrq_n_u16(sum, 8)), 8);
}
#endif

// The pack has six byte planes followed by interleaved RGBA details. Output
// is opaque BGRA. A second destination shares the shade and detail blend.
EXPORT void kobra_spool_bgra(const uint8_t *pack, size_t n, uint32_t base,
                            uint32_t flange, uint32_t shine, int dark,
                            uint32_t surface, uint8_t *dst, uint32_t pressed, uint8_t *alt)
{
    const uint8_t *shade = pack, *lift = pack + n, *coverage = pack + 2 * n;
    const uint8_t *rim = pack + 4 * n, *gloss = pack + 5 * n, *details = pack + 6 * n;
    size_t i = 0;
#ifdef __ARM_NEON
    for (; n - i >= 8; i += 8) {
        uint8x8_t alpha = vld1_u8(coverage + i);
        uint8x8x4_t rest, down;
        rest.val[3] = down.val[3] = vdup_n_u8(255);
        if (vget_lane_u64(vreinterpret_u64_u8(alpha), 0) == 0) {
            uint8x16_t blank = vreinterpretq_u8_u32(vdupq_n_u32(surface | 0xff000000u));
            vst1q_u8(dst + 4 * i, blank);
            vst1q_u8(dst + 4 * i + 16, blank);
            if (alt) {
                blank = vreinterpretq_u8_u32(vdupq_n_u32(pressed | 0xff000000u));
                vst1q_u8(alt + 4 * i, blank);
                vst1q_u8(alt + 4 * i + 16, blank);
            }
            continue;
        }
        uint16x8_t divisor = vmovl_u8(vmax_u8(alpha, vdup_n_u8(1)));
        uint16x8_t body, edge, hi, winding;
        if (dark) {
            uint8x8_t rim_alpha = vmin_u8(vld1_u8(rim + i), alpha);
            uint8x8_t rim_gloss = vmin_u8(vld1_u8(gloss + i), rim_alpha);
            body = vsubl_u8(alpha, rim_alpha);
            edge = vsubl_u8(rim_alpha, rim_gloss);
            hi = vmovl_u8(rim_gloss);
            winding = vmull_u8(vld1_u8(lift + i), vdup_n_u8(255));
        } else {
            body = vmull_u8(vld1_u8(shade + i), vdup_n_u8(51));
            divisor = vmulq_n_u16(divisor, 40);
        }
        uint32x4_t d0 = vmovl_u16(vget_low_u16(divisor)), d1 = vmovl_u16(vget_high_u16(divisor));
        float32x4_t r0 = reciprocal(d0), r1 = reciprocal(d1);
        uint8x8x4_t detail = vld4_u8(details + 4 * i);
        for (unsigned c = 0; c < 3; ++c) {
            uint32x4_t n0 = vmull_n_u16(vget_low_u16(body), byte_at(base, c));
            uint32x4_t n1 = vmull_n_u16(vget_high_u16(body), byte_at(base, c));
            if (dark) {
                n0 = vmlal_n_u16(n0, vget_low_u16(edge), byte_at(flange, c));
                n1 = vmlal_n_u16(n1, vget_high_u16(edge), byte_at(flange, c));
                n0 = vmlal_n_u16(n0, vget_low_u16(hi), byte_at(shine, c));
                n1 = vmlal_n_u16(n1, vget_high_u16(hi), byte_at(shine, c));
                n0 = vaddw_u16(n0, vget_low_u16(winding));
                n1 = vaddw_u16(n1, vget_high_u16(winding));
            }
            uint8x8_t tone = vmovn_u16(vcombine_u16(tone_neon(n0, d0, r0), tone_neon(n1, d1, r1)));
            tone = blend8(detail.val[2 - c], tone, detail.val[3]);
            rest.val[c] = blend8(tone, vdup_n_u8(byte_at(surface, c)), alpha);
            if (alt)
                down.val[c] = blend8(tone, vdup_n_u8(byte_at(pressed, c)), alpha);
        }
        vst4_u8(dst + 4 * i, rest);
        if (alt)
            vst4_u8(alt + 4 * i, down);
    }
#endif
    for (; i < n; ++i) {
        unsigned alpha = coverage[i], a = details[4 * i + 3];
        unsigned edge = rim[i] < alpha ? rim[i] : alpha;
        unsigned hi = gloss[i] < edge ? gloss[i] : edge;
        for (unsigned c = 0; c < 3; ++c) {
            unsigned tone = 0;
            if (alpha) {
                unsigned body = byte_at(base, c);
                if (dark) {
                    unsigned value = body * (alpha - edge) + byte_at(flange, c) * (edge - hi) +
                                     byte_at(shine, c) * hi + lift[i] * 255;
                    tone = tone_scalar(value, alpha);
                } else {
                    tone = tone_scalar(body * shade[i] * 51, alpha * 40);
                }
                tone = (tone * (255 - a) + details[4 * i + 2 - c] * a + 127) / 255;
            }
            dst[4 * i + c] = (tone * alpha + byte_at(surface, c) * (255 - alpha) + 127) / 255;
            if (alt)
                alt[4 * i + c] = (tone * alpha + byte_at(pressed, c) * (255 - alpha) + 127) / 255;
        }
        dst[4 * i + 3] = 255;
        if (alt)
            alt[4 * i + 3] = 255;
    }
}
