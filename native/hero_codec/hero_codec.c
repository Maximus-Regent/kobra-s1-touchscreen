#include <limits.h>
#include <stddef.h>
#include <stdint.h>

#include "lz4.h"
#include "lz4hc.h"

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
    return LZ4_compress_HC(src, dst, (int)src_bytes, (int)dst_bytes, LZ4HC_CLEVEL_DEFAULT);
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
