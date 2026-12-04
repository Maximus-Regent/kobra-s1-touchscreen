#!/usr/bin/env python3
"""Check live subscription wakeups, progress retargeting, and print ETA."""
from pathlib import Path
import sys
import threading
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'app'))
from moon import Moon, _live_status_change, _subscription
from print_eta import PrintETA
from ui_motion import EasedValue


class LiveStatusTests(unittest.TestCase):
    def test_only_visible_telemetry_wakes_ui_but_raw_state_is_published(self):
        wakes = []
        client = Moon.__new__(Moon)
        client.state = {}
        client._view = 'print'
        client._initial_status_done = threading.Event()
        client.notify = lambda: wakes.append('immediate')
        client.live_notify = lambda: wakes.append('live')
        client._observe_runout = lambda _: None
        steady = {'online': True, 'extruder': {'temperature': 196.9, 'target': 200},
                  'print_stats': {'state': 'printing'}, 'fan': {'speed': .701}}
        client._publish_state(steady)
        self.assertTrue(client._initial_status_done.is_set())
        client._initial_status_done.clear()
        within_degree = dict(steady, extruder={'temperature': 196.8, 'target': 200}, fan={'speed': .704})
        client._publish_state(within_degree)
        self.assertIs(client.state, within_degree)
        self.assertEqual(wakes, ['immediate'])
        self.assertTrue(client._initial_status_done.is_set())
        client._initial_status_done.clear()
        # Crossing the heating threshold also matters when the text is still 197°.
        holding = dict(within_degree, extruder={'temperature': 197.1, 'target': 200})
        client._publish_state(holding)
        self.assertTrue(client._initial_status_done.is_set())
        client._publish_state(dict(holding, print_stats={'state': 'paused'}))
        self.assertEqual(wakes, ['immediate', 'live', 'immediate'])

    def test_part_fan_is_subscribed_only_on_print(self):
        self.assertEqual(_subscription('print', {})['fan'], ['speed'])
        self.assertNotIn('fan', _subscription('home', {}))

    def test_progress_leaving_a_rounding_tie_wakes_ui(self):
        old = {'virtual_sdcard': {'progress': .425}}
        new = {'virtual_sdcard': {'progress': .42501}}
        self.assertTrue(_live_status_change(old, new))

    def test_tune_outline_wakes_when_rounded_speed_stays_the_same(self):
        below = {'gcode_move': {'speed_factor': 1.246}}
        exact = {'gcode_move': {'speed_factor': 1.25}}
        above = {'gcode_move': {'speed_factor': 1.254}}
        self.assertTrue(_live_status_change(below, exact, view='print'))
        self.assertTrue(_live_status_change(exact, above, view='print'))
        self.assertFalse(_live_status_change(below, above, view='print'))
        self.assertFalse(_live_status_change(below, exact, view='home'))

    def test_done_bed_wakes_when_truncated_temperature_crosses_cooling_threshold(self):
        old = {'heater_bed': {'temperature': 36.3, 'target': 0}}
        new = {'heater_bed': {'temperature': 35.9, 'target': 0}}
        self.assertFalse(_live_status_change(old, new, view='print'))
        self.assertTrue(_live_status_change(old, new, view='done'))

    def test_eta_holds_a_minute_boundary_and_freezes_while_paused(self):
        eta = PrintETA()
        wall = 12000
        self.assertEqual(eta.update(1, 0, 119, False, 0, wall), (60, 201))
        for second in range(1, 12):
            _, minute = eta.update(1, second, 119 - second + (-1) ** second * 15,
                                   False, second, wall + second)
            self.assertEqual(minute, 201)
        paused = eta.update(1, 12, 107, True, 12, wall + 12)[0]
        self.assertEqual(eta.update(1, 13, 300, True, 90, wall + 90)[0], paused)
        self.assertEqual(eta.update(1, 14, 300, False, 91, wall + 91)[0], paused)
        self.assertEqual(eta.update(2, 1, 300, False, 92, wall + 92)[0], 300)

    def test_progress_retargets_from_painted_value_and_stops_while_hidden(self):
        class Motion:
            update = None

            def start(self, owner, update, spec):
                self.update = update

            def stop(self, owner):
                self.update = None

        motion = Motion()
        visible = True
        pixels = []
        bar = EasedValue(motion, object(), pixels.append, lambda: visible)
        self.assertTrue(bar.set(10))
        self.assertIsNone(motion.update)
        self.assertFalse(bar.set(20))
        motion.update(.5)
        self.assertFalse(bar.set(25))
        motion.update(.5)
        self.assertEqual(pixels, [10, 15, 20])
        visible = False
        self.assertFalse(motion.update(.9))
        self.assertIsNone(motion.update)
        self.assertTrue(bar.set(25))
        self.assertEqual(pixels[-1], 25)


if __name__ == '__main__':
    unittest.main()
