#!/usr/bin/env python3
"""Exercise an ACE pack with the host LVGL renderer.

Usage: KOBRA_HOST_LVGL=/path/to/pylv python3 -B tools/tests/check-ace-pack.py [PACK]
"""

from itertools import product
import os
from pathlib import Path
import sys
from unittest.mock import patch


APP = Path(__file__).resolve().parents[2] / 'app'
sys.path[:0] = [os.environ['KOBRA_HOST_LVGL'], str(APP)]

import lvgl as lv
from ace_widget import AceWidget, WARM_BYTES, _spool_tint, _WarmPack
from main import delete_widgets, widget_event
from memory_budget import LEAN_SHED, SOFT_SHED, MemoryBudget


def main(pack):
    ffi, lib = lv.ffi, lv._lvgl
    lv.init()
    display = lv.display_create(800, 480)
    frame = ffi.new('uint8_t[]', 800 * 480 * 4)
    lib.lv_display_set_color_format(display._pointer, lv.COLOR_FORMAT.XRGB8888.value)
    display.set_buffers(frame, None, len(frame), lv.DISPLAY_RENDER_MODE.FULL)
    root = lv.screen_active()
    selected = []

    def widget(**kwargs):
        return AceWidget(root, 104, 56, pack, selected.append,
                         widget_event=widget_event, delete_widgets=delete_widgets, **kwargs)

    damage = []
    ace = widget(on_present=damage.append)
    # The tint gate and the RGB lift below it are shared with the old packs.
    assert _spool_tint(0x000000) == 0x2c2e32
    assert _spool_tint(0x4c4c4c) == 0x787a7e
    assert _spool_tint(0x4c4d4d) == 0x4c4d4d
    assert ace._pack is not None
    width, height = ace._pack.width, ace._pack.height
    for slot, (x0, y0, x1, y1) in enumerate(ace._pack.bays, 1):
        assert ace.bay_at(104 + (x0 + x1) // 2, 56 + (y0 + y1) // 2) == slot
        assert (x1 - x0) >= 64 and (y1 - y0) >= 64
        lib.lv_obj_send_event(ace._targets[slot - 1]._pointer, lv.EVENT_CODE.CLICKED.value, ffi.NULL)
    assert selected == [1, 2, 3, 4]
    assert ace.bay_at(103, 170) is None
    colours = (0xf2f2ee, 0x9ea6b4, 0x212721, 0x5479e6)
    for i, loaded in enumerate(product((True, False), repeat=4)):
        state = tuple(colour if present else None for colour, present in zip(colours, loaded))
        slot, led = i % 4 + 1, 0xe8ecf4 if i % 2 else 0xffac42
        assert ace.set_state(state, slot, led, defer=True)
        assert ace.pending and ace.present_pending() and not ace.pending
        assert not ace.set_state(state, slot, led)
        cold = widget()
        assert cold.set_state(state, slot, led)
        assert bytes(ace._data) == bytes(cold._data), (state, slot)
        root.update_layout()
        assert ace.image.get_width() == width and ace.image.get_height() == height
        cold.destroy()
    for spools in (colours, (colours[0], None, None, colours[3]), (None,) * 4):
        assert ace.set_state(spools, 1, 0xffac42)
        damage.clear()
        assert ace.set_state(spools, 4, 0xe8ecf4, defer=True)
        assert not damage and ace.present_pending()
        if pack.resolve() == APP / 'assets' / 'ace':
            assert damage == [(48, 167, 117, 214), (267, 167, 336, 214)], damage
        cold = widget()
        assert cold.set_state(spools, 4, 0xe8ecf4)
        assert bytes(ace._data) == bytes(cold._data)
        cold.destroy()

    if pack.resolve() == APP / 'assets' / 'ace':
        budget = MemoryBudget(lambda: False)
        warm = _WarmPack(budget)
        with patch.dict(os.environ, KOBRA_ACE_DIR=str(pack)), \
                patch('memory_budget.available_kib', return_value=96 * 1024):
            budget.level = SOFT_SHED
            assert not warm.prepare() and warm.cost_kib == 0
            budget.level = 0
            assert warm.prepare() and not warm.prepare()
            cost = budget.cache_costs_kib()['ACE warm inputs']
            assert 0 < cost <= WARM_BYTES // 1024
            assert budget.shed_caches(LEAN_SHED) == (True, cost)
            assert warm.decoded is None
            assert warm.prepare()
        cold = widget()
        assert cold.set_state(colours, 1, 0xffac42)
        with patch('ace_widget._inflate', side_effect=AssertionError('decoded inputs must be reused')):
            prepared = widget(warm=warm)
            assert warm.cost_kib == 0 and warm.decoded is None
            assert prepared.set_state(colours, 1, 0xffac42)
        assert bytes(prepared._data) == bytes(cold._data)
        prepared.destroy()
        cold.destroy()
    assert lib.lv_canvas_get_draw_buf(ace._canvas._pointer).data_size == 4
    assert ace.set_state(colours, 1, 0xe8ecf4, defer=True)
    ace.destroy()
    assert not ace.pending and ace._canvas is None
    print(f'PASS {width}x{height} ACE: 16 load patterns, split LED damage, deferred and cold composites')


if __name__ == '__main__':
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else APP / 'assets' / 'ace')
