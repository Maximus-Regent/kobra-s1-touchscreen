"""Exercise the new partial-path decisions with the existing fault fixture."""

from runpy import run_path
import sys
from unittest.mock import Mock, patch


suite = sys.argv.pop(2)
fixture = run_path(suite)['RailRepair']()
from instant_nav import SnapshotDamage
import instant_nav


for mutation in ('invalid-page', 'changed-view', 'structural', 'oversized'):
    fixture.setUp()
    rail, entry, screen = fixture.rail, fixture.entry, fixture.screen
    rail.repair_enabled = True
    rail.keys = (('browse', 'home'), screen.key)
    entry.revision = screen.snapshot_revision
    entry.damage = SnapshotDamage()
    entry.dirty = True
    if mutation == 'invalid-page':
        entry.screen = None
    elif mutation == 'changed-view':
        entry.screen = object()
    elif mutation == 'structural':
        screen.snapshot_revision += 1
    else:
        entry.damage.add((0, 0, 799, 479))
    assert fixture.run_repair() == (None, True, 'full-recapture'), mutation
    assert rail.cursor == 1, mutation
    entry.page.sync.assert_not_called()
    rail.renderer.render.assert_not_called()

print('PASS: incomplete, replaced, structural and oversized endpoints cut and prioritize a full idle recapture')

if hasattr(instant_nav, 'dirty_prepare_budget'):
    with patch.dict(instant_nav.os.environ, {}, clear=True):
        assert instant_nav.dirty_prepare_budget() == .030
        for value, expected in [('18', .018), ('invalid', .030), ('inf', .030), ('0', .030)]:
            instant_nav.os.environ['KOBRA_DIRTY_PREP_MS'] = value
            assert instant_nav.dirty_prepare_budget() == expected
    assert instant_nav.TAP_PREPARE_BUDGET == .025

    for trigger in ('untracked-revision', 'layout-managed', 'view-key', 'view-stamp',
                    'damage-pixel-limit', 'damage-rect-limit'):
        fixture.setUp()
        rail, entry, screen = fixture.rail, fixture.entry, fixture.screen
        rail.repair_enabled = True
        rail.keys = (screen.key,)
        entry.revision = screen.snapshot_revision
        entry.damage = SnapshotDamage()
        entry.dirty = True
        if trigger == 'untracked-revision':
            screen.snapshot_revision += 1
        elif trigger == 'view-key':
            entry.view_key = object()
        elif trigger == 'view-stamp':
            entry.stamp = object()
        elif trigger == 'damage-pixel-limit':
            entry.damage.add((0, 0, 799, 479))
        elif trigger == 'damage-rect-limit':
            for x in range(0, 90, 10):
                entry.damage.add((x, 0, x + 1, 1))
        else:
            entry.damage.blocked = 'layout-managed'
        phases = {}
        with patch('instant_nav.time.monotonic', return_value=1.0):
            assert rail.refresh_for_tap(screen, fixture.prepare, lambda _: True,
                                        fixture.parts_changed, 1.030, phases) == (None, True, 'full-recapture')
        assert phases['fallback'] == trigger, phases
        entry.page.sync.assert_not_called()
    print('PASS: tap diagnostics distinguish revision, layout, view key, stamp and both damage limits')

    fixture.setUp()
    rail, entry, screen = fixture.rail, fixture.entry, fixture.screen
    rail.repair_enabled = True
    rail.keys = (screen.key,)
    entry.revision = screen.snapshot_revision
    entry.damage = SnapshotDamage()
    entry.damage.add((380, 14, 430, 40))
    entry.dirty = True
    screen.root = Mock()
    fixture.prepare.side_effect = lambda _: setattr(fixture, 'clock', 1.004)
    entry.page.sync.side_effect = lambda **_: setattr(fixture, 'clock', fixture.clock + .003)
    rail.renderer.address = Mock(return_value=1)
    rail.renderer.repair = Mock(side_effect=lambda *_: setattr(fixture, 'clock', 1.033) or True)
    phases = {}
    with patch('instant_nav.time.monotonic', side_effect=lambda: fixture.clock):
        assert rail.refresh_for_tap(screen, fixture.prepare, lambda _: True,
                                    fixture.parts_changed, 1.030, phases) == (None, True, 'render-budget')
    assert {phase: round(phases[phase] * 1000) for phase in ('projection', 'clip', 'sync')} == {
        'projection': 4, 'clip': 26, 'sync': 6}
    assert entry.page.sync.call_count == 2
    print('PASS: dirty deadline override keeps the full budget and records all stages when a clip overruns')
