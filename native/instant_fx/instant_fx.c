/* Compose one native-size frame with FX60's existing NEON row operations. */
#include "fx60.h"
#include <string.h>

void instant_fx_frame(uint8_t *out, const uint8_t *old, const uint8_t *next,
                      unsigned slide, unsigned value, unsigned reverse)
{
    const unsigned content = 696;
    const unsigned content_bytes = content * 4;
    for (unsigned y = 0; y < FX_HEIGHT; y++) {
        if (slide) {
            fx_slide_row(out, old, next, content, value, reverse, 1);
        } else {
            fx_fade_row(out, old, next, content_bytes, value);
        }
        memcpy(out + content_bytes, next + content_bytes, FX_STRIDE - content_bytes);
        out += FX_STRIDE;
        old += FX_STRIDE;
        next += FX_STRIDE;
    }
}
