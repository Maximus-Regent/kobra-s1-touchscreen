"""Run the real LVGL compositor against v1 and the PNG masters on the host."""
import importlib.util
from functools import lru_cache
import json
import logging.handlers
from pathlib import Path
import random
from shutil import copytree
from statistics import median, quantiles
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns

import lvgl as lv
import numpy as np

import ace_widget
from ace_widget import AceWidget, C, ffi
from unittest import TestCase
from unittest.mock import patch

with patch.object(logging.handlers, 'RotatingFileHandler', return_value=logging.StreamHandler()):
    from main import widget_event, delete_widgets


def stats(times):
    return {'n': len(times), 'median_ms': median(times), 'p95_ms': quantiles(times, n=20)[18]}


def load_previous(path):
    spec = importlib.util.spec_from_file_location('ace_v1', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.AceWidget


def check(pack, master, preview, v1):
    sys.path.insert(0, str(preview))
    import ace_preview

    dark_lift = hasattr(ace_widget, '_spool_tint')
    load_reference = lru_cache(maxsize=32)(ace_preview.load)

    def reference_layer(*args):
        data = load_reference(*args)
        # Only the full RGB base is mutated by compose().
        return data.copy() if args[2] == 'RGB' else data

    manifest = json.loads((master / 'manifest.json').read_text())
    lv.init()
    display = lv.display_create(800, 480)
    framebuffer = ffi.new('uint8_t[]', 800 * 480 * 4)
    display.set_color_format(lv.COLOR_FORMAT.XRGB8888)
    display.set_buffers(framebuffer, None, len(framebuffer), lv.DISPLAY_RENDER_MODE.DIRECT)
    frames = []

    @ffi.callback('void(lv_display_t *, lv_area_t *, uint8_t *)')
    def flush(disp, area, pixels):
        if capture[0]:
            frames.append(bytes(ffi.buffer(framebuffer)))
        C.lv_display_flush_ready(disp)

    capture = [False]
    display.set_flush_cb(flush)
    root = lv.obj(None)
    lv.screen_load(root)
    C.lv_refr_now(ffi.NULL)
    old = load_previous(v1)(root, 104, 72, pack)
    new = AceWidget(root, 104, 72, pack, widget_event=widget_event, delete_widgets=delete_widgets)
    palette = (0xFFFFFF, 0x9EA6B4, 0x212721, 0xA442EB)
    refs = [((0xFFFFFF, 0x9EA6B4, 0x212721, None), 1, 0xFFFFFF),
            ((0xE53935, 0xF2C200, None, 0x2E7D32), 2, 0x4FD88A),
            ((None,) * 4, None, 0xFFFFFF), (palette, 4, 0xFF6A1A)]

    def full_state(state):
        if not dark_lift:
            return state
        colours, slot, led = state
        return tuple(ace_preview.spool_tint(c) if c is not None else None for c in colours), slot, led

    def assert_state(state, png=False):
        old.set_state(*full_state(state))
        new.set_state(*state)
        assert old._data == new._data, state
        if png:
            rgb = np.frombuffer(new._data, dtype=np.uint8).reshape(280, 368, 4)[..., 2::-1]
            with patch.object(ace_preview, 'load', reference_layer):
                expected = ace_preview.compose(master, manifest, *state, dark_lift=dark_lift)
            assert np.array_equal(rgb, expected), state
        lv.tick_inc(2)
        lv.timer_handler()

    for state in refs:
        assert_state(state, True)
    for mask in range(16):
        assert_state((tuple(c if mask & 1 << i else None for i, c in enumerate(palette)), 2, 0x808080), True)
    for colours in ((0xFFFFFF, 0x8A8D91, 0x3A3C40, None), (0xE53935, 0x1E88E5, 0x43A047, 0xFB8C00)):
        for slot in (None, 1, 2, 3, 4):
            assert_state((colours, slot, 0xFFFFFF), True)
    dark_cases = {0x000000: 0x2C2E32, 0x1A1A1A: 0x46484C, 0x10204A: 0x3C4E7C, 0x404040: 0x6C6E72,
                  0x980000: 0xC42E32, 0x990000: 0x990000, 0x9A0000: 0x9A0000}
    if dark_lift:
        for color, tint in dark_cases.items():
            assert ace_widget._spool_tint(color) == ace_preview.spool_tint(color) == tint
            assert_state(((0xF2F2EE, color, 0xFB8C00, None), 2, color), True)
    rng = random.Random(0xACE)
    state = refs[0]
    categories = {'led': [], 'colour': [], 'occupancy': []}
    for i in range(600):
        colours, selected, led = state
        mode = i % 3
        if mode == 0:
            next_state = (colours, rng.choice((None, 1, 2, 3, 4)), rng.randrange(0x1000000))
        elif mode == 1 and any(c is not None for c in colours):
            slots = [j for j, c in enumerate(colours) if c is not None]
            j = rng.choice(slots)
            next_state = (colours[:j] + (rng.randrange(0x1000000),) + colours[j + 1:], selected, led)
        else:
            positions = set(rng.sample(range(4), rng.randrange(1, 5)))
            next_state = (tuple((rng.randrange(0x1000000) if c is None else None) if j in positions else c
                                for j, c in enumerate(colours)), selected, led)
        assert_state(next_state, dark_lift)
        if next_state != state:
            if next_state[0] == state[0]:
                if next_state[1] is None and state[1] is None:
                    state = next_state
                    continue
                kind = 'led'
            elif tuple(c is None for c in next_state[0]) == tuple(c is None for c in state[0]):
                kind = 'colour'
            else:
                kind = 'occupancy'
            categories[kind].append((state, next_state))
        state = next_state

    timings = {}
    for kind, pairs in categories.items():
        before, after = [], []
        for i, (source, target) in enumerate(pairs[:60]):
            arms = ((old, before, full_state(source), full_state(target)), (new, after, source, target))
            for widget, samples, start_state, end_state in (arms if i % 2 == 0 else arms[::-1]):
                widget.set_state(*start_state)
                start = perf_counter_ns()
                widget.set_state(*end_state)
                samples.append((perf_counter_ns() - start) / 1e6)
            lv.tick_inc(2)
            lv.timer_handler()
        timings[kind] = {'full': stats(before), 'incremental': stats(after)}

    # Match the user tap fixture and keep the draw timing independent of scanout.
    colours = (0xF2F2EE, 0x9EA6B4, 0x212721, None)
    new.set_state(colours, 1, 0xFFFFFF)
    tap_composites = []
    for i in range(24):
        start = perf_counter_ns()
        new.set_state(colours, 2 if i % 2 == 0 else 1, 0xFFFFFF)
        tap_composites.append((perf_counter_ns() - start) / 1e6)
    timings['selection_1_to_2'] = stats(tap_composites)

    old.destroy()
    new.set_state(*refs[0])
    old_data = bytes(new._data)
    assert new.set_state(*refs[1], defer=True)
    assert new.set_state(*refs[3], defer=True)
    assert bytes(new._data) == old_data
    C.lv_refr_now(ffi.NULL)
    ring = lv.obj(root)
    ring.set_size(16, 16)
    ring.set_pos(500, 90)
    capture[0] = True
    lv.tick_inc(2)
    lv.timer_handler()
    assert new._state == refs[3] and len(frames) >= 1
    ace_roi = lambda fb: b''.join(fb[y * 3200 + 416:y * 3200 + 1888] for y in range(72, 352))
    assert ace_roi(frames[0]) == old_data
    assert not new.set_state(*refs[3])
    # The visible scene is later deleted by the stack's widget lifecycle.
    assert new.set_state(*refs[0], defer=True)
    retained = {'base': len(new._base), 'masks': sum(map(len, new._masks.values())), 'image': len(new._data)}
    new.destroy()
    assert new._timer is None and not new._base and new.image is None
    lv.tick_inc(2)
    lv.timer_handler()
    with TemporaryDirectory() as temp:
        broken = Path(temp) / 'broken'
        copytree(pack, broken)
        bad_patch = broken / 'spool/e4.argb.z'
        bad_patch.chmod(0o600)  # The frozen source pack can be read-only.
        bad_patch.write_bytes(bytes(bad_patch.stat().st_size))
        broken_widget = AceWidget(root, 0, 0, broken, widget_event=widget_event, delete_widgets=delete_widgets)
        assert broken_widget.set_state(*refs[3])
        with TestCase().assertLogs('ace_widget', level='WARNING') as warnings:
            assert broken_widget.set_state(*refs[0])  # the previously visible pixels are now hidden
            assert not broken_widget.set_state(refs[0][0], 2, 0xFFFFFF)
        assert len(warnings.records) == 1 and broken_widget.image.has_flag(lv.OBJ_FLAG.HIDDEN)
        assert broken_widget.set_state(*refs[3])
        broken_widget.destroy()
    print(json.dumps({'exact': {'random': 600, 'occupancy': 16, 'references': 4, 'proof_states': 10,
                                'dark_and_boundary': len(dark_cases) if dark_lift else 0, 'mismatches': 0},
                      'timings': timings, 'retained_bytes': retained}, indent=2))


if __name__ == '__main__':
    check(*map(Path, sys.argv[1:]))
