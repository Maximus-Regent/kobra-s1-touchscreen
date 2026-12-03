#!/usr/bin/env python3
"""Exercise an ACE pack with the host LVGL renderer.

Usage: KOBRA_HOST_LVGL=/path/to/pylv python3 -B tools/tests/check-ace-pack.py [PACK]
"""

from itertools import product
import os
from pathlib import Path
import sys


APP = Path(__file__).resolve().parents[2] / 'app'
sys.path[:0] = [os.environ['KOBRA_HOST_LVGL'], str(APP)]

import lvgl as lv
from ace_widget import AceWidget, _spool_tint
from main import delete_widgets, widget_event


def main(pack):
    ffi, lib = lv.ffi, lv._lvgl
    lv.init()
    display = lv.display_create(800, 480)
    frame = ffi.new('uint8_t[]', 800 * 480 * 4)
    lib.lv_display_set_color_format(display._pointer, lv.COLOR_FORMAT.XRGB8888.value)
    display.set_buffers(frame, None, len(frame), lv.DISPLAY_RENDER_MODE.FULL)
    root = lv.screen_active()
    selected = []

    def widget():
        return AceWidget(root, 104, 56, pack, selected.append,
                         widget_event=widget_event, delete_widgets=delete_widgets)

    ace = widget()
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
    assert lib.lv_canvas_get_draw_buf(ace._canvas._pointer).data_size == 4
    assert ace.set_state(colours, 1, 0xe8ecf4, defer=True)
    ace.destroy()
    assert not ace.pending and ace._canvas is None
    print(f'PASS {width}x{height} ACE: 16 load patterns, four bay hits and LEDs, deferred and cold composites')


if __name__ == '__main__':
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else APP / 'assets' / 'ace')
