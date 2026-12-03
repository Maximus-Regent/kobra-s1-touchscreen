#pragma once

#include <cstddef>
#include "im2d.h"

#if defined(__arm__)
// imsetOpacity in the cached ARM archive stores the supplied value at 0x24.
static_assert(offsetof(rga_buffer_t, global_alpha) == 0x24);
#endif

struct BlendProbeRequest {
    rga_buffer_t foreground;
    rga_buffer_t destination;
    rga_buffer_t background;
    im_rect roi;
    int usage;
};

inline BlendProbeRequest pack_blend_probe(int variant, rga_buffer_t foreground,
                                          rga_buffer_t destination, rga_buffer_t background,
                                          im_rect roi = {0, 0, 64, 64}, uint8_t opacity = 128)
{
    // All probe pixels have alpha 255. BGRA and BGRX differ in whether the
    // hardware consumes that byte, with the same stored BGR order in both.
    const int format = variant == 0 ? RK_FORMAT_BGRX_8888 : RK_FORMAT_BGRA_8888;
    foreground.format = destination.format = background.format = format;
    imsetOpacity(&foreground, opacity);
    imsetOpacity(&destination, 255);
    imsetOpacity(&background, 255);
    int usage = IM_SYNC | IM_ALPHA_BLEND_SRC_OVER;
    if (variant == 2)
        usage |= IM_ALPHA_BLEND_PRE_MUL;
    return {foreground, destination, background, roi, usage};
}
