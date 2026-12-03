"""Compare stock and display-sized cached thumbnail pixels on the locked panel."""
import json
import os
from pathlib import Path
import sys

from bench_memory import require_headroom
from panel_bench import require_panel_lock
from thumb_cache import ThumbnailCache


def run():
    require_panel_lock()
    require_headroom(extra_kib=6 * 1024)
    sys.path.insert(0, '/useremain/rinkhals/.current/opt/rinkhals/ui')
    os.chdir('/tmp/pipeline')
    import lvgl as lv

    lv.init()
    display = lv.linux_fbdev_create()
    lv.linux_fbdev_set_file(display, '/dev/fb0')
    display.set_rotation(lv.DISPLAY_ROTATION._180)
    cache = ThumbnailCache(lv)
    source = '/useremain/tmp/pipeline/turntable/light_off/f000.png'
    src_stat = Path(source).stat()

    def draw(width, height, cached, align=(70, 60)):
        screen = lv.obj(None)
        screen.remove_style_all()
        screen.set_style_bg_opa(255, 0)
        screen.set_style_bg_color(lv.color_hex(0x353a42), 0)
        holder = lv.obj(screen)
        holder.remove_style_all()
        holder.set_size(width, height)
        holder.set_pos(*align)
        holder.set_style_bg_opa(255, 0)
        holder.set_style_bg_color(lv.color_hex(0x121418), 0)
        holder.set_style_radius(14, 0)
        holder.set_style_clip_corner(True, 0)
        factor = min(width / 304, height / 404, 2.0)
        scale = int(factor * 256) if abs(factor - 1) > .02 else 256
        image = lv.image(holder)
        if cached:
            assert cache.apply(image, source, src_stat, width, height, scale)
        else:
            image.set_src(source)
            image.set_scale(scale)
        image.center()
        old = lv.screen_active()
        lv.screen_load(screen)
        if old:
            old.delete()
        lv.refr_now(display)
        with open('/dev/fb0', 'rb', buffering=0) as panel:
            framebuffer = panel.read(800 * 480 * 4)
        x1 = (800 - align[0] - width) * 4
        x2 = x1 + width * 4
        return b''.join(framebuffer[row * 3200 + x1:row * 3200 + x2]
                        for row in range(480 - align[1] - height, 480 - align[1]))

    for dimensions in ((440, 178), (194, 66), (193, 67), (304, 404)):
        require_headroom(extra_kib=4 * 1024)
        expected, cached = (draw(*dimensions, enabled) for enabled in (False, True))
        changed = total = largest = 0
        for channel in range(3):
            for a, b in zip(expected[channel::4], cached[channel::4]):
                delta = abs(a - b)
                changed += delta != 0
                total += delta
                largest = max(largest, delta)
        count = dimensions[0] * dimensions[1] * 3
        print(json.dumps({'size': dimensions, 'channels': count, 'channels_changed': changed,
                          'mean_difference': round(total / count, 3),
                          'max_difference': largest, 'live_pins': len(cache.live)}), flush=True)


if __name__ == '__main__':
    run()
