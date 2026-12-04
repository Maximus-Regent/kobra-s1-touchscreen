#!/usr/bin/env python3
"""Drive the Filament editor through LVGL against a delayed printer API fixture."""

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image

from screens import JOB, MMU, ROOT, Renderer, printer_state


class SlotInfoFixture:
    def __init__(self, renderer):
        self.app = renderer.app
        self.moon = self.app.moon
        self.Command = renderer.moon.Command
        self.trace = []
        self.handle = None
        self.blocked = {}
        self.moon.slot_info_editable = self.editable
        self.moon.set_slot_info = self.queue

    def editable(self, slot):
        reason = self.blocked.get(slot, '')
        return not reason, reason

    def queue(self, slot, rgb, material):
        assert self.handle is None and self.editable(slot)[0]
        self.trace.append({'call': 'set_slot_info', 'slot': slot, 'rgb': rgb, 'material': material})
        self.handle = self.Command(0, (slot, rgb, material))
        return self.handle

    def finish(self, *, error=None):
        slot, rgb, material = self.handle.value
        mmu = self.moon.state['mmu']
        state = {**mmu, 'gate_color': list(mmu['gate_color']), 'gate_material': list(mmu['gate_material'])}
        if not error:
            state['gate_color'][slot] = bytes(rgb).hex()
            state['gate_material'][slot] = material
            self.moon._publish_state({**self.moon.state, 'mmu': state})
        self.trace.append({'readback': {'slot': slot, 'color': state['gate_color'][slot],
                                        'material': state['gate_material'][slot]}, 'error': error})
        self.handle.error = error
        self.handle.failed = bool(error)
        self.handle.finished = True
        if error:
            self.moon.notice = (error, True, 0, 'slot_info', None, 'Saving filament failed', ('slot_info', slot))
        self.handle = None
        self.app.request_update()


def run(renderer, fixture):
    from memory_budget import rss_kib

    app, lv = renderer.app, renderer.lv
    overlay_objects = lambda: lv.layer_top().get_child_count()

    def tap_label(value, root=None):
        x0, y0, x1, y1 = renderer.layout.rect(renderer.label(value, root))
        renderer.tap((x0 + x1) // 2, (y0 + y1) // 2)
        renderer.pump()

    def shot(name, *labels, overlay=False):
        renderer.shot(name, 'filament', labels=labels, overlay=overlay)
        assert not renderer.cases[name]['findings'], renderer.cases[name]['findings']

    initial = printer_state(mmu={**MMU, 'gate': 0, 'filament': 'loaded', 'ttg_map': [1, 0, 2, 3]})
    renderer.state(initial)
    app.nav('home')
    renderer.shot('hero-before', 'home')
    assert app.current.hero3d.color == 0xe53935
    app.nav('filament')
    shot('entry', 'Edit', 'Slot 1 · Red', 'Unload')
    clean_overlays = overlay_objects()

    fixture.blocked[0] = 'Stop the dryer before editing filament'
    renderer.state({**initial, 'mmu_machine': {'unit_0': {'dryer_status': 'drying', 'dryer_target_temp': 45}}})
    shot('disabled', 'Edit', 'Dryer on', 'Drying 45°')
    tap_label('Edit')
    assert overlay_objects() == clean_overlays and not fixture.trace
    del fixture.blocked[0]
    renderer.state(initial)

    renderer.tap(596, 176)
    assert app.sel_slot == 1 and app.overlay is None
    tap_label('Edit')
    assert renderer.label('Edit slot 2', app.overlay)
    for page in (2, 3, 4):
        renderer.tap(716, 332)
        shot(f'materials-{page}', f'{page} / 4', overlay=True)
    tap_label('Cancel', app.overlay)
    assert not fixture.trace and overlay_objects() == clean_overlays
    renderer.tap(596, 104)
    renderer.pump()

    before_rss = rss_kib()
    tap_label('Edit')
    open_rss = rss_kib()
    shot('default', 'Edit slot 1', '#E53935', 'PLA', 'Cancel', 'Save', overlay=True)
    tap_label('Save', app.overlay)
    assert not fixture.trace
    renderer.tap(208, 196)  # The green preset.
    assert renderer.label('#3BA96B', app.overlay)
    renderer.tap(327, 266)  # Hue.
    renderer.tap(378, 330)  # Saturation.
    renderer.tap(359, 394)  # Brightness.
    renderer.pump()
    assert not fixture.trace
    overlay = app.overlay
    hex_label = next(obj for obj, _, _ in renderer.layout.visible(overlay, (0, 0, 800, 480))
                     if isinstance(obj, lv.label) and obj.get_text().startswith('#'))
    chosen = hex_label.get_text()
    assert chosen not in ('#E53935', '#3BA96B')
    color = int(chosen[1:], 16)
    renderer.tap(716, 332)  # Material page forward.
    assert renderer.label('2 / 4', app.overlay)
    renderer.tap(505, 332)  # Back to PETG.
    tap_label('PETG', app.overlay)
    shot('custom', chosen, 'PETG', 'Save', overlay=True)
    meta = {'tools': [{'t': 0, 'type': 'PETG', 'color': color}]}
    assert app.plan(JOB, meta)[0]['g'] == 2

    tap_label('Save', app.overlay)
    shot('saving', 'Saving…', 'Waiting for printer confirmation…', overlay=True)
    tap_label('Saving…', app.overlay)
    tap_label('Cancel', app.overlay)
    renderer.tap(6, 200)  # The scrim also stays locked while waiting.
    assert app.overlay is overlay and len(fixture.trace) == 1
    assert app.gates()[0]['c'] == 0xe53935 and app.gates()[0]['mat'] == 'PLA'
    expected = {'call': 'set_slot_info', 'slot': 0, 'rgb': tuple(bytes.fromhex(chosen[1:])), 'material': 'PETG'}
    assert fixture.trace[0] == expected

    error = 'The printer did not confirm the filament change.'
    fixture.finish(error=error)
    shot('error', 'The printer did not confirm', chosen, 'Save', overlay=True)
    assert app.moon.notice is None and app.toast_obj is None
    tap_label('Save', app.overlay)
    assert fixture.trace[2] == expected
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
    tap_label('Edit')
    assert renderer.label(chosen, app.overlay)
    renderer.tap(64, 125)
    tap_label('Cancel', app.overlay)
    assert app.overlay is None and overlay_objects() == clean_overlays
    assert len(lv._objects) == widget_count
    assert len(fixture.trace) == 4 and app.gates()[0]['c'] == color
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
            run(renderer, fixture)
        finally:
            for path in work.glob('app.log*'):
                log = path.read_text()
                assert 'Traceback (most recent call last)' not in log, log
        print(json.dumps(fixture.trace, indent=2))
        assert not renderer.network_attempts
        if args.shots:
            for name in ('entry', 'disabled', 'default', 'custom', 'saving', 'error', 'after'):
                with Image.open(shots / f'{name}.png') as image:
                    image.resize((3200, 1920), Image.Resampling.NEAREST).save(shots / f'{name}-4x.png')
    print('PASS filament editor: cancel, blocking, pending, failed and confirmed readback')


if __name__ == '__main__':
    main()
