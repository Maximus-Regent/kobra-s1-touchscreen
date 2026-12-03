"""Exercise the exact deployed snapshot path on ARM with an offscreen LVGL display."""
import sys

# The small cached Rinkhals Python tree omits several pure-Python packages.
sys.path.insert(0, '/home/z/files-fast-arm-stdlib')
sys.path.append(sys.argv[4])

import ast
import ctypes as ct
import os
from pathlib import Path
from types import SimpleNamespace as NS


def load_nodes(path, names, bindings, owner=None):
    tree = ast.parse(path.read_text(), filename=str(path))
    body = tree.body
    if owner:
        body = next(node.body for node in body if isinstance(node, ast.ClassDef) and node.name == owner)
    nodes = [node for node in body if getattr(node, 'name', None) in names]
    assert len(nodes) == len(names), names
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(path), 'exec'), bindings)


def main():
    app, stock, probe = map(Path, sys.argv[1:4])
    library = ct.CDLL(str(stock), mode=ct.RTLD_GLOBAL)
    assert not hasattr(library, 'lv_snapshot_take_to_draw_buf')
    print('Stock ARM LVGL lacks lv_snapshot_take_to_draw_buf, as expected')
    snapshot = ct.CDLL(str(app / 'fx_snapshot.so'), mode=ct.RTLD_GLOBAL)

    class NeonLoader:
        def __init__(self):
            self.slide = ct.CDLL(str(app / 'artifacts/ui_transition.so')).fx_slide

    warnings = []
    lv = NS(ffi=NS(new=lambda name: object()), _lvgl=library, __file__=str(stock), _target_library=stock.name,
            COLOR_FORMAT=NS(XRGB8888=NS(value=0)), DISPLAY_ROTATION=NS(_180=NS(value=0)),
            RESULT=NS(OK=NS(value=0)), EVENT_CODE=NS(INVALIDATE_AREA=0))
    bindings = dict(ct=ct, os=os, lv=lv, Path=Path, Neon=NeonLoader,
                    STEPS={'slide': 7, 'fade': 17}, TAP_PREPARE_BUDGET=.025, DIRTY_PREPARE_BUDGET=.030,
                    log=NS(warning=lambda message, *args: warnings.append(message % args)))
    load_nodes(app / 'instant_nav.py', {'Rect', 'dirty_prepare_budget', 'SnapshotRenderer', 'RailSnapshots'},
               bindings)
    rail = bindings['RailSnapshots']
    rail.capture_one = lambda self, *args: 'snapshot capture requested'
    sys.modules['instant_nav'] = NS(RailSnapshots=rail)
    bindings.update(HERE=str(app), BROWSE_TABS=(), widget_event=lambda *args: None)
    load_nodes(app / 'main.py', {'capture_idle_snapshot'}, bindings, owner='App')
    fixture = NS(memory_budget=None, memory_pressure=False, display_pipeline=NS(scanout=object()),
                 printmode=NS(lean_requested=lambda _: False), snapshots_enabled=True, boot_player_pending=False,
                 first_frame_rendered=True, boot_reveal=None, snapshots=None, disp=object(),
                 pointer=NS(monotonic_reports=True), current=object(), screens={},
                 prepare_snapshot=None, snapshot_stamp=None, idle_input_pending=None)
    assert bindings['capture_idle_snapshot'](fixture, 0) == 'snapshot capture requested'
    assert fixture.snapshots_enabled and fixture.snapshots.effect == 'slide'
    take = fixture.snapshots.renderer.take
    assert ct.cast(take, ct.c_void_p).value == ct.cast(snapshot.lv_snapshot_take_to_draw_buf, ct.c_void_p).value
    assert fixture.snapshots.neon.slide and fixture.snapshots.repair_enabled
    assert not warnings, warnings
    print('Packaged App.capture_idle_snapshot selected the ARM helper, native slide and clipped renderer')

    ct.CDLL(str(app / 'artifacts/snapshot_repair.so'), mode=ct.RTLD_GLOBAL)
    renderer = ct.CDLL(str(probe))
    assert renderer.probe_init()
    renderer.probe_sample.argtypes = ct.c_uint, ct.c_bool, ct.c_uint
    for clipped in (False, True):
        for index in range(4):
            assert renderer.probe_sample(index, clipped, 4) and renderer.probe_rgb_equal()
    print('QEMU Cortex-A7: 4 full snapshots and 4 clipped repairs matched the offscreen LVGL reference')


if __name__ == '__main__':
    main()
