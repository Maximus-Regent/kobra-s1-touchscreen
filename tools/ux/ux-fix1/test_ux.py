"""Host-only regression tests. App imports are local and transports are mocked."""

import os
from pathlib import Path
import sys
from threading import Lock
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).parent / 'work' / 'app'))
os.environ['KOBRA_LVGL_STOCK'] = '1'
os.environ['KOBRA_MOONRAKER'] = 'http://127.0.0.1:9'

from filament_color import delta_e_2000
from main import App, error_copy, slot_match
from moon import Moon, MoonError, _subscription, filament_allowed, paused_runout


def runout_state(state='paused', reason='Filament runout on slot 2'):
    return {'online': True, 'extruder': {'target': 220}, 'print_stats': {'state': state},
            'mmu': {'reason_for_pause': reason, 'gate': 1, 'gate_status': [1, 1, 1, 0]}}


class FilamentRecoveryTest(unittest.TestCase):
    def test_gate_requires_pause_reason_correct_slot_and_filament(self):
        status = runout_state()
        self.assertEqual(paused_runout(status), (True, 1))
        self.assertTrue(filament_allowed(status, 1))
        self.assertTrue(filament_allowed(status, None))
        self.assertFalse(filament_allowed(status, 0))
        status['mmu']['gate'] = 0
        self.assertFalse(filament_allowed(status, None))
        status['mmu']['gate_status'][1] = 0
        self.assertFalse(filament_allowed(status, 1))
        for state in (runout_state('printing'), runout_state(reason='Paused from the screen'),
                      runout_state(reason='Filament runout on slot 5'), {}):
            for gate in (1, None):
                self.assertFalse(filament_allowed(state, gate))

    def test_pause_fields_are_available_on_filament(self):
        status = runout_state(reason='')
        status['print_stats']['message'] = 'Filament ran out on slot 2'
        fields = _subscription('filament', status)
        self.assertIn('message', fields['print_stats'])
        self.assertIn('reason_for_pause', fields['mmu'])
        self.assertTrue(filament_allowed(status, 1))

    def test_app_uses_existing_helper_and_refuses_during_print(self):
        app = App.__new__(App)
        app.moon = SimpleNamespace(state=runout_state('printing'), busy={}, send=Mock())
        app.update_priority, app.render = Mock(), Mock()
        app.st, app.heater = lambda: app.moon.state, lambda _: (120, 0)
        app.pending, app.heat_progress = None, {}
        app.targets = {}
        for gate in (1, None):
            app.filament_op(gate)
        app.moon.send.assert_not_called()
        app.moon.state = runout_state()
        app.filament_op(0)
        app.moon.send.assert_not_called()
        app.filament_op(1)
        app.moon.send.assert_called_once_with('filament', gate=1, cool=False, recovering=True, tag='filament',
                                             what='Loading slot 2', done='Slot 2 loaded')

    def test_resume_cannot_race_pending_load(self):
        app = App.__new__(App)
        app.st = runout_state
        app.moon = SimpleNamespace(busy={'filament': 'Loading slot 2'}, send=Mock())
        app.pending = None
        app.act('resume')
        app.moon.send.assert_not_called()

    def test_worker_rechecks_before_any_gcode(self):
        worker = Moon.__new__(Moon)
        worker._ace_motion_lock = Lock()
        worker._gcode = Mock()
        worker._query = Mock(return_value=runout_state('printing'))
        with self.assertRaisesRegex(MoonError, 'locked'):
            worker._filament(1, True, True)
        with self.assertRaisesRegex(MoonError, 'locked'):
            worker._filament(None, True, True)
        worker._gcode.assert_not_called()
        worker._query.side_effect = [runout_state(), {'mmu': {'gate': 1, 'filament': 'Loaded'}}]
        worker._filament(1, False, True)
        worker._gcode.assert_called_once_with('MMU_LOAD GATE=1', timeout=420)
        worker._gcode.reset_mock()
        worker._query.side_effect = [runout_state(), {'mmu': {'gate': -1, 'filament': 'Unloaded'}}]
        worker._filament(None, False, True)
        worker._gcode.assert_called_once_with('MMU_UNLOAD', timeout=420)


class MatchingTest(unittest.TestCase):
    def test_match_states(self):
        orange = {'ok': True, 'mat': 'PLA', 'c': 0xEF9022}
        self.assertEqual(slot_match('PLA', 0xEF9022, orange), 'match')
        self.assertEqual(slot_match('PLA+', 0xED9227, orange), 'match')
        self.assertEqual(slot_match('PLA', 0x888888, orange), 'different_color')
        self.assertEqual(slot_match('PETG', 0xEF9022, orange), 'mismatch')
        self.assertEqual(slot_match('PLA', None, orange), 'unknown_color')
        self.assertEqual(slot_match('PLA', 0xEF9022, dict(orange, color_missing=True)), 'unknown_color')
        self.assertEqual(slot_match('', 0xEF9022, orange), 'unknown_material')
        self.assertEqual(slot_match('PLA', 0xEF9022, dict(orange, ok=False)), 'empty')

    def test_ciede2000_reference_pairs(self):
        pairs = [((50, 2.6772, -79.7751), (50, 0, -82.7485), 2.0425),
                 ((50, 0, 0), (50, -1, 2), 2.3669),
                 ((50, 2.49, -.001), (50, -2.49, .0011), 7.2195)]
        for first, second, expected in pairs:
            for a, b in ((first, second), (second, first)):
                self.assertAlmostEqual(delta_e_2000(a, b), expected, places=4)


class ErrorCopyTest(unittest.TestCase):
    def test_jog_and_print_errors_have_context_specific_guidance(self):
        raw = '!! Move out of range: 260.000 150.000 10.000 [0.000]'
        title, guidance = error_copy(raw, '', '', jog=True)
        self.assertIn('limits', title)
        self.assertIn('smaller step', guidance)
        self.assertNotIn('!!', title + guidance)
        self.assertIn('slicer', error_copy(raw, '', '')[1])

    def test_common_errors(self):
        for raw, word in [('!! Must home axis first', 'Home all'), ('!! Extrude below minimum temp', 'temperature'),
                          ('No trigger on x after full movement', 'blocking'), ('Heater heater_bed not heating at expected rate', 'bed heater'),
                          ('MCU shutdown: ADC out of range', 'sensor'), ('ACE request timed out', 'ACE connection'),
                          ('Device chamber_light not found', 'chamber light'), ('the printer is busy', 'current job'),
                          ('the filament didn’t reach the toolhead', 'feeds into the ACE')]:
            with self.subTest(raw=raw):
                self.assertIn(word, error_copy(raw, '', '')[1])


if __name__ == '__main__':
    unittest.main(verbosity=2)
