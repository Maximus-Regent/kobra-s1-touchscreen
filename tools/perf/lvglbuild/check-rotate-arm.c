#include "lvgl.h"
#include "src/draw/sw/lv_draw_sw.h"
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

enum { WIDTH = 800, HEIGHT = 480 };

static void check_rect(unsigned left, unsigned top, unsigned width, unsigned height,
                       unsigned source_stride)
{
    uint32_t *source = calloc(height * source_stride, sizeof(*source));
    uint32_t *page = calloc(WIDTH * HEIGHT, sizeof(*page));
    assert(source && page);
    for (unsigned y = 0; y < height; ++y) {
        for (unsigned x = 0; x < width; ++x) {
            source[y * source_stride + x] = 0xa5000000u | (y << 10) | x;
        }
    }
    const unsigned dest_x = WIDTH - left - width;
    const unsigned dest_y = HEIGHT - top - height;
    lv_draw_sw_rotate(source, page + dest_y * WIDTH + dest_x, width, height,
                      source_stride * sizeof(*source), WIDTH * sizeof(*page),
                      LV_DISPLAY_ROTATION_180, LV_COLOR_FORMAT_XRGB8888);
    for (unsigned y = 0; y < HEIGHT; ++y) {
        for (unsigned x = 0; x < WIDTH; ++x) {
            uint32_t expected = 0;
            if (x >= dest_x && x < dest_x + width && y >= dest_y && y < dest_y + height) {
                expected = source[(dest_y + height - 1 - y) * source_stride + dest_x + width - 1 - x];
            }
            assert(page[y * WIDTH + x] == expected);
        }
    }
    free(source);
    free(page);
}

int main(void)
{
    check_rect(0, 0, 800, 480, 800);
    check_rect(147, 55, 141, 73, 144);
    check_rect(689, 402, 82, 32, 84);
    puts("ARM LVGL XRGB8888 180-degree flush matched a full frame and two strided damage rectangles");
    return 0;
}
