"""Measure rail feedback, completed scanout and endpoint pixels on the host."""

import json
import math
import os
from statistics import median
import time


POINTS = {'home': (52, 48), 'filament': (52, 124), 'files': (52, 205),
          'controls': (52, 285), 'settings': (52, 432)}
DESTINATIONS = ('filament', 'home', 'files', 'home', 'controls', 'home', 'settings', 'home')
PROBES = (('controls', 'cold', 23), ('home', 'return', 23),
          ('controls', 'hidden-23-to-86', 86), ('home', 'return', 86),
          ('controls', 'widen', 186), ('home', 'return', 186),
          ('controls', 'shrink', 9), ('home', 'return', 9),
          ('controls', 'hide', 9), ('home', 'return', 9),
          ('controls', 'show', 9))


def install(app, kms, screen_pixels):
    class RailReplay:
        def __init__(self):
            self.sample = None
            self.show = app.show_view
            self.state = app.st
            self.force_temperature = None
            self.projected = None
            self.real_state = None
            self.complete = kms.Scanout._complete
            app.show_view = self.show_view
            app.st = self.status
            kms.Scanout._complete = lambda scanout, ts: self.complete_flip(scanout, ts)
            if hasattr(kms.Scanout, '_report_native_rail_frames'):
                self.report_native = kms.Scanout._report_native_rail_frames
                kms.Scanout._report_native_rail_frames = (
                    lambda scanout, *args: self.native_frames(scanout, *args))
            self.reference = app.display_pipeline.lv.ffi.new('uint8_t[]', kms.SIZE)
            self.app = app
            for name in ('service_rail_transition', 'service_rail_slide'):
                if (service := getattr(app.display_pipeline, name, None)) is not None:
                    self.service_native = service
                    setattr(app.display_pipeline, name, self.rail_service)
                    break
            self.trace_regions = os.environ.get('FX_REPAIR_TRACE_REGIONS') == '1'
            self.projecting_view = None
            if self.trace_regions:
                from main import Region

                update = Region.update

                def trace_update(region, key, draw, *args):
                    changed = update(region, key, draw, *args)
                    if changed and self.sample and app.current.key == self.projecting_view:
                        self.sample.setdefault('rebuilt_regions', []).append(draw.__name__)
                    return changed

                Region.update = trace_update

        def rail_service(self, input_fd, wake_fd, *, during_commit=False):
            from r4_probe import arm_gil
            if during_commit and arm_gil is not None and self.sample is not None:
                arm_gil()
            return self.service_native(input_fd, wake_fd, during_commit=during_commit)

        def status(self):
            state = self.state()
            if self.force_temperature is None or state is self.projected:
                return state
            if state is not self.real_state:
                self.real_state = state
                self.projected = {**state, 'extruder': {**state['extruder'],
                                  'temperature': self.force_temperature}}
            return self.projected

        def readout(self, target, temperature):
            def locate(obj):
                if hasattr(obj, 'get_text') and obj.get_text() == f'{temperature}°' and obj.get_x() == -2:
                    return obj
                for i in range(obj.get_child_count()):
                    match = locate(obj.get_child(i))
                    if match is not None:
                        return match
            label = locate(target.root)
            assert label is not None, temperature
            return label

        def change_visibility(self, view, hidden):
            target = app.screens[view]
            assert target is not app.current
            lv = app.display_pipeline.lv
            # The large readout is placed at x = -2 relative to the heat panel.
            if hidden:
                self.hidden_label = self.readout(target, 9)
            rail = app.snapshots
            rail.widget_changing(target, self.hidden_label)
            target.snapshot_revision += 1
            update = self.hidden_label.add_flag if hidden else self.hidden_label.remove_flag
            update(lv.OBJ_FLAG.HIDDEN)

        def show_view(self, view):
            sample = self.sample
            if sample is None or view != ('browse', sample['tab']):
                return self.show(view)
            begin, cpu = time.monotonic_ns(), time.thread_time_ns()
            sample.setdefault('show_begin_ns', begin)
            try:
                return self.measure_show_view(view)
            finally:
                sample['show_cpu_ns'] = sample.get('show_cpu_ns', 0) + time.thread_time_ns() - cpu
                sample['show_wall_ns'] = sample.get('show_wall_ns', 0) + time.monotonic_ns() - begin

        def measure_show_view(self, view):
            sample = self.sample
            screen = ('browse', sample['tab']) if sample else None
            action = sample.get('probe') if view == screen and 'commit' not in sample else None
            if action:
                state = app._state
                self.force_temperature = sample['expected']
                self.real_state = self.projected = None
                app._state = self.status()
                try:
                    if action == 'hidden-23-to-86':
                        assert app.current.key != view and app.screens[view].cache['c0'] == 23
                    if action in ('widen', 'shrink'):
                        target = app.screens[view]
                        sample['width_before'] = self.readout(target, target.cache['c0']).get_width()
                    if action in ('hide', 'show'):
                        self.change_visibility(view, action == 'hide')
                    result = self.show(view)
                finally:
                    app._state = state
            else:
                if sample and self.trace_regions and view == screen:
                    mmu = app.st().get('mmu') or {}
                    sample['has_materials'] = 'gate_material' in mmu
                    sample['has_tool_map'] = 'ttg_map' in mmu
                    self.projecting_view = view
                try:
                    result = self.show(view)
                finally:
                    self.projecting_view = None
            if not sample or view != ('browse', sample['tab']) or app.view != view or 'commit' in sample:
                return result
            sample['commit'] = time.monotonic_ns()
            sample['temperature'] = sample.get('expected', app.st().get('extruder', {}).get('temperature'))
            sample['prep_ms'] = app.rail_prepare_s * 1000
            sample['reason'] = app.rail_prepare_reason
            if (phases := getattr(app, 'rail_prepare_phases', None)) is not None:
                sample['phases_ms'] = {name: phases.get(name, 0) * 1000
                                       for name in ('projection', 'clip', 'sync', 'full')}
                sample['fallback'] = phases.get('fallback')
                sample['press_prep_ms'] = phases.get('press_total', 0) * 1000
                sample['press_result'] = phases.get('press_result')
                assert sample['prep_ms'] + .001 >= sum(sample['phases_ms'].values()), sample
            if action in ('widen', 'shrink'):
                sample['width_after'] = self.readout(app.current, sample['temperature']).get_width()
                if action == 'widen':
                    assert sample['width_after'] > sample['width_before'], sample
                else:
                    assert sample['width_after'] < sample['width_before'], sample
            if sample['oracle']:
                expected = sample['temperature']
                label = app.current.cache.get('tb_n')
                if label is not None and expected is not None:
                    assert label == f'{round(expected)}°', (view, label, expected)
                rail = app.snapshots
                rail.renderer.render(app.current.root, app.display_pipeline.snapshot_scratch, self.reference)
            return result

        def check_endpoint(self, scanout, page, timestamp):
            sample = self.sample
            if sample['oracle']:
                # X is padding. Require equality in every pixel's three RGB channels.
                reference = scanout._ffi.buffer(self.reference, kms.SIZE)[:]
                actual = scanout._ffi.buffer(page.pixels, kms.SIZE)[:]
                sample['oracle_match'] = all(reference[i::4] == actual[i::4] for i in range(3))
            sample['endpoint'] = timestamp

        def native_frames(self, scanout, transition, frames, count, endpoint):
            sample = self.sample
            if sample and 'commit' in sample:
                for frame in frames[0:count]:
                    sample['frames'] += 1
                    sample.setdefault('flip_ns', []).append(frame.confirmed_ns)
                    sample.setdefault('native_sequence', []).append(frame.sequence)
                    sample.setdefault('queue_ns', []).append(frame.queued_ns)
                    if frame.slot != transition.slots:
                        sample['animated'] = True
                        sample.setdefault('transition_first', frame.confirmed_ns)
                    if 'first' not in sample:
                        sample['first'] = frame.confirmed_ns
                        sample['first_kind'] = 'content'
                if endpoint is not None:
                    self.check_endpoint(scanout, endpoint, frames[count - 1].confirmed_ns)
            return self.report_native(scanout, transition, frames, count, endpoint)

        def complete_flip(self, scanout, timestamp):
            sample = self.sample
            page = scanout._pending
            transition = scanout._transition
            if sample and page is not None and timestamp is not None and timestamp >= sample['down']:
                data = scanout._ffi.buffer(page.pixels, kms.SIZE)
                if 'first' not in sample and screen_pixels(data, sample['crop']) != sample['before']:
                    sample['first'] = timestamp
                    sample['first_kind'] = 'feedback' if timestamp < sample.get('up', timestamp + 1) else 'content'
                if 'commit' in sample:
                    if transition is not None:
                        sample['frames'] += 1
                        sample.setdefault('flip_ns', []).append(timestamp)
                        sample.setdefault('queue_ns', []).append(getattr(scanout._device, 'queue_ns', None))
                    if transition is not None and page is not transition.final_page:
                        sample['animated'] = True
                        sample.setdefault('transition_first', timestamp)
                    else:
                        self.check_endpoint(scanout, page, timestamp)
            return self.complete(scanout, timestamp)

        def run(self, touch, wait_for, times, oracle):
            oracle = oracle and os.environ.get('FX_REPAIR_NO_ORACLE') != '1'
            wait_for(lambda: app.view == ('browse', 'home') and app.snapshots is not None
                     and all(key in app.snapshots.entries for key in app.snapshots.keys),
                     'all five retained pages', timeout=45)
            results = []
            tap_gap = float(os.environ.get('FX_REPAIR_TAP_GAP', '2.2'))
            cases = [(tab, None, None) for tab in DESTINATIONS * (times + bool(oracle))]
            if oracle:
                cases += list(PROBES)
            for tab, probe, expected in cases:
                wait_for(lambda: not app.display_pipeline.scanout.busy, 'previous scanout', timeout=4)
                x, y = POINTS[tab]
                crop = (x - 20, y + 8, 40, 16)
                device = app.display_pipeline.scanout._device
                check_pixels = len(results) >= len(DESTINATIONS) * times
                self.sample = {'tab': tab, 'oracle': check_pixels, 'crop': crop,
                               'before': screen_pixels(device.pages[device.selected], crop),
                               'animated': False, 'frames': 0, 'down': time.monotonic_ns()}
                if probe:
                    self.sample.update(probe=probe, expected=expected)
                row = self.sample
                touch(tab, row)
                wait_for(lambda: 'endpoint' in row, f'{tab} confirmed endpoint', timeout=8)
                self.sample = None
                row.pop('before')
                row.pop('crop')
                assert 'first' in row, row
                if check_pixels:
                    if row['animated']:
                        assert row['oracle_match'], row
                    if probe and tab == 'controls':
                        repaired = (row['reason'] == 'repaired' or
                                    row['reason'] == 'projected' and row['press_result'] == 'repaired')
                        assert row['animated'] and repaired, row
                    print(json.dumps(dict(event='dirty-oracle' if probe else 'pixel-oracle',
                                          tab=tab, animated=row['animated'], probe=probe,
                                          reason=row['reason'], prep_ms=row['prep_ms'],
                                          rgb_match=row['oracle_match'] if row['animated'] else None,
                                          width_before=row.get('width_before'),
                                          width_after=row.get('width_after'),
                                          temperature=row['temperature'])), flush=True)
                else:
                    print(json.dumps(dict(event='live-tap', **row)), flush=True)
                results.append(row)
                time.sleep(tap_gap)
            samples = [row for row in results if not row['oracle']]
            temperatures = {row['temperature'] for row in samples}
            assert len(temperatures) >= 3, temperatures
            first = sorted((row['first'] - row['down']) / 1e6 for row in samples)
            animated = [row for row in samples if row['animated']]
            release_to_first = sorted((row['transition_first'] - row['up']) / 1e6 for row in animated)
            fps = [(row['frames'] - 1) * 1e9 / (row['endpoint'] - row['transition_first'])
                   for row in animated]
            settled = {tab: median((row['endpoint'] - row['down']) / 1e6
                                   for row in samples if row['tab'] == tab) for tab in POINTS}
            gaps = [round((b - a) / 13_120_000) for row in animated
                    for a, b in zip(row['flip_ns'], row['flip_ns'][1:])]
            print(json.dumps(dict(event='live-summary', count=len(samples),
                                  animated=len(animated),
                                  minimum_frames=min((row['frames'] for row in animated), default=None),
                                  median_animation_fps=median(fps) if fps else None,
                                  release_to_slide_p95_ms=(release_to_first[math.ceil(len(animated) * .95) - 1]
                                                           if animated else None),
                                  distinct_temperatures=len(temperatures),
                                  press_feedback_first=sum(row['first_kind'] == 'feedback' for row in samples),
                                  press_prepared=sum(row.get('press_result') in ('repaired', 'projected') for row in samples),
                                  single_vblank_gaps=sum(gap == 1 for gap in gaps), gaps=len(gaps),
                                  p95_ms=first[math.ceil(len(first) * .95) - 1],
                                  settled_median_ms=settled)), flush=True)
    return RailReplay()
