#include <stdbool.h>
#include "lvgl.h"
#include "src/core/lv_obj_draw_private.h"
#include "src/core/lv_refr_private.h"
#include "src/display/lv_display_private.h"
#include "src/draw/lv_draw_private.h"

enum { WIDTH = 800, HEIGHT = 480, STRIDE = WIDTH * 4 };

/* lv_obj_is_visible also checks screen ownership, which is intentionally
 * irrelevant for the retained destinations. */
int fx_snapshot_bounds(lv_obj_t * obj, lv_area_t * area)
{
    for(lv_obj_t * parent = obj; parent; parent = lv_obj_get_parent(parent)) {
        if(lv_obj_has_flag(parent, LV_OBJ_FLAG_HIDDEN)) return 0;
        if(lv_obj_is_layout_positioned(parent)) return -1;
    }
    lv_obj_get_coords(obj, area);
    const int32_t ext = lv_obj_get_ext_draw_size(obj);
    lv_area_increase(area, ext, ext);
    lv_obj_get_transformed_area(obj, area, LV_OBJ_POINT_TRANSFORM_FLAG_RECURSIVE);
    return 1;
}

/* Use the snapshot layer setup from the pinned LVGL 9.3 snapshot path.
 * Redraw the root with a clip so backgrounds, occlusion and text blending
 * are identical to a full snapshot. Scratch is the existing LVGL draw buffer. */
int fx_snapshot_repair(lv_obj_t * root, uint8_t * scratch, uint8_t * destination,
                       const lv_area_t * areas, unsigned count)
{
    lv_area_t root_area;
    lv_obj_get_coords(root, &root_area);
    if(root_area.x1 != 0 || root_area.y1 != 0 || root_area.x2 != WIDTH - 1 ||
       root_area.y2 != HEIGHT - 1 || lv_obj_get_ext_draw_size(root) != 0) return 0;

    lv_display_t * display = lv_obj_get_display(root);
    lv_display_t * previous_display = lv_refr_get_disp_refreshing();
    lv_layer_t * previous_layer = display->layer_head;
    const lv_color_format_t format = LV_COLOR_FORMAT_XRGB8888;

    for(unsigned i = 0; i < count; ++i) {
        const lv_area_t area = areas[i];
        if(area.x1 < 0 || area.y1 < 0 || area.x2 >= WIDTH || area.y2 >= HEIGHT ||
           area.x1 > area.x2 || area.y1 > area.y2) return 0;
        const int32_t w = lv_area_get_width(&area);
        const int32_t h = lv_area_get_height(&area);
        const uint32_t stride = lv_draw_buf_width_to_stride(w, format);
        lv_draw_buf_t draw;
        if(lv_draw_buf_init(&draw, w, h, format, stride, scratch, stride * h) != LV_RESULT_OK) return 0;
        lv_draw_buf_clear(&draw, NULL);

        lv_layer_t layer;
        lv_layer_init(&layer);
        layer.draw_buf = &draw;
        layer.buf_area = layer._clip_area = layer.phy_clip_area = area;
        layer.color_format = format;
        display->layer_head = &layer;
        lv_refr_set_disp_refreshing(display);
        lv_obj_redraw(&layer, root);
        while(layer.draw_task_head) {
            lv_draw_dispatch_wait_for_request();
            lv_draw_dispatch();
        }
        display->layer_head = previous_layer;
        lv_refr_set_disp_refreshing(previous_display);

        const unsigned offset = (HEIGHT - 1 - area.y2) * STRIDE + (WIDTH - 1 - area.x2) * 4;
        lv_draw_sw_rotate(draw.data, destination + offset, w, h, stride, STRIDE,
                          LV_DISPLAY_ROTATION_180, format);
    }
    return 1;
}
