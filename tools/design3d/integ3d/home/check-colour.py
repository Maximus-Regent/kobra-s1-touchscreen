"""Render and measure B-3 strand visibility with the shipped LVGL live path."""
import argparse
from functools import lru_cache
import json
import math
import os
from pathlib import Path
from statistics import fmean, median
import sys
import tempfile
from types import SimpleNamespace

from PIL import Image, ImageDraw, ImageFont


HOME = Path(__file__).resolve().parent
STACK = HOME.parents[2] / 'integ/stack/L8-pre-kms/app'
COLOURS = (('Empty', None), ('White', 'F2F2EE'), ('Black', '000000'), ('Red', 'E53935'),
           ('Blue', '0086D6'), ('Green', '2E7D32'), ('Orange', 'FF6A1A'))
CASES = tuple((frame, light) for frame in (0, 36) for light in ('light_on', 'light_off'))
THRESHOLDS = dict(delta_e00=15, mask_peak=200, width_px=2)


@lru_cache(maxsize=65536)
def lab(rgb):
    def linear(value):
        v = value / 255
        return v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4

    def f(value):
        return value ** (1 / 3) if value > 216 / 24389 else (24389 / 27 * value + 16) / 116

    r, g, b = map(linear, rgb)
    x = f((.4124564*r + .3575761*g + .1804375*b) / .95047)
    y = f(.2126729*r + .7151522*g + .0721750*b)
    z = f((.0193339*r + .1191920*g + .9503041*b) / 1.08883)
    return 116*y - 16, 500*(x - y), 200*(y - z)


def delta_e00(first, second):
    """CIEDE2000 with unit parametric factors, using Sharma, Wu and Dalal's notation."""
    l1, a1, b1 = first
    l2, a2, b2 = second
    c = (math.hypot(a1, b1) + math.hypot(a2, b2)) / 2
    g = .5 * (1 - math.sqrt(c**7 / (c**7 + 25**7)))
    a1, a2 = a1 * (1 + g), a2 * (1 + g)
    c1, c2 = math.hypot(a1, b1), math.hypot(a2, b2)
    h1 = math.degrees(math.atan2(b1, a1)) % 360 if c1 else 0
    h2 = math.degrees(math.atan2(b2, a2)) % 360 if c2 else 0
    product = c1 * c2
    dh = h2 - h1
    if not product:
        average_h, dh = h1 + h2, 0
    elif abs(dh) <= 180 + 1e-12:
        average_h = (h1 + h2) / 2
    else:
        dh -= math.copysign(360, dh)
        average_h = (h1 + h2 + (360 if h1 + h2 < 360 else -360)) / 2
    average_l, average_c = (l1 + l2) / 2, (c1 + c2) / 2

    def cos(angle):
        return math.cos(math.radians(angle))

    t = (1 - .17*cos(average_h - 30) + .24*cos(2*average_h)
         + .32*cos(3*average_h + 6) - .20*cos(4*average_h - 63))
    sl = 1 + .015 * (average_l - 50)**2 / math.sqrt(20 + (average_l - 50)**2)
    sc, sh = 1 + .045*average_c, 1 + .015*average_c*t
    theta = 30 * math.exp(-((average_h - 275) / 25)**2)
    rt = -2 * math.sqrt(average_c**7 / (average_c**7 + 25**7)) * math.sin(math.radians(2*theta))
    light, chroma = (l2 - l1) / sl, (c2 - c1) / sc
    hue = 2 * math.sqrt(product) * math.sin(math.radians(dh / 2)) / sh
    return math.sqrt(light**2 + chroma**2 + hue**2 + rt*chroma*hue)


def footprint(pack, layer, alpha=False):
    if layer is None:
        return {}
    from hero_tint import inflate

    x, y, width, height = (layer[key] for key in ('x', 'y', 'w', 'h'))
    pixels = inflate(pack / layer['file'], width * height * (4 if alpha else 1), layer['bytes'])
    return {(x + i % width, y + i // width): value
            for i, value in enumerate(pixels[3::4] if alpha else pixels) if value}


def strand_width(half_max):
    """Median shorter contiguous axis run through the half-maximum footprint."""
    def run(x, y, dx, dy):
        length = 1
        for direction in (-1, 1):
            a, b = x + dx*direction, y + dy*direction
            while (a, b) in half_max:
                length += 1
                a, b = a + dx*direction, b + dy*direction
        return length

    return median(min(run(x, y, 1, 0), run(x, y, 0, 1)) for x, y in half_max) if half_max else None


def difference(empty, loaded, core):
    if not core:
        return None, None
    values = sorted(delta_e00(lab(empty.getpixel(point)), lab(loaded.getpixel(point))) for point in core)
    rank = .1 * (len(values) - 1)
    lower, upper = math.floor(rank), math.ceil(rank)
    return fmean(values), values[lower] + (rank - lower) * (values[upper] - values[lower])


def draw_live(pack, out, manifest):
    sys.path.extend(('/home/z/design-host/pylv', str(STACK)))
    import lvgl as lv
    from hero3d import Hero3D

    os.environ['KOBRA_HERO_DIR'] = str(pack)
    os.environ['KOBRA_HERO_TINT_WORKER'] = '0'
    os.environ.pop('KOBRA_HERO_INTRO', None)
    lv.init()
    ffi, native = lv.ffi, lv._lvgl
    display = lv.display_create(800, 480)
    native.lv_display_set_color_format(display._pointer, lv.COLOR_FORMAT.XRGB8888.value)
    framebuffer = ffi.new('uint8_t[]', 800 * 480 * 4)
    display.set_buffers(framebuffer, None, 800 * 480 * 4, lv.DISPLAY_RENDER_MODE.FULL)

    @ffi.callback('void (*)(lv_display_t*, lv_area_t*, uint8_t*)')
    def flush(d, _area, _pixels):
        native.lv_display_flush_ready(d)

    def event(obj, handler, code):
        if '_callbacks' not in vars(obj):
            obj._callbacks = {}
        obj.add_event_cb(handler, code, None)

    display.set_flush_cb(flush)
    root, state = lv.obj(None), SimpleNamespace(light=True)
    root.remove_style_all()
    root.set_style_bg_color(lv.color_hex(0), 0)
    root.set_style_bg_opa(255, 0)
    lv.screen_load(root)
    width, height = manifest['width'], manifest['height']
    rect = (104, 52, 104 + width, 52 + height)
    with tempfile.TemporaryDirectory(dir=out) as cache:
        hero = Hero3D(pack, display, None, lambda: state.light, lambda: True, lambda: False,
                      cache_dir=cache, widget_event=event, delete_widgets=lambda obj: obj.delete())
        assert hero.attach_home(root) and hero.ok
        for frame, light in CASES:
            state.light = light == 'light_on'
            hero.position = frame
            for label, colour in COLOURS:
                hero.update(None if colour is None else int(colour, 16), allow_intro=False)
                assert hero.ok and hero.frame == frame and hero.variant == state.light and not hero.from_cache
                lv.refr_now(display)
                image = Image.frombytes('RGB', (800, 480), bytes(ffi.buffer(framebuffer)), 'raw', 'BGRX')
                yield (frame, light, label), image.crop(rect)


def sheet(images, crop=None, zoom=1):
    width, height = next(iter(images.values())).size
    if crop is not None:
        width, height = crop[2] - crop[0], crop[3] - crop[1]
    w, h, label_height, gap = width * zoom, height * zoom, 23, 4
    result = Image.new('RGB', (len(COLOURS) * (w+gap) - gap, label_height + len(CASES) * (h+label_height)),
                       (25, 28, 34))
    draw = ImageDraw.Draw(result)
    font = ImageFont.load_default(size=14)
    for column, (label, colour) in enumerate(COLOURS):
        draw.text((column * (w+gap) + 4, 3), label if colour is None else f'{label}  #{colour}',
                  font=font, fill=(235, 239, 242))
    for row, (frame, light) in enumerate(CASES):
        top = label_height + row * (h + label_height)
        draw.text((4, top + 3), f'f{frame:03d}  ·  Light {light.split("_")[1]}', font=font, fill=(235, 239, 242))
        for column, (label, _) in enumerate(COLOURS):
            image = images[frame, light, label]
            if crop is not None:
                image = image.crop(crop).resize((w, h), Image.Resampling.NEAREST)
            result.paste(image, (column * (w+gap), top + label_height))
    return result


def evaluate(pack, out):
    manifest = json.loads((pack / 'manifest.json').read_text())
    width, height = manifest['width'], manifest['height']
    frames = {row['index']: row for row in manifest['frames']}
    images = dict(draw_live(pack, out, manifest))
    rows, rects, patch_rects = [], [], []
    for frame, light in CASES:
        layers = frames[frame].get('filament', {}).get(light, {})
        mask_layer, patch_layer = layers.get('mask'), layers.get('patch')
        if mask_layer:
            rects.append(mask_layer)
        if patch_layer:
            patch_rects.append(patch_layer)
        mask, alpha = footprint(pack, mask_layer), footprint(pack, patch_layer, alpha=True)
        peak, alpha_peak = max(mask.values(), default=0), max(alpha.values(), default=0)
        black_alpha = {point: value for point, value in alpha.items() if mask.get(point, 0) <= 1}
        core = {point for point, value in mask.items() if value * 5 >= peak * 4}
        black_extra = {point for point, value in black_alpha.items() if value * 5 >= alpha_peak * 4}
        half_max = {point for point, value in mask.items() if value * 2 >= peak}
        black_half_max = half_max | {point for point, value in black_alpha.items() if value * 2 >= alpha_peak}
        fwhm, black_fwhm = strand_width(half_max), strand_width(black_half_max)
        empty = images[frame, light, 'Empty']
        for label, colour in COLOURS[1:]:
            is_black = label == 'Black'
            selected = core | black_extra if is_black else core
            mean, p10 = difference(empty, images[frame, light, label], selected)
            strand = black_fwhm if is_black else fwhm
            passes = dict(delta_e00_mean=mean is not None and mean >= THRESHOLDS['delta_e00'],
                          delta_e00_p10=p10 is not None and p10 >= THRESHOLDS['delta_e00'],
                          mask_peak=peak >= THRESHOLDS['mask_peak'],
                          width=strand is not None and strand >= THRESHOLDS['width_px'])
            rows.append(dict(frame=frame, light=light, colour=label, srgb=colour,
                             mean_delta_e00=round(mean, 4) if mean is not None else None,
                             p10_delta_e00=round(p10, 4) if p10 is not None else None,
                             core_pixels=len(selected), black_patch_pixels=len(black_extra) if is_black else 0,
                             strand_width_px=strand, mask_peak=peak, thresholds_met=passes))

    bounds = rects or patch_rects
    crop = ((max(0, min(r['x'] for r in bounds) - 6), max(0, min(r['y'] for r in bounds) - 6),
             min(width, max(r['x'] + r['w'] for r in bounds) + 6),
             min(height, max(r['y'] + r['h'] for r in bounds) + 6)) if bounds else (0, 0, width, height))
    summary = {name: sum(row['thresholds_met'][name] for row in rows) for name in rows[0]['thresholds_met']}
    result = dict(pack_id=manifest['pack_id'], render='shipped live LVGL in sRGB D65', crop_xyxy=crop,
                  crop_source='union of mask rectangles + 6 px' if rects else 'patch or frame fallback',
                  core=('Delta E00 uses mask pixels >= 80% of the mask peak. '
                        'Black also includes patch-alpha pixels >= 80% of the alpha peak where mask <= 1.'),
                  width=('FWHM uses mask pixels >= 50% of the mask peak. '
                         'Black also includes patch-alpha pixels >= 50% of the alpha peak where mask <= 1. '
                         'Width in panel pixels is the median of the shorter contiguous horizontal or vertical '
                         'run through each included pixel.'),
                  thresholds=THRESHOLDS, passed=all(count == len(rows) for count in summary.values()),
                  threshold_counts=summary, measurements=rows)
    (out / 'metrics.json').write_text(json.dumps(result, indent=2) + '\n')
    sheet(images).save(out / 'hero-1x.png')
    sheet(images, crop, zoom=3).save(out / 'strand-3x.png')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('pack_dir', type=Path)
    parser.add_argument('out_dir', type=Path)
    args = parser.parse_args()
    args.out_dir.mkdir(parents=True, exist_ok=True)
    result = evaluate(args.pack_dir.resolve(), args.out_dir.resolve())
    print(json.dumps(dict(pack_id=result['pack_id'], passed=result['passed'], cases=len(result['measurements']),
                          threshold_counts=result['threshold_counts'])))


if __name__ == '__main__':
    main()
