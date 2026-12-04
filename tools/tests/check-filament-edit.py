#!/usr/bin/env python3
"""Drive the Filament editor through LVGL against a delayed printer API fixture."""

import argparse
from itertools import combinations
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from PIL import Image

from screens import JOB, MMU, ROOT, Renderer, printer_state


# Rinkhals' get_material_temperature() table, excluding its 210 °C fallback.
# https://github.com/rinkhals-community/Rinkhals/blob/master/files/4-apps/home/rinkhals/apps/40-moonraker/mmu_ace.py
RINKHALS_MATERIAL_TEMPERATURES = {
    'PLA': 210, 'PETG': 240, 'ABS': 250, 'ASA': 250, 'TPU': 230, 'NYLON': 250, 'PC': 270, 'PP': 220,
}


class SlotInfoFixture:
    def __init__(self, renderer):
        self.app = renderer.app
        self.moon = self.app.moon
        self.trace = []
        self.handle = None

    def take_save(self, slot, rgb, material):
        kind, params, key, handle = self.moon._jobs.get_nowait()
        assert kind == 'slot_info' and key == ('slot_info', slot)
        assert (params['slot'], params['rgb'], params['material']) == (slot, rgb, material)
        assert self.handle is None and self.moon.command(key) is handle
        self.handle = key, handle, params
        self.trace.append({'call': kind, 'slot': slot, 'rgb': rgb, 'material': material})

    def finish(self, *, error=None):
        key, handle, params = self.handle
        slot, rgb, material = (params[field] for field in ('slot', 'rgb', 'material'))
        mmu = self.moon.state['mmu']
        state = {**mmu, 'gate_color': list(mmu['gate_color']), 'gate_material': list(mmu['gate_material'])}
        if not error:
            state['gate_color'][slot] = bytes(rgb).hex()
            state['gate_material'][slot] = material
            hub = self.moon.state['filament_hub']['filament_hubs']
            slots = {**hub['slots'], slot: {**hub['slots'][slot], 'color': rgb, 'type': material}}
            self.moon._publish_state({**self.moon.state, 'mmu': state,
                                      'filament_hub': {'filament_hubs': {**hub, 'slots': slots}}})
        self.trace.append({'readback': {'slot': slot, 'color': state['gate_color'][slot],
                                        'material': state['gate_material'][slot]}, 'error': error})
        handle.error = error
        if error:
            self.moon.notice = (error, True, 0, 'slot_info', None, 'Saving filament failed', key)
        self.moon._finish_command(key, handle, bool(error))
        self.handle = None
        self.app.request_update()


def run(renderer, fixture, saves):
    from filament_edit import GRADES
    from memory_budget import rss_kib

    missing_temperatures = set(GRADES).difference(RINKHALS_MATERIAL_TEMPERATURES)
    assert not missing_temperatures, f'Missing Rinkhals Load temperatures: {missing_temperatures}'
    assert GRADES == ('PLA', 'PETG', 'ABS', 'ASA', 'TPU', 'PC')
    app, lv = renderer.app, renderer.lv
    overlay_objects = lambda: lv.layer_top().get_child_count()

    def tap_label(value, root=None):
        x0, y0, x1, y1 = renderer.layout.rect(renderer.label(value, root))
        renderer.tap((x0 + x1) // 2, (y0 + y1) // 2)
        renderer.pump()

    def open_editor():
        tap_label('Edit')
        layers = [obj for obj, _, _ in renderer.layout.visible(app.overlay, (0, 0, 800, 480))
                  if hasattr(obj, '_preview_pixels')]
        assert len(layers) == 5
        for first, second in combinations(layers, 2):
            renderer.layout.allow_overlap(first, second, 'Spool preview art intentionally layers masks')

    def shot(name, *labels, overlay=False):
        renderer.shot(name, 'filament', labels=labels, overlay=overlay)
        assert not renderer.cases[name]['findings'], renderer.cases[name]['findings']

    hub = {'status': 'ready', 'dryer': 'stop', 'slots': {
        index: {'status': 'ready', 'rfid': 1, 'source': 2} for index in range(4)
    }}
    initial = printer_state(mmu={**MMU, 'gate': 0, 'filament': 'loaded', 'ttg_map': [1, 0, 2, 3]},
                            mmu_machine={'unit_0': {'vendor': 'Anycubic', 'dryer_status': 'stop'}},
                            filament_hub={'filament_hubs': hub})
    renderer.state(initial)
    app.nav('home')
    renderer.shot('hero-before', 'home')
    assert app.current.hero3d.color == 0xe53935
    app.nav('filament')
    shot('entry', 'Edit', 'Slot 1 · Red', 'Unload')
    clean_overlays = overlay_objects()

    renderer.state({**initial, 'mmu_machine': {
        'unit_0': {'vendor': 'Anycubic', 'dryer_status': 'drying', 'dryer_target_temp': 45}
    }})
    shot('disabled', 'Edit', 'Dryer on', 'Drying 45°')
    tap_label('Edit')
    assert overlay_objects() == clean_overlays and saves.call_count == 0
    renderer.state(initial)

    renderer.tap(596, 176)
    assert app.sel_slot == 1 and app.overlay is None
    for current in ('PETG HF', 'Anycubic PETG'):
        materials = list(initial['mmu']['gate_material'])
        materials[1] = current
        renderer.state({**initial, 'mmu': {**initial['mmu'], 'gate_material': materials}})
        open_editor()
        assert renderer.label('Edit slot 2', app.overlay)
        assert renderer.label(current, app.overlay)
        for grade in GRADES:
            assert renderer.label(grade, app.overlay)
        assert renderer.label('Choose a material to save.', app.overlay)
        renderer.tap(64, 125)
        tap_label('Save', app.overlay)
        assert saves.call_count == 0 and app.moon._jobs.empty()
        if current == 'PETG HF':
            shot('unsupported', 'Current', current, 'Choose a material to save.', 'Save', overlay=True)
        tap_label('PETG', app.overlay)
        save_button = renderer.label('Save', app.overlay).get_parent().get_parent()
        assert save_button.has_flag(lv.OBJ_FLAG.CLICKABLE)
        tap_label('Cancel', app.overlay)
        assert saves.call_count == 0 and overlay_objects() == clean_overlays
    renderer.state(initial)
    renderer.tap(596, 104)
    renderer.pump()

    before_rss = rss_kib()
    open_editor()
    open_rss = rss_kib()
    shot('default', 'Edit slot 1', '#E53935', 'PLA', 'Cancel', 'Save', overlay=True)
    tap_label('Save', app.overlay)
    overlay = app.overlay
    assert saves.call_count == 0

    def color_hex():
        return next(obj.get_text() for obj, _, _ in renderer.layout.visible(overlay, (0, 0, 800, 480))
                    if isinstance(obj, lv.label) and obj.get_text().startswith('#'))

    renderer.tap(64, 125)  # The black preset and its visible edge.
    assert color_hex() == '#191B1E'
    renderer.tap(150, 330)  # Near-zero saturation.
    renderer.tap(152, 394)
    dark = color_hex()
    assert 0 < max(bytes.fromhex(dark[1:])) < 16, dark
    shot('custom-dark', dark, overlay=True)
    renderer.tap(438, 394)
    light = color_hex()
    assert 239 < min(bytes.fromhex(light[1:])) < 255, light
    shot('custom-light', light, overlay=True)
    renderer.tap(64, 125)
    tap_label('Save', app.overlay)
    fixture.take_save(0, (25, 27, 30), 'PLA')
    waiting = 'Waiting for printer confirmation…\nACE status can take time to update.'
    assert renderer.label(waiting, overlay)
    renderer.tap(208, 196)  # Another swatch.
    renderer.tap(359, 394)  # Brightness.
    tap_label('PETG', app.overlay)
    tap_label('Saving…', app.overlay)
    tap_label('Cancel', app.overlay)
    renderer.tap(6, 200)  # The scrim also stays locked while waiting.
    shot('blocked-saving', 'Saving…', waiting, '#191B1E', overlay=True)
    assert app.overlay is overlay and saves.call_count == 1
    assert color_hex() == '#191B1E' and app.moon._jobs.empty()
    for label in ('Saving…', 'Cancel', 'PETG'):
        obj = renderer.label(label, overlay)
        while obj is not overlay and obj._pointer != overlay._pointer:
            assert not obj.has_flag(lv.OBJ_FLAG.CLICKABLE) or obj.get_parent()._pointer == overlay._pointer, label
            obj = obj.get_parent()
    assert tuple(bytes.fromhex(color_hex()[1:])) == fixture.handle[2]['rgb']
    assert app.gates()[0]['c'] == 0xe53935 and app.gates()[0]['mat'] == 'PLA'

    error = 'The ACE did not confirm the new colour and material'
    fixture.finish(error=error)
    shot('error', 'The ACE did not confirm the change.\nThe printer may still apply it shortly.',
         '#191B1E', 'Save', overlay=True)
    assert app.moon.notice is None and app.toast_obj is None
    assert saves.call_count == 1

    renderer.tap(208, 196)  # The green preset.
    assert color_hex() == '#3BA96B'
    renderer.tap(327, 266)  # Hue.
    renderer.tap(378, 330)  # Saturation.
    renderer.tap(359, 394)  # Brightness.
    renderer.pump()
    chosen = color_hex()
    assert chosen not in ('#191B1E', '#3BA96B')
    color = int(chosen[1:], 16)
    tap_label('PETG', app.overlay)
    shot('custom', chosen, 'PETG', 'Save', overlay=True)
    meta = {'tools': [{'t': 0, 'type': 'PETG', 'color': color}]}
    assert app.plan(JOB, meta)[0]['g'] == 2
    tap_label('Save', app.overlay)
    fixture.take_save(0, tuple(bytes.fromhex(chosen[1:])), 'PETG')
    shot('saving', 'Saving…', waiting, chosen, overlay=True)
    assert saves.call_count == 2
    fixture.finish()
    shot('after', 'Edit', 'PETG', 'Loaded')
    assert app.overlay is None and overlay_objects() == clean_overlays
    assert app.gates()[0]['c'] == color and app.gates()[0]['mat'] == 'PETG'
    assert app.plan(JOB, meta)[0]['g'] == 0
    app.nav('home')
    renderer.shot('hero-after', 'home')
    assert app.current.hero3d.color == color

    app.nav('filament')
    renderer.pump()
    widget_count = len(lv._objects)
    open_editor()
    assert renderer.label(chosen, app.overlay)
    renderer.tap(64, 125)
    tap_label('Cancel', app.overlay)
    assert app.overlay is None and overlay_objects() == clean_overlays
    assert len(lv._objects) == widget_count
    assert saves.call_count == 2 and app.gates()[0]['c'] == color
    print(f'Host RSS with warmed editor closed / open / closed (KiB): {before_rss} / {open_rss} / {rss_kib()}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--shots', type=Path)
    args = parser.parse_args()
    with TemporaryDirectory(prefix='kobra-filament-edit-') as directory:
        work = Path(directory)
        shots = args.shots or work / 'shots'
        shots.mkdir(parents=True, exist_ok=True)
        renderer = Renderer(shots)
        renderer.install(ROOT, work)
        fixture = SlotInfoFixture(renderer)
        try:
            with patch.object(fixture.moon, 'set_slot_info', wraps=fixture.moon.set_slot_info) as saves:
                run(renderer, fixture, saves)
        finally:
            for path in work.glob('app.log*'):
                log = path.read_text()
                assert 'Traceback (most recent call last)' not in log, log
        print(json.dumps(fixture.trace, indent=2))
        assert not renderer.network_attempts
        if args.shots:
            for name in ('entry', 'disabled', 'unsupported', 'default', 'custom', 'custom-dark', 'custom-light',
                         'saving', 'blocked-saving', 'error', 'after', 'hero-before', 'hero-after'):
                with Image.open(shots / f'{name}.png') as image:
                    image.resize((3200, 1920), Image.Resampling.NEAREST).save(shots / f'{name}-4x.png')
    print('PASS filament editor: material temperatures, unknown materials, cancel, blocking, pending, '
          'failed and confirmed readback')


if __name__ == '__main__':
    main()
