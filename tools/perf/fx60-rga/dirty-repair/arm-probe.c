#include <stdbool.h>
#include <stdint.h>
#include "lvgl.h"
#include "src/misc/lv_area_private.h"

/* The deployed shim exports these even when the LVGL feature flag is off. */
lv_result_t lv_snapshot_take_to_draw_buf(lv_obj_t *, lv_color_format_t, lv_draw_buf_t *);
int fx_snapshot_repair(lv_obj_t *, uint8_t *, uint8_t *, const lv_area_t *, unsigned);
int fx_snapshot_bounds(lv_obj_t *, lv_area_t *);

enum { WIDTH = 800, HEIGHT = 480, STRIDE = WIDTH * 4, PIXELS = WIDTH * HEIGHT };
static uint32_t scratch[PIXELS] __attribute__((aligned(64)));
static uint32_t cached[PIXELS] __attribute__((aligned(64)));
static uint32_t reference[PIXELS] __attribute__((aligned(64)));
static lv_obj_t * root;
static lv_obj_t * labels[4];
static const lv_color_format_t format = LV_COLOR_FORMAT_XRGB8888;

int probe_full(uint32_t * pixels)
{
    lv_draw_buf_t draw;
    if(lv_draw_buf_init(&draw, WIDTH, HEIGHT, format, STRIDE, scratch, sizeof(scratch)) != LV_RESULT_OK ||
       lv_snapshot_take_to_draw_buf(root, format, &draw) != LV_RESULT_OK) return 0;
    lv_draw_sw_rotate(scratch, pixels, WIDTH, HEIGHT, STRIDE, STRIDE, LV_DISPLAY_ROTATION_180, format);
    return 1;
}

int probe_init(void)
{
    lv_init();
    lv_display_t * display = lv_display_create(WIDTH, HEIGHT);
    lv_display_set_color_format(display, format);
    root = lv_obj_create(NULL);
    lv_obj_remove_style_all(root);
    lv_obj_set_style_bg_color(root, lv_color_hex(0x171a23), 0);
    lv_obj_set_style_bg_opa(root, LV_OPA_COVER, 0);
    lv_obj_remove_flag(root, LV_OBJ_FLAG_SCROLLABLE);
    for(int i = 0; i < 14; ++i) {
        lv_obj_t * box = lv_obj_create(root);
        lv_obj_set_pos(box, 111 + i % 4 * 167, 59 + i / 4 * 96);
        lv_obj_set_size(box, 150, 86);
        lv_obj_t * text = lv_label_create(box);
        lv_label_set_text(text, "Standby");
    }
    for(unsigned i = 0; i < 4; ++i) {
        lv_obj_t * label = labels[i] = lv_label_create(root);
        if(i < 2) {
            lv_obj_set_style_text_font(label, &lv_font_montserrat_22, 0);
            lv_obj_set_pos(label, 380 + i * 92, 18);
            lv_obj_set_size(label, 48, 26);
        }
        else {
            lv_obj_set_style_text_font(label, &lv_font_montserrat_48, 0);
            lv_obj_set_pos(label, 123, 158 + (i - 2) * 176);
        }
        lv_label_set_text(label, "23\xc2\xb0");
    }
    lv_obj_update_layout(root);
    return probe_full(cached);
}

int probe_sample(unsigned step, bool clipped, unsigned count)
{
    lv_area_t areas[4];
    int visible[4];
    if(count != 2 && count != 4) return 0;
    for(unsigned i = 0; i < count; ++i) {
        lv_obj_t * label = labels[i];
        visible[i] = fx_snapshot_bounds(label, &areas[i]);
        if(visible[i] < 0) return 0;
        if(i == 2 && step % 4 == 2) {
            lv_obj_add_flag(label, LV_OBJ_FLAG_HIDDEN);
        }
        else {
            lv_obj_remove_flag(label, LV_OBJ_FLAG_HIDDEN);
            const char * text = step % 4 == 0 ? "186\xc2\xb0" :
                                step % 4 == 1 ? "9\xc2\xb0" : "86\xc2\xb0";
            lv_label_set_text(label, text);
        }
    }
    lv_obj_update_layout(root);
    for(unsigned i = 0; i < count; ++i) {
        lv_area_t after;
        const int now_visible = fx_snapshot_bounds(labels[i], &after);
        if(now_visible < 0 || (!visible[i] && !now_visible)) return 0;
        if(!visible[i]) areas[i] = after;
        else if(now_visible) lv_area_join(&areas[i], &areas[i], &after);
    }
    return clipped ? fx_snapshot_repair(root, (uint8_t *)scratch, (uint8_t *)cached, areas, count) :
           probe_full(cached);
}

int probe_rgb_equal(void)
{
    if(!probe_full(reference)) return 0;
    for(unsigned i = 0; i < PIXELS; ++i) {
        if((cached[i] ^ reference[i]) & 0xffffffU) return 0;
    }
    return 1;
}
