"""Measure rail feedback, completed scanout and endpoint pixels on the host."""

import json
import math
from statistics import median
import time


POINTS = {'home': (52, 48), 'filament': (52, 124), 'files': (52, 205),
          'controls': (52, 285), 'settings': (52, 432)}
DESTINATIONS = ('filament', 'home', 'files', 'home', 'controls', 'home', 'settings', 'home')


def install(app, kms, screen_pixels):
    class RailReplay:
        def __init__(self):
            self.sample = None
            self.show = app.show_view
            self.complete = kms.Scanout._complete
            app.show_view = self.show_view
            kms.Scanout._complete = lambda scanout, ts: self.complete_flip(scanout, ts)
            self.reference = app.display_pipeline.lv.ffi.new('uint8_t[]', kms.SIZE)
            self.app = app

        def show_view(self, view):
            sample = self.sample
            result = self.show(view)
            if not sample or view != ('browse', sample['tab']) or app.view != view or 'commit' in sample:
                return result
            sample['commit'] = time.monotonic_ns()
            sample['temperature'] = app.st().get('extruder', {}).get('temperature')
            if sample['oracle']:
                expected = sample['temperature']
                label = app.current.cache.get('tb_n')
                if label is not None and expected is not None:
                    assert label == f'{round(expected)}°', (view, label, expected)
                rail = app.snapshots
                rail.renderer.render(app.current.root, app.display_pipeline.snapshot_scratch, self.reference)
            return result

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
                    if transition is not None and page is not transition.final_page:
                        sample['animated'] = True
                        sample.setdefault('transition_first', timestamp)
                    else:
                        if sample['oracle']:
                            # RGB equality across the first endpoint and an independent
                            # full redraw of the committed widgets. Frame X is padding.
                            reference = scanout._ffi.buffer(self.reference, kms.SIZE)
                            expected, actual = reference[:], data[:]
                            sample['oracle_match'] = (expected[0::4] == actual[0::4]
                                                      and expected[1::4] == actual[1::4]
                                                      and expected[2::4] == actual[2::4])
                        sample['endpoint'] = timestamp
            return self.complete(scanout, timestamp)

        def run(self, touch, wait_for, times, oracle):
            wait_for(lambda: app.view == ('browse', 'home') and app.snapshots is not None
                     and all(key in app.snapshots.entries for key in app.snapshots.keys),
                     'all five retained pages', timeout=45)
            results = []
            for tab in DESTINATIONS * times + (DESTINATIONS if oracle else ()):
                wait_for(lambda: not app.display_pipeline.scanout.busy, 'previous scanout', timeout=4)
                x, y = POINTS[tab]
                crop = (x - 20, y + 8, 40, 16)
                device = app.display_pipeline.scanout._device
                check_pixels = len(results) >= len(DESTINATIONS) * times
                self.sample = {'tab': tab, 'oracle': check_pixels, 'crop': crop,
                               'before': screen_pixels(device.pages[device.selected], crop),
                               'animated': False, 'frames': 0, 'down': time.monotonic_ns()}
                row = self.sample
                touch(tab, row)
                wait_for(lambda: 'endpoint' in row, f'{tab} confirmed endpoint', timeout=8)
                self.sample = None
                row.pop('before')
                row.pop('crop')
                assert 'first' in row, row
                if check_pixels:
                    assert row['oracle_match'], row
                    print(json.dumps(dict(event='pixel-oracle', tab=tab, animated=row['animated'],
                                          temperature=row['temperature'])), flush=True)
                else:
                    print(json.dumps(dict(event='live-tap', **row)), flush=True)
                results.append(row)
                time.sleep(.20)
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
            print(json.dumps(dict(event='live-summary', count=len(samples),
                                  animated=len(animated),
                                  minimum_frames=min((row['frames'] for row in animated), default=None),
                                  median_animation_fps=median(fps) if fps else None,
                                  release_to_slide_p95_ms=(release_to_first[math.ceil(len(animated) * .95) - 1]
                                                           if animated else None),
                                  distinct_temperatures=len(temperatures),
                                  press_feedback_first=sum(row['first_kind'] == 'feedback' for row in samples),
                                  p95_ms=first[math.ceil(len(first) * .95) - 1],
                                  settled_median_ms=settled)), flush=True)
    return RailReplay()
