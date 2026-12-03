"""Render and check the live printer display through the host LVGL app."""
import argparse
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import os
from statistics import median
from struct import pack as pack_fields
import sys
import time
from types import SimpleNamespace
from unittest.mock import patch
import zlib

from PIL import Image, ImageChops, ImageDraw, ImageFont


HOME = Path(__file__).resolve().parent
TRACK = HOME.parents[1]
DESIGN = TRACK.parent / 'design'
POSES = (0, 12, 66)
LIGHTS = ('light_on', 'light_off')
ACCENT = 0x0086D6
HEAT = 0xFF9038
PROGRESS_LABELS = {'printing_accent': 'Printing 42% · blue', 'printing': 'Printing 42% · silver',
                   'heating': 'Heating 210° / 240° · 88%', 'heating_partial': 'Heating 150° / 210° · 71%',
                   'paused': 'Paused'}
R42_MASK_ARCHIVE = '91cc95bab54a469f6f587f99259577d6db7b83882e75e84ec006fd1df8a26bad'
R42_UNCHANGED_SAMPLES = {
    'ready': 'd0889b87a52c7e5c477de868a803455a8bc4745b364038b29c24287dda91add0',
    'printing': '4f7b014c20216bb8b039ef7586720ebbf21673a7a376868b1638e247acba303f',
    'paused': 'f721037abef3f882e241fe487bf50829e28d343df201850f33bf3cbf2eaf23e2',
    'error': '5f35fc71b7c64985c1de81a0fe1879aa4bef0cbab3ce2ebfd4966121a75e98f8',
    'heating': '1b7a9da5a982d7dde9fd70c142ff981c5dc6296fcc9770495401b7aaf5c87bc8',
    'offline': '4c7426046c263a64bffd81e21a43444021948036c9a135e769a386a3d88f7b2b',
}


class FakeMoon:
    def __init__(self):
        self.state = dict(online=True, webhooks={'state': 'ready'}, print_stats={'state': 'standby'},
                          mmu={'num_gates': 4, 'gate_status': [1, 1, 1, 0], 'gate': 0, 'filament': 'Loaded',
                               'gate_color': ['F2F2EE', '9EA6B4', '212721', '0086D6'],
                               'gate_material': ['PETG', 'PLA', 'PLA', 'PLA']},
                          extruder={'temperature': 23}, heater_bed={'temperature': 22})
        self.light = True
        self.files, self.history = [], []
        self.files_ver = self.meta_ver = 0
        self.net, self.busy = {}, {}
        self.notice = self.offline_since = None

    def meta(self, _path):
        return None


def host_app(pack, out, library):
    ref = HOME / 'checks/reference'
    appdir = out / 'app'
    appdir.mkdir(exist_ok=True)
    for name, path in (('assets', DESIGN / 'app/assets'), ('fonts', DESIGN / 'assets/src-fonts')):
        if not (appdir / name).is_dir():
            (appdir / name).symlink_to(path, target_is_directory=True)
    os.environ.update(KOBRA_HERO_DIR=str(pack), KOBRA_HERO_DISPLAY_LIB=str(library), KOBRA_HERO_TINT_WORKER='0',
                      KOBRA_CACHE=str(out / 'cache'), KOBRA_MOONRAKER='http://127.0.0.1:1')
    os.environ.pop('KOBRA_HERO_INTRO', None)
    os.environ.pop('KOBRA_CAPTURE_DIR', None)
    sys.path.append(str(TRACK / 'proto'))
    sys.argv = ['sim.py', '/dev/null', str(out), str(ref)]
    sys.modules['moon'] = SimpleNamespace(Moon=FakeMoon, parse_hex=lambda rgb: int(rgb.lstrip('#')[:6], 16))
    scope = {}
    sim = DESIGN / 'host/sim.py'
    exec(compile(sim.read_text().split('\napp = M.App()\n', 1)[0], str(sim), 'exec'), scope)
    main, lv = scope['M'], scope['lv']
    main.HERE = str(appdir)
    base_topbar = main.App.topbar

    def topbar(app, x0, title=None, *args, **kwargs):
        if title == 'Kobra S1':
            kwargs['status'] = None
        return base_topbar(app, x0, title, *args, **kwargs)

    main.App.topbar = topbar
    from logging import handlers

    log_handler = handlers.RotatingFileHandler
    with patch.object(handlers, 'RotatingFileHandler',
                      lambda _, *args, **kw: log_handler(out / 'host.log', *args, **kw)):
        app = main.App()

    def framebuffer():
        lv.refr_now(app.disp)
        return Image.frombytes('RGB', (800, 480), bytes(scope['ffi'].buffer(scope['FB'])), 'raw', 'BGRX')

    return main, lv, app, framebuffer


def status_samples(select):
    ready = dict(online=True, webhooks={'state': 'ready'})
    return {
        'ready': select(ready),
        'printing': select(dict(ready, print_stats={'state': 'printing'}, virtual_sdcard={'progress': .42})),
        'paused': select(dict(ready, print_stats={'state': 'paused'})),
        'heating': select(dict(ready, extruder={'temperature': 210, 'target': 240})),
        'error': select(dict(ready, print_stats={'state': 'error'})),
        'runout': select(dict(ready, print_stats={'state': 'paused'}), runout=True),
        'offline': select(dict(ready, online=False)),
    }


def rss_kib():
    return next(int(line.split()[1]) for line in Path('/proc/self/smaps_rollup').read_text().splitlines()
                if line.startswith('Rss:'))


def sweep(hero, app, lv, check_visibility=False):
    visible = 0
    for frame, light in product(range(hero.assets.count), (False, True)):
        hero.position, app.moon.light = frame, light
        assert hero._present()
        if check_visibility:
            assert hero.shows_display_status == bool(hero.assets.display_layers[frame][light])
            visible += hero.shows_display_status
        lv.refr_now(app.disp)
    hero.position, app.moon.light = 0, True
    assert hero._present()
    lv.refr_now(app.disp)
    return visible


def reference_tile(texture, gain, uv, count):
    rgb = bytearray()
    for i in range(count):
        x, u = divmod(uv[2*i] * 199, 255)
        y, v = divmod(uv[2*i + 1] * 119, 255)
        for c in (2, 1, 0):
            value = 0
            for dx, dy in product((0, 1), repeat=2):
                weight = (u if dx else 255-u) * (v if dy else 255-v)
                if weight:
                    value += weight * texture[3 * ((y + dy) * 200 + x + dx) + c]
            rgb.append((gain[i] * ((value + 32512) // 65025) + 127) // 255)
    return rgb


def face_pixel(face, x, y):
    start = (y * 200 + x) * 3
    return int.from_bytes(face.texture[start:start + 3], 'little')


def check_faces(face, states, select):
    for label, status in states.items():
        face.prepare(status)
        rendered = Image.frombytes('RGB', (200, 120), bytes(face.texture), 'raw', 'BGR')
        with Image.open(HOME / 'status_faces' / f'{label}.png') as expected:
            assert not ImageChops.difference(rendered, expected).getbbox(), label

    assets = HOME / 'status_faces'
    assert sha256((assets / 'faces.bin').read_bytes()).hexdigest() == R42_MASK_ARCHIVE
    for label, expected in R42_UNCHANGED_SAMPLES.items():
        assert sha256((assets / f'{label}.png').read_bytes()).hexdigest() == expected, label

    assert face.tokens['runout'] == face.tokens['paused'] == 'WARN'
    face.prepare(states['runout'])
    assert face_pixel(face, 48, 18) == face_pixel(face, 5, 117) == face.colors['WARN']

    track = face.colors['S']
    assert face.track_colour == track == 0x1C1F24
    heating = select({'online': True, 'extruder': {'temperature': 210, 'target': 240}}, accent=ACCENT)
    printing = select({'online': True, 'print_stats': {'state': 'printing', 'progress': .42}}, accent=ACCENT)
    assert heating == states['heating'] == ('heating', 210, 88, None)
    assert printing == ('printing', 42, 42, ACCENT)
    for status, colour in ((heating, HEAT), (printing, ACCENT), (states['printing'], face.colors['SILVER'])):
        face.prepare(status)
        assert face_pixel(face, 48, 18) == face_pixel(face, 5, 117) == colour
        assert face_pixel(face, 194, 117) == track
    face.prepare(select({'online': True, 'print_stats': {'state': 'printing', 'progress': 0}}))
    assert face_pixel(face, 48, 18) == face_pixel(face, 5, 117) == track

    for target in (0, None):
        snapshot = {'online': True, 'extruder': {'temperature': 150, 'target': target}}
        assert select(snapshot, accent=ACCENT) == states['ready']
        snapshot['print_stats'] = {'state': 'printing', 'progress': .42}
        assert select(snapshot, accent=ACCENT) == printing

    return printing


def check_partial_heating(face, select):
    snapshot = {'online': True, 'extruder': {'temperature': 150, 'target': 210}}
    status = select(snapshot, accent=ACCENT)
    assert status == ('heating', 150, round(100 * 150 / 210), None) == ('heating', 150, 71, None)
    with patch.object(face, '_mask', wraps=face._mask) as load:
        face.prepare(status)
    assert [call.args[0] for call in load.call_args_list] == ['arc/71', 'temp/150']

    assert face_pixel(face, 48, 18) == HEAT
    assert face_pixel(face, 19, 38) == face.track_colour  # About 300° clockwise from the top.
    assert face_pixel(face, 137, 117) == HEAT and face_pixel(face, 146, 117) == face.track_colour
    assert (face_pixel(face, 141, 117) >> 16) > (HEAT >> 16) // 2 > (face_pixel(face, 142, 117) >> 16)
    return status


def fallback_widgets(main, app, face, status, x, y, font='caption'):
    from hero_display import display_status_text

    tone = face.colors[face.tokens[status[0]]] if status[3] is None else status[3]
    dot = main.box(app.scr, x, 28 if font == 'caption' else y + 6, 8, 8, bg=tone, r=main.CIRCLE)
    label = main.text(app.scr, display_status_text(status, compact=font == 'caption'), x + 16, y, font, main.TX)
    return label, dot


def collect_frames(main, hero, app, framebuffer, states):
    x0, y0 = 104, 52
    crops, fallback = {}, {}
    count = 0
    for frame, light in product(POSES, LIGHTS):
        hero.set_display_status(None)
        app.moon.light = light == 'light_on'
        hero.position = frame
        assert hero._present()
        base = framebuffer()
        layer = hero.assets.display_layers[frame][hero.variant]
        if layer:
            (x, y, w, h), files = layer
            layers = [zlib.decompress(Path(path).read_bytes()) for path, _, _ in files]
            tile_rect = x0 + x, y0 + y, x0 + x + w, y0 + y + h
            cx, cy = tile_rect[0] + w // 2, tile_rect[1] + h // 2
        else:
            cx, cy = x0 + 164, y0 + 43  # f036 shows the back of the screen.
        for label, status in states.items():
            hero.set_display_status(status)
            current = framebuffer()
            expected = base.copy()
            assert hero.shows_display_status == bool(layer)
            if layer:
                face, gain, uv, tile = hero._display_buffers
                assert gain.data[:w * h] == layers[0] and uv.data[:w * h * 2] == layers[1]
                reference = reference_tile(face.texture, *layers, w * h)
                native = Image.frombytes('RGB', (w, h), bytes(tile.data[:w * h * 4]), 'raw', 'BGRX')
                assert native.tobytes() == reference, (frame, light, label, 'native gain and UV')
                expected.paste(ImageChops.add(base.crop(tile_rect), native), tile_rect)
            assert not ImageChops.difference(current, expected).getbbox(), (frame, light, label, 'LVGL ADDITIVE')
            crops[frame, light, label] = current.crop((cx - 56, cy - 34, cx + 56, cy + 34))
            if layer is None:
                widgets = fallback_widgets(main, app, hero._display_buffers[0], status, 250,
                                           main.baseline(40, 'caption'))
                shot = framebuffer()
                fallback[frame, light, label] = shot.crop((244, 17, 356, 45))
                assert ImageChops.difference(shot, current).getbbox()[2] <= 336
                for widget in widgets:
                    widget.delete()
            count += 1
    return crops, fallback, count


def proof_sheet(crops, fallback, labels, scale=1):
    font = ImageFont.truetype(str(DESIGN / 'assets/src-fonts/Inter-SemiBold.ttf'), 12)
    label_width = 176
    col_width, row_height = 112 * scale + 4, 68 * scale + 4 + (28 if fallback else 0)
    sheet = Image.new('RGB', (label_width + col_width * len(POSES) * len(LIGHTS), 28 + row_height * len(labels)),
                      '#111316')
    draw = ImageDraw.Draw(sheet)
    for column, (frame, light) in enumerate(product(POSES, LIGHTS)):
        x = label_width + column * col_width
        draw.text((x + 4, 6), f'f{frame:03} {light[6:]}', font=font, fill='white')
        for row, (label, title) in enumerate(labels.items()):
            y = 28 + row * row_height
            key = frame, light, label
            if key in fallback:
                sheet.paste(fallback[key], (x, y))
            crop = crops[key]
            sheet.paste(crop.resize((crop.width * scale, crop.height * scale), Image.Resampling.NEAREST),
                        (x, y + (28 if fallback else 0)))
            if not column:
                draw.text((8, y + 20), title, font=font, fill='white')
    return sheet


def fallback_proof(main, lv, app, hero, framebuffer, out, status, runout):
    app.moon.light = True
    hero.set_display_status(status)
    hero.position = 36
    assert hero._present() and not hero.shows_display_status
    for hidden in (False, True):
        if hidden:
            hero.image.add_flag(lv.OBJ_FLAG.HIDDEN)
        pose = 'hidden' if hidden else 'rear'
        for option, (x, y, font) in {'topbar': (250, main.baseline(40, 'caption'), 'caption'),
                                     'caption': (224, 445, 'label')}.items():
            label, dot = fallback_widgets(main, app, hero._display_buffers[0], status, x, y, font)
            framebuffer().save(out / f'fallback-{option}-{pose}.png')
            label.delete()
            dot.delete()
        if hidden:
            hero.image.remove_flag(lv.OBJ_FLAG.HIDDEN)
    warn = hero._display_buffers[0].colors['WARN']
    label, dot = fallback_widgets(main, app, hero._display_buffers[0], runout, 250, main.baseline(40, 'caption'))
    shot = framebuffer()
    assert shot.getpixel((254, 32)) == tuple(warn.to_bytes(3, 'big'))
    label.delete()
    dot.delete()


def shared_uv_proof(hero, app, read_into):
    layers = hero.assets.display_layers[12]
    uv_file = layers[0][1][1][0]
    assert uv_file == layers[1][1][1][0]
    hero._display_payloads.clear()
    hero._display_payload_bytes = 0
    hero._display_layer_key = hero._display_key = None
    hero.position = 12
    for variant in (False, True):
        app.moon.light = variant
        assert hero._present(force=True)
    reads = [call.args[0] for call in read_into.call_args_list]
    assert reads.count(uv_file) == 1
    return reads.count(uv_file)


def write_benchmark(hero, out, status):
    face = hero._display_buffers[0]
    face.prepare(status)
    tiles = [(index, variant, *layer) for index, row in enumerate(hero.assets.display_layers)
             for variant, layer in enumerate(row) if layer]
    with (out / 'bench-display-input.bin').open('wb') as output:
        output.write(pack_fields('<I', len(tiles)))
        output.write(face.texture)
        for index, variant, (_, _, width, height), files in tiles:
            gain, uv = [Path(path).read_bytes() for path, _, _ in files]
            output.write(pack_fields('<5I', index, variant, width * height, len(gain), len(uv)))
            output.write(gain)
            output.write(uv)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('pack', type=Path)
    parser.add_argument('out', type=Path)
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    main_ui, lv, app, framebuffer = host_app(args.pack.resolve(), out, HOME / 'checks/display/libhero_display.so')
    hero = app.hero3d
    assert hero.ok and hero.image is not None and hero.frame == 0 and hero._display_buffers is None
    sweep(hero, app, lv)
    before = rss_kib()
    from hero_display import printer_face_status
    import hero3d

    states = status_samples(printer_face_status)
    assert all(state[0] == label for label, state in states.items())
    assert states['printing'][1] == 42 and states['heating'][1:3] == (210, 88)
    start = time.perf_counter_ns()
    hero.set_display_status(states['ready'])
    first_tile_ms = (time.perf_counter_ns() - start) / 1e6
    assert hero.shows_display_status
    visible = sweep(hero, app, lv, check_visibility=True)
    after = rss_kib()
    payload_bytes = hero._display_payload_bytes
    frame, position, bank = hero.frame, hero.position, hero.bank
    lean = hero.can_animate
    hero.can_animate = lambda: False
    hero.suspend()
    samples = []
    with patch.object(hero3d, '_read_into', wraps=hero3d._read_into) as reads:
        for i in range(40):
            status = printer_face_status({'online': True, 'print_stats': {'state': 'printing', 'progress': i / 100}})
            start = time.perf_counter_ns()
            assert hero.set_display_status(status)
            samples.append((time.perf_counter_ns() - start) / 1e6)
        snapshots = []
        for percent in (41, 42):
            snapshot = {'online': True, 'print_stats': {'state': 'printing', 'progress': percent / 100}}
            assert hero.set_display_status(printer_face_status(snapshot))
            snapshots.append(framebuffer())
        assert not reads.called and hero.motion is None and (hero.frame, hero.position, hero.bank) == (frame, position, bank)
    x, y, w, h = hero.assets.display_layers[frame][hero.variant][0]
    x, y = x + 104, y + 52
    changed = ImageChops.difference(*snapshots).getbbox()
    assert changed and x <= changed[0] < changed[2] <= x + w and y <= changed[1] < changed[3] <= y + h
    lean_proof = Image.new('RGB', (2 * (w + 12) + 4, h + 30), '#111316')
    lean_draw = ImageDraw.Draw(lean_proof)
    for i, snapshot in enumerate(snapshots):
        left = i * (w + 16)
        lean_draw.text((left + 5, 3), f'f{frame:03} · {41 + i}%', fill='white')
        lean_proof.paste(snapshot.crop((x - 6, y - 6, x + w + 6, y + h + 6)), (left, 18))
    lean_proof.save(out / 'lean-print-41-to-42-1x.png')
    hero.can_animate = lean
    face = hero._display_buffers[0]
    printing_accent = check_faces(face, states, printer_face_status)
    heating_partial = check_partial_heating(face, printer_face_status)
    visibility = []
    hero.on_display_visibility = visibility.append
    cases = {**states, 'heating_partial': heating_partial, 'printing_accent': printing_accent}
    crops, fallback, pairs = collect_frames(main_ui, hero, app, framebuffer, cases)
    scene_count = len(POSES) * len(LIGHTS)
    assert pairs == (len(states) + 2) * scene_count
    labels = {key: PROGRESS_LABELS.get(key, key.title()) for key in cases}
    proof_sheet(crops, fallback, labels).save(out / 'display-crops-1x.png')
    for scale in (1, 3):
        proof_sheet(crops, fallback, PROGRESS_LABELS, scale).save(out / f'progress-crops-{scale}x.png')
    fallback_proof(main_ui, lv, app, hero, framebuffer, out, states['ready'], states['runout'])
    assert set(visibility) == {True, False}

    hero.set_display_status(states['ready'])
    with patch.object(hero3d, '_read_into', wraps=hero3d._read_into) as reads:
        uv_reads = shared_uv_proof(hero, app, reads)
    updates = []
    for i in range(60):
        hero.frame = 0 if i % 2 else 12
        start = time.perf_counter_ns()
        hero._present_display()
        updates.append((time.perf_counter_ns() - start) / 1e6)
    write_benchmark(hero, out, states['printing'])
    report = dict(lvgl_exact_cases=pairs, original_status_exact_cases=len(states) * scene_count,
                  partial_heating_exact_cases=scene_count, blue_accent_exact_cases=scene_count,
                  partial_heating_percent=heating_partial[2], face_texture_checks=len(states),
                  r42_mask_archive_byte_identical=True, r42_samples_byte_identical=list(R42_UNCHANGED_SAMPLES),
                  runout_face_and_fallback_token='WARN', display_variants=visible,
                  shared_uv_file_reads_for_both_lamps=uv_reads, frozen_frame=frame, frozen_changed_box=changed,
                  rss_before_kib=before, rss_after_kib=after,
                  rss_delta_kib=after - before, display_payload_bytes=payload_bytes,
                  first_status_ms=round(first_tile_ms, 4),
                  frozen_change_ms_median=round(median(samples), 4),
                  displayed_tile_ms_median=round(median(updates), 4),
                  displayed_tile_ms_p95=round(sorted(updates)[56], 4))
    archive = hero._display_buffers[0].archive
    main_ui.delete_widgets(hero.image)
    assert archive.closed and hero.image is None and hero.on_display_visibility is None
    (out / 'host-display.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
