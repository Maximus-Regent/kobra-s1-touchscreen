#include <stddef.h>
#include <stdint.h>

#ifdef __ARM_NEON
#include <arm_neon.h>
#endif

#define EXPORT __attribute__((visibility("default")))

EXPORT void thumb_alpha(uint8_t *alpha, const uint8_t *src, unsigned count)
{
#ifdef __ARM_NEON
    for (; count >= 16; count -= 16, src += 64, alpha += 16)
        vst1q_u8(alpha, vld4q_u8(src).val[3]);
#endif
    for (unsigned i = 0; i < count; ++i)
        alpha[i] = src[4 * i + 3];
}

// Python's round() uses ties-to-even. Keep binary64 arithmetic and operation
// order for the lift (the ARM build disables FP contraction).
static unsigned round_even(double value)
{
    unsigned whole = value;
    double fraction = value - whole;
    return whole + (fraction > 0.5 || (fraction == 0.5 && (whole & 1)));
}

static double luma(unsigned b, unsigned g, unsigned r)
{
    return (722 * b + 7152 * g + 2126 * r) / 10000.0;
}

EXPORT void thumb_histogram(const uint8_t *src, unsigned pitch, unsigned width,
                            unsigned stride, unsigned first, unsigned last,
                            uint32_t *hist, const uint16_t *linear, const uint8_t *srgb)
{
    unsigned columns = width < stride ? width : stride;
    for (unsigned row = first; row < last; ++row) {
        const uint8_t *line = src + (size_t)row * stride * pitch;
        for (unsigned x = row % columns; x < width; x += columns) {
            const uint8_t *p = line + 4 * x;
            unsigned a = p[3];
            if (a < 9)
                continue;
            unsigned b = p[0], g = p[1], r = p[2];
            // Integer weights implement the same rounding as binary64 here:
            // all half-integers are exact, and adjacent values are 0.0001 apart.
            unsigned sum = 722 * linear[b] + 7152 * linear[g] + 2126 * linear[r];
            unsigned index = (sum + 4999 + ((sum / 10000) & 1)) / 10000;
            unsigned shade = (b == g && g == r) ? b : srgb[index];
            if (a == 255)
                hist[shade]++;
            else
                hist[256 + shade] += a;
        }
    }
}

static uint8_t blend(unsigned color, unsigned alpha, unsigned base)
{
    return (alpha * color + (255 - alpha) * base + 127) / 255;
}

static void flatten_row(uint8_t *dst, const uint8_t *src, unsigned count,
                        const uint8_t *well, int keep_alpha)
{
#ifdef __ARM_NEON
    for (; count >= 8; count -= 8, src += 32, dst += 32) {
        uint8x8x4_t pixels = vld4_u8(src);
        uint8x8_t alpha = pixels.val[3];
        uint8x8_t inverse = vmvn_u8(alpha);
        for (unsigned c = 0; c < 3; ++c) {
            uint16x8_t sum = vmull_u8(alpha, pixels.val[c]);
            sum = vmlal_u8(sum, inverse, vdup_n_u8(well[c]));
            // Exact division by 255 with rounding for sums up to 65025.
            sum = vaddq_u16(sum, vdupq_n_u16(128));
            pixels.val[c] = vshrn_n_u16(vaddq_u16(sum, vshrq_n_u16(sum, 8)), 8);
        }
        if (!keep_alpha)
            pixels.val[3] = vdup_n_u8(255);
        vst4_u8(dst, pixels);
    }
#endif
    for (unsigned i = 0; i < count; ++i, src += 4, dst += 4) {
        for (unsigned c = 0; c < 3; ++c)
            dst[c] = blend(src[c], src[3], well[c]);
        dst[3] = keep_alpha ? src[3] : 255;
    }
}

EXPORT void thumb_flatten(uint8_t *dst, const uint8_t *src, unsigned pitch,
                          unsigned width, unsigned offset, unsigned count,
                          const uint8_t *well, int keep_alpha)
{
    unsigned column = offset % width;
    src += (size_t)(offset / width) * pitch + 4 * column;
    dst += 4 * offset;
    while (count) {
        unsigned span = width - column;
        if (span > count)
            span = count;
        flatten_row(dst, src, span, well, keep_alpha);
        count -= span;
        if (!count)
            break;
        dst += 4 * span;
        src += pitch - 4 * column;
        column = 0;
    }
}

static unsigned recover(unsigned mixed, unsigned alpha, unsigned base)
{
    int covered = (int)(mixed * 255 + alpha / 2) - (int)((255 - alpha) * base);
    // Negative results clamp to zero, so C truncation and Python floor agree.
    return covered <= 0 ? 0 : (unsigned)covered >= 255 * alpha ? 255 : (unsigned)covered / alpha;
}

static void lift_pixel(uint8_t *p, const uint8_t *well, const uint8_t *curve,
                       const uint16_t *linear, const uint8_t *srgb,
                       unsigned shoulder, unsigned linear_max)
{
    unsigned alpha = p[3];
    if (!alpha) {
        for (unsigned c = 0; c < 4; ++c)
            p[c] = well[c];
        return;
    }
    unsigned rgb[3];
    for (unsigned c = 0; c < 3; ++c)
        rgb[c] = alpha == 255 ? p[c] : recover(p[c], alpha, well[c]);
    if (rgb[0] == rgb[1] && rgb[1] == rgb[2]) {
        rgb[0] = rgb[1] = rgb[2] = curve[rgb[0]];
    } else {
        unsigned b = linear[rgb[0]], g = linear[rgb[1]], r = linear[rgb[2]];
        double light = luma(b, g, r);
        unsigned shade = srgb[round_even(light)];
        if (shade < shoulder) {
            unsigned peak = b > g ? b : g;
            if (r > peak)
                peak = r;
            double target = linear[curve[shade]];
            double gain = target / light;
            double clip_gain = (linear_max - target) / (peak - light);
            if (clip_gain < gain)
                gain = clip_gain;
            rgb[0] = srgb[round_even(target + (b - light) * gain)];
            rgb[1] = srgb[round_even(target + (g - light) * gain)];
            rgb[2] = srgb[round_even(target + (r - light) * gain)];
        }
    }
    for (unsigned c = 0; c < 3; ++c)
        p[c] = alpha == 255 ? rgb[c] : blend(rgb[c], alpha, well[c]);
    p[3] = 255;
}

EXPORT void thumb_lift(uint8_t *pixels, unsigned count, const uint8_t *well,
                       const uint8_t *curve, const uint16_t *linear, const uint8_t *srgb,
                       unsigned shoulder, unsigned linear_max)
{
#ifdef __ARM_NEON
    // Opaque greys use the curve directly. Chromatic pixels require binary64
    // to preserve hue and rounding; ARMv7 NEON only supports binary32.
    for (; count >= 8; count -= 8, pixels += 32) {
        uint8x8x4_t group = vld4_u8(pixels);
        uint8x8_t grey = vand_u8(vceq_u8(group.val[0], group.val[1]),
                                 vceq_u8(group.val[1], group.val[2]));
        if (vget_lane_u64(vreinterpret_u64_u8(vand_u8(grey, group.val[3])), 0) == UINT64_MAX) {
            uint8_t shades[8];
            vst1_u8(shades, group.val[0]);
            for (unsigned i = 0; i < 8; ++i)
                shades[i] = curve[shades[i]];
            group.val[0] = group.val[1] = group.val[2] = vld1_u8(shades);
            vst4_u8(pixels, group);
        } else {
            for (unsigned i = 0; i < 8; ++i)
                lift_pixel(pixels + 4 * i, well, curve, linear, srgb, shoulder, linear_max);
        }
    }
#endif
    for (unsigned i = 0; i < count; ++i)
        lift_pixel(pixels + 4 * i, well, curve, linear, srgb, shoulder, linear_max);
}

static unsigned span_sum(const uint8_t *src, unsigned count, unsigned step)
{
    unsigned result = 0;
#ifdef __ARM_NEON
    if (step == 1) {
        for (; count >= 8; count -= 8, src += 8) {
            uint16x4_t pairs = vpaddl_u8(vld1_u8(src));
            uint32x2_t quads = vpaddl_u16(pairs);
            result += vget_lane_u32(vpadd_u32(quads, quads), 0);
        }
    }
#endif
    for (unsigned i = 0; i < count; ++i)
        result += src[i * step];
    return result;
}

#ifdef __ARM_NEON
static uint16x8_t load_channel(const uint8_t *src, unsigned step, unsigned component)
{
    return vmovl_u8(step == 1 ? vld1_u8(src) : vld4_u8(src).val[component]);
}
#endif

EXPORT void thumb_area(uint8_t *dst, const uint8_t *src, unsigned width, unsigned height,
                       unsigned size, unsigned step, unsigned component, unsigned horizontal,
                       unsigned first, unsigned last)
{
    unsigned original = horizontal ? width : height;
    unsigned pitch = width * step;
    unsigned rounding = original / 2;
    // Compute each span once. Its fractional coverage is in units of 1/size.
    for (unsigned i = horizontal ? 0 : first; i < (horizontal ? size : last); ++i) {
        unsigned start = i * original / size;
        unsigned end = (i + 1) * original / size;
        unsigned head = size - i * original % size;
        unsigned tail = (i + 1) * original % size;
        if (horizontal) {
            const uint8_t *span = src + start * step + component;
            for (unsigned y = first; y < last; ++y) {
                const uint8_t *p = span + (size_t)y * pitch;
                unsigned sum = p[0] * head;
                if (end > start + 1)
                    sum += size * span_sum(p + step, end - start - 1, step);
                if (tail)
                    sum += p[(end - start) * step] * tail;
                dst[(size_t)y * size + i] = (sum + rounding) / original;
            }
        } else {
            unsigned x = 0;
            uint8_t *out = dst + (size_t)i * width;
            const uint8_t *line = src + (size_t)start * pitch;
#ifdef __ARM_NEON
            if (original <= 256) {
                // 255*original plus rounding must fit in a uint16_t lane.
                for (; x + 8 <= width; x += 8) {
                    const uint8_t *p = line + x * step;
                    uint16x8_t sum = vmulq_n_u16(load_channel(p, step, component), head);
                    for (unsigned row = start + 1; row < end; ++row) {
                        p += pitch;
                        sum = vmlaq_n_u16(sum, load_channel(p, step, component), size);
                    }
                    if (tail)
                        sum = vmlaq_n_u16(sum, load_channel(p + pitch, step, component), tail);
                    uint16_t totals[8];
                    vst1q_u16(totals, vaddq_u16(sum, vdupq_n_u16(rounding)));
                    for (unsigned j = 0; j < 8; ++j)
                        out[x + j] = totals[j] / original;
                }
            }
#endif
            for (; x < width; ++x) {
                const uint8_t *p = line + x * step + component;
                unsigned sum = p[0] * head;
                if (end > start + 1)
                    sum += size * span_sum(p + pitch, end - start - 1, pitch);
                if (tail)
                    sum += p[(size_t)(end - start) * pitch] * tail;
                out[x] = (sum + rounding) / original;
            }
        }
    }
}
