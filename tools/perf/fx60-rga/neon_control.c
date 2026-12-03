#include "fx60.h"
#include <string.h>

void neon_compose(uint8_t *out, const uint8_t *old, const uint8_t *next, unsigned width,
                  unsigned fade, unsigned progress, unsigned reverse, unsigned rail)
{
    const unsigned bytes = width * 4;
    for (unsigned row = 0; row < FX_HEIGHT; ++row) {
        if (fade)
            fx_fade_row(out, old, next, bytes, progress);
        else
            fx_slide_row(out, old, next, width, progress, reverse, 1);
        if (rail)
            memcpy(out + bytes, next + bytes, FX_STRIDE - bytes);
        out += FX_STRIDE;
        old += FX_STRIDE;
        next += FX_STRIDE;
    }
    __asm__ volatile("dsb st" ::: "memory");
}
