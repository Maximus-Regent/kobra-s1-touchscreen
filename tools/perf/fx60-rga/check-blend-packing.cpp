#include <cassert>
#include "fx_blend_probe.h"

void imsetOpacity(rga_buffer_t *buffer, uint8_t alpha)
{
    buffer->global_alpha = alpha;
}

int main()
{
    rga_buffer_t foreground = {}, destination = {}, background = {};
    foreground.handle = 11;
    destination.handle = 22;
    background.handle = 33;
    foreground.wstride = destination.wstride = background.wstride = 800;
    for (int variant = 0; variant < 3; ++variant) {
        const auto p = pack_blend_probe(variant, foreground, destination, background);
        const int format = variant == 0 ? RK_FORMAT_BGRX_8888 : RK_FORMAT_BGRA_8888;
        assert(p.foreground.handle == 11 && p.destination.handle == 22 && p.background.handle == 33);
        assert(p.foreground.wstride == 800 && p.destination.wstride == 800 && p.background.wstride == 800);
        assert(p.foreground.format == format && p.destination.format == format && p.background.format == format);
        assert(p.foreground.global_alpha == 128 && p.destination.global_alpha == 255 && p.background.global_alpha == 255);
        assert(p.roi.x == 0 && p.roi.y == 0 && p.roi.width == 64 && p.roi.height == 64);
        assert(p.usage == (IM_SYNC | IM_ALPHA_BLEND_SRC_OVER | (variant == 2 ? IM_ALPHA_BLEND_PRE_MUL : 0)));
    }
    assert(foreground.global_alpha == 0 && foreground.format == 0);
    const auto frame = pack_blend_probe(2, foreground, destination, background, {0, 0, 696, 480}, 217);
    assert(frame.foreground.global_alpha == 217 && frame.roi.width == 696 && frame.roi.height == 480);
}
