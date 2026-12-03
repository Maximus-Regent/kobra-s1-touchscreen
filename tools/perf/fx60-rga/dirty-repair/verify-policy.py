"""Exercise the unchanged FX subscription and production slide/coast gates."""

from pathlib import Path
import os
import sys
from types import SimpleNamespace
from unittest.mock import Mock


sys.path.insert(0, str(Path(sys.argv[1]).resolve()))
import main
import instant_nav
from moon import Moon, _subscription


status = {'print_stats': {'state': 'standby'}}
assert _subscription('home', status) == _subscription('files', status)
assert 'ttg_map' in _subscription('home', status)['mmu']
print('PASS: Home and Files share the MMU subscription including ttg_map')
if hasattr(instant_nav, 'dirty_prepare_budget'):
    fields = set(_subscription('files', status)['mmu'])
    for tab in ('filament', 'controls', 'move', 'settings'):
        assert fields <= set(_subscription(tab, status)['mmu']), tab
    assert 'reason_for_pause' in _subscription('filament', status)['mmu']
    assert 'homed_axes' in _subscription('move', status)['toolhead']
    print('PASS: all browse rail subscriptions preserve the retained spool strip and file planning fields')

if os.environ.get('FX_REPAIR_REVISION') == 'r4':
    assert _subscription('home', status) == _subscription('controls', status)
    assert _subscription('controls', status)['extruder'] == ['temperature', 'target']
    assert _subscription('controls', status)['heater_bed'] == ['temperature', 'target']
    sent = []
    client = SimpleNamespace(_view='home', _signal=SimpleNamespace(send=sent.append))
    Moon.set_view(client, 'controls')
    assert client._view == 'controls' and not sent
    Moon.set_view(client, 'move')
    assert client._view == 'move' and sent == [b'v']
    print('PASS: Controls skips an equivalent subscription wake and Move requests its additional fields')

app = main.App.__new__(main.App)
app.modal_open = lambda: False
app.toast_obj = None
app.frame_pending = None
app.pstate = lambda: 'standby'
app.memory_pressure = False
app.printmode = SimpleNamespace(lean_requested=lambda: True, speculative=False)
home, files = (SimpleNamespace(key=('browse', tab)) for tab in ('home', 'files'))
rail = SimpleNamespace(keys=(home.key, files.key), allow_effect=Mock(), sync_backend=Mock())
assert app.rail_destination(rail, home, files) == (None, False, 'memory-or-lean')
rail.sync_backend.assert_not_called()
app.printmode.lean_requested = lambda: False
app.memory_pressure = True
assert app.rail_destination(rail, home, files) == (None, False, 'memory-or-lean')
rail.sync_backend.assert_not_called()

app.shift_files = Mock(return_value=False)
files.files_drag_surface = object()
files.files_arrows = {}
contact = SimpleNamespace(files_view=files, release=Mock(return_value=(None, 0, 0)))
app.snap_files(contact, 0)
contact.release.assert_called_once_with(0, coast=False)
print('PASS: LEAN and pressure reject slides and LEAN disables Files coast')

main.lv.init()
display = main.lv.display_create(main.W, main.H)
fill, update = main.bar(display.get_screen_active(), 10, 10, 100, 4, main.TX, marker=False)
old_widths = []


def before_progress(_holder):
    old_widths.append(fill.width)


update(.25, before_progress)
update(.26, before_progress)
update(.55, before_progress)
assert old_widths == [0, 25] and fill.width == 55
print('PASS: progress damage is recorded before pixel changes and skipped below the display step')

if hasattr(main.App, 'same_except_measured_temperature'):
    same = main.App.same_except_measured_temperature
    before = {'extruder': {'temperature': 23, 'target': 0}, 'mmu': {'gate_material': ['PLA']}}
    assert same(before, {**before, 'extruder': {'temperature': 86, 'target': 0}})
    assert not same(before, {**before, 'extruder': {'temperature': 86, 'target': 150}})
    assert not same(before, {**before, 'mmu': {'gate_material': ['PETG']}})
    print('PASS: incremental projection preserves heater target and structural state changes')
