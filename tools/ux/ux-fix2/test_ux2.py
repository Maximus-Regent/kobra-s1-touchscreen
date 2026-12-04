"""Regression checks for runout telemetry and the guarded Resume dispatch."""
from threading import Event, Lock
from types import SimpleNamespace
from unittest import TestCase, main
from unittest.mock import Mock, patch

from moon import Command, Moon


def status(gate=1, filament='Loaded', spool=True, state='paused', reason='Filament runout on slot 2'):
    return {
        'online': True,
        'print_stats': {'state': state},
        'mmu': {'gate': gate, 'filament': filament, 'gate_status': [1, int(spool), 1, 0],
                'reason_for_pause': reason},
    }


class StopWorker(Exception):
    pass


class Runout(TestCase):
    def setUp(self):
        self.moon = Moon.__new__(Moon)
        self.moon.state = {}
        self.moon._initial_status_done = Event()
        self.moon._runout = self.moon._fed_runout = self.moon._unfed_runout = None
        self.moon.busy = {}
        self.moon._commands = {}
        self.moon._command_lock = Lock()
        self.moon.command_version = 0
        self.moon.notify = Mock()
        self.moon.live_notify = None

    def publish(self, **fields):
        self.moon._publish_state(status(**fields))
        return self.moon.runout_status(self.moon.state)

    def job(self, kind, **options):
        command = self.moon._commands[kind] = Command(0)
        q = SimpleNamespace(get=Mock(side_effect=[(kind, options, kind, command), StopWorker]))
        with patch('moon._lower_worker_priority'), patch('moon._req') as req:
            with self.assertRaises(StopWorker):
                self.moon._job_loop(q)
        return req

    def test_inserting_spool_is_not_loading(self):
        self.assertEqual(self.publish(spool=False), (True, 1, False))
        self.assertEqual(self.publish(spool=True), (True, 1, False))
        self.job('resume').assert_not_called()
        self.moon._filament = Mock()
        self.moon.busy['filament'] = 'Loading slot 2'
        self.job('filament', recovering=True, gate=1, tag='filament')
        self.assertEqual(self.moon.runout_status(self.moon.state), (True, 1, True))
        self.job('resume').assert_called_once_with('/printer/print/resume', 'POST', timeout=30)

    def test_unload_ack_does_not_unlock_on_stale_subscription(self):
        self.publish(gate=-1, filament='Unloaded')
        self.assertEqual(self.publish(), (True, 1, True))
        self.moon._filament = Mock()
        self.moon.busy['filament'] = 'Unloading'
        self.job('filament', recovering=True, gate=None, tag='filament')
        self.job('resume').assert_not_called()
        self.assertEqual(self.publish(gate=-1, filament='Unloaded'), (True, 1, False))
        self.assertEqual(self.publish(), (True, 1, True))

    def test_unnamed_runout_stays_on_its_original_slot(self):
        fields = {'reason': 'Filament runout'}
        self.assertEqual(self.publish(spool=False, **fields), (True, 1, False))
        self.assertEqual(self.publish(gate=-1, filament='Unloaded', **fields), (True, 1, False))
        self.assertEqual(self.publish(gate=0, **fields), (True, 1, False))
        self.assertEqual(self.publish(**fields), (True, 1, True))
        self.assertEqual(self.publish(state='printing'), (False, None, False))
        self.assertEqual(self.publish(spool=False), (True, 1, False))

    def test_filament_busy_remains_a_resume_guard(self):
        self.publish(gate=-1, filament='Unloaded')
        self.publish()
        self.moon.busy['filament'] = 'Loading slot 2'
        self.job('resume').assert_not_called()


if __name__ == '__main__':
    main()
