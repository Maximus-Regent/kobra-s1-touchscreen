#include <stdint.h>

static unsigned mul8(unsigned a, unsigned b)
{
    unsigned prod = a * b + 128u;
    return (prod + (prod >> 8)) >> 8;
}

/* Build a BGR texture with the optional progress track behind the fill. */
void hero_display_compose(uint8_t *face, const uint8_t *track, const uint8_t *shape, const uint8_t *text,
                          unsigned pixels, unsigned track_colour, unsigned colour, unsigned ink, unsigned opacity)
{
    unsigned bg[3], rgb[3], fg[3];
    for (unsigned c = 0; c < 3; c++) {
        bg[c] = (track_colour >> (c * 8)) & 255u;
        rgb[c] = mul8((colour >> (c * 8)) & 255u, opacity);
        fg[c] = mul8((ink >> (c * 8)) & 255u, opacity);
    }
    for (unsigned i = 0; i < pixels; i++, face += 3) {
        unsigned coverage = track ? track[i] : 0;
        for (unsigned c = 0; c < 3; c++) {
            unsigned base = mul8(coverage, bg[c]);
            unsigned value = (base * (255u - shape[i]) + rgb[c] * shape[i] + 127u) / 255u;
            face[c] = (uint8_t)((value * (255u - text[i]) + fg[c] * text[i] + 127u) / 255u);
        }
    }
}

/* Output an opaque ARGB8888 delta in byte order B,G,R,A. With LVGL additive
 * blending, an opaque zero delta leaves the destination byte-for-byte intact. */
static inline void project(uint8_t *tile, const uint8_t *gain, const uint8_t *uv,
                           const uint8_t *face, unsigned pixels, unsigned width, unsigned height, unsigned unit)
{
    const unsigned last_x = width - 1, last_y = height - 1, stride = 3 * width;
    for (unsigned i = 0; i < pixels; i++, tile += 4, uv += 2) {
        tile[3] = 255;
        if (!gain[i]) {
            tile[0] = tile[1] = tile[2] = 0;
            continue;
        }
        unsigned u = uv[0] * last_x, v = uv[1] * last_y;
        if (unit == 256u) {
            /* The fitted grids are at most 128 texels per side, so UV 255
             * maps exactly to the last texel in this approximation. */
            u += (u + 128u) >> 8;
            v += (v + 128u) >> 8;
        }
        const uint8_t *tl = face + stride * (v / unit) + 3u * (u / unit);
        unsigned dx = u % unit, dy = v % unit;
        unsigned right = dx ? 3u : 0u, bottom = dy ? stride : 0u;
        unsigned w00 = (unit - dx) * (unit - dy), w10 = dx * (unit - dy);
        unsigned w01 = (unit - dx) * dy, w11 = dx * dy;
        for (unsigned c = 0; c < 3; c++) {
            unsigned sample = (tl[c] * w00 + tl[right + c] * w10 + tl[bottom + c] * w01 +
                               tl[bottom + right + c] * w11 + unit * unit / 2) / (unit * unit);
            tile[c] = (uint8_t)mul8(gain[i], sample);
        }
    }
}

void hero_display_project(uint8_t *tile, const uint8_t *gain, const uint8_t *uv,
                          const uint8_t *face, unsigned pixels, unsigned width, unsigned height)
{
    /* Preserve the original sampler for the front view. Select the kernel
     * once per tile, with constant divisors in both inner loops. */
    if (width == 200u && height == 120u)
        project(tile, gain, uv, face, pixels, 200u, 120u, 255u);
    else
        project(tile, gain, uv, face, pixels, width, height, 256u);
}

/* The 200x120 entry points also support the original mask archive and benchmark. */
void hero_display_face_with_track(uint8_t *face, const uint8_t *track, const uint8_t *shape, const uint8_t *text,
                                  unsigned track_colour, unsigned colour, unsigned ink, unsigned opacity)
{
    hero_display_compose(face, track, shape, text, 200u * 120u, track_colour, colour, ink, opacity);
}

void hero_display_gather(uint8_t *tile, const uint8_t *gain, const uint8_t *uv,
                         const uint8_t *face, unsigned pixels)
{
    project(tile, gain, uv, face, pixels, 200u, 120u, 255u);
}
