cd /home/z/kobra/scratch/perf/lvglbuild/artifacts/tuned/lvgl
for f in *.so; do echo "== $f"; for s in lv_draw_sw_rotate lv_display_flush_is_last lv_display_get_buf_active lv_tick_set_cb lv_tick_get_cb lv_image_cache_drop lv_canvas_init_layer clock_gettime; do nm -D --defined-only "$f" 2>/dev/null | grep -w -q "$s" && echo "has $s" || echo "MISSING $s"; done; done
cd /home/z/kobra/scratch/rk 2>/dev/null && ls
