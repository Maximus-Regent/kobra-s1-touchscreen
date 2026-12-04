#!/usr/bin/env python3
"""Check live subscription wakeups, progress retargeting, and print ETA."""
from datetime import datetime
import os
from pathlib import Path
import sys
import threading
import time
import unittest
from unittest.mock import patch
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'app'))
from hero_display import printer_face_status
from moon import Moon, _live_status_change, _subscription
from print_eta import PrintETA, finish_caption, print_percent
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

    def test_exact_completion_wakes_even_when_both_values_round_to_100(self):
        old = {'virtual_sdcard': {'progress': .9999}}
        new = {'virtual_sdcard': {'progress': 1.0}}
        self.assertTrue(_live_status_change(old, new, view='print'))
        self.assertTrue(_live_status_change(old, new, view='home'))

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


class PrintReadoutTests(unittest.TestCase):
    def test_home_hero_uses_the_print_percentages(self):
        state = {'online': True, 'print_stats': {'state': 'printing'},
                 'virtual_sdcard': {'progress': .996},
                 'extruder': {'temperature': 144, 'target': 220}}
        self.assertEqual(printer_face_status(state)[:3], ('printing', 99, 99))
        state['virtual_sdcard']['progress'] = 0
        self.assertEqual(printer_face_status(state)[:3], ('heating', 144, 65))

    def test_percent_never_reaches_100_before_full_progress(self):
        for progress, percent in ((0, 0), (.426, 43), (.99, 99), (.995, 99), (.996, 99),
                                  (.999999, 99), (1.0, 100)):
            with self.subTest(progress=progress):
                self.assertEqual(print_percent(progress), percent)

    @unittest.skipUnless(hasattr(time, 'tzset'), 'requires local timezone overrides')
    def test_finish_caption_uses_local_calendar_days_and_clock_format(self):
        eastern = ZoneInfo('America/New_York')
        cases = (
            ((2026, 12, 3, 9), (2026, 12, 3, 13, 30), False, 'Ends around 1:30 PM'),
            ((2026, 12, 3, 9), (2026, 12, 3, 13, 30), True, 'Ends around 13:30'),
            ((2026, 12, 31, 23, 59), (2027, 1, 1, 0), False, 'Ends tomorrow around 12:00 AM'),
            ((2027, 1, 1, 0), (2027, 1, 1, 0), True, 'Ends around 00:00'),
            ((2028, 2, 28, 23), (2028, 3, 1, 1), False, 'Ends Wed around 1:00 AM'),
            ((2026, 12, 2, 11), (2026, 12, 4, 9, 30), False, 'Ends Fri around 9:30 AM'),
            ((2026, 12, 5, 0), (2026, 12, 11, 9, 30), True, 'Ends Fri around 09:30'),
            ((2026, 12, 4, 0), (2026, 12, 11, 9, 30), True, 'Ends Dec 11 around 09:30'),
            # Local tomorrow through the spring-forward transition is under 24 hours.
            ((2026, 3, 7, 23, 50), (2026, 3, 8, 23, 50), False, 'Ends tomorrow around 11:50 PM'),
            # A single local date is longer than 24 hours across fall-back.
            ((2026, 11, 1, 0, 5), (2026, 11, 1, 23, 55), False, 'Ends around 11:55 PM'),
        )
        self.addCleanup(time.tzset)
        self.enterContext(patch.dict(os.environ, TZ='America/New_York'))
        time.tzset()
        for now, finish, hour24, expected in cases:
            with self.subTest(now=now, finish=finish, hour24=hour24):
                wall = datetime(*now, tzinfo=eastern).timestamp()
                minute = int(datetime(*finish, tzinfo=eastern).timestamp()) // 60
                self.assertEqual(finish_caption(minute, wall, hour24=hour24), 'Time left · ' + expected)


if __name__ == '__main__':
    unittest.main()
