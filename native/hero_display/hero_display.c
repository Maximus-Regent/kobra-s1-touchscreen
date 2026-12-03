#include <stdint.h>

#define FACE_W 200u
#define FACE_H 120u

static unsigned mul8(unsigned a, unsigned b)
{
    return (a * b + 127u) / 255u;
}

/* Build a BGR texture with the optional progress track behind the fill. */
void hero_display_face_with_track(uint8_t *face, const uint8_t *track, const uint8_t *shape, const uint8_t *text,
                                  unsigned track_colour, unsigned colour, unsigned ink, unsigned opacity)
{
    unsigned bg[3], rgb[3], fg[3];
    for (unsigned c = 0; c < 3; c++) {
        bg[c] = (track_colour >> (c * 8)) & 255u;
        rgb[c] = mul8((colour >> (c * 8)) & 255u, opacity);
        fg[c] = mul8((ink >> (c * 8)) & 255u, opacity);
    }
    for (unsigned i = 0; i < FACE_W * FACE_H; i++, face += 3) {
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
void hero_display_gather(uint8_t *tile, const uint8_t *gain, const uint8_t *uv,
                         const uint8_t *face, unsigned pixels)
{
    for (unsigned i = 0; i < pixels; i++, tile += 4, uv += 2) {
        tile[3] = 255;
        if (!gain[i]) {
            tile[0] = tile[1] = tile[2] = 0;
            continue;
        }
        unsigned u = uv[0] * (FACE_W - 1), v = uv[1] * (FACE_H - 1);
        const uint8_t *tl = face + 3 * (v / 255u * FACE_W + u / 255u);
        unsigned dx = u % 255u, dy = v % 255u;
        unsigned right = dx ? 3u : 0u, bottom = dy ? 3u * FACE_W : 0u;
        unsigned w00 = (255u - dx) * (255u - dy), w10 = dx * (255u - dy);
        unsigned w01 = (255u - dx) * dy, w11 = dx * dy;
        for (unsigned c = 0; c < 3; c++) {
            unsigned sample = (tl[c] * w00 + tl[right + c] * w10 + tl[bottom + c] * w01 +
                               tl[bottom + right + c] * w11 + 32512u) / 65025u;
            tile[c] = (uint8_t)mul8(gain[i], sample);
        }
    }
}
