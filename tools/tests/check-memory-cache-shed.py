#!/usr/bin/env python3
"""Regression checks for cache shedding and idle allocator trimming."""
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch


sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'app'))
from heap_trim import HeapTrim
import kms_display
import memory_budget
from memory_budget import HARD_SHED, LEAN_SHED, SOFT_SHED, MemoryBudget


class CacheShedTest(unittest.TestCase):
    def test_reclaim_and_retry_borrowed_cache(self):
        budget = MemoryBudget(lambda: False)
        rail_count, available = 5, False
        other = Mock(return_value=True)

        def shed(level):
            nonlocal rail_count
            if level == SOFT_SHED:
                rail_count = 3
                return True
            if available:
                rail_count = 0
                return True
            return False

        budget.register_cache('rail', order=40, cost_kib=lambda: rail_count * 1500, shed=shed)
        budget.register_cache('other', order=10, cost_kib=lambda: 100, shed=other)
        self.assertEqual(budget.cache_costs_kib(), {'rail': 7500, 'other': 100})
        self.assertEqual(budget.shed_caches(SOFT_SHED), (True, 3000))
        self.assertEqual(budget.shed_caches(HARD_SHED), (False, 0))
        other.assert_called_with(HARD_SHED)
        available = True
        self.assertEqual(budget.shed_caches(LEAN_SHED), (True, 4500))
        budget.unregister_cache('rail')
        budget.unregister_cache('rail')
        self.assertEqual(budget.cache_costs_kib(), {'other': 100})
        with self.assertRaises(ValueError):
            budget.register_cache('other', order=10, cost_kib=lambda: 0, shed=other)

    def test_callback_failures_are_isolated_and_logged_once_in_priority_order(self):
        budget = MemoryBudget(lambda: False)
        calls = []

        def fail(name):
            calls.append(name)
            raise RuntimeError(name)

        budget.register_cache('later', order=40, cost_kib=lambda: 100, shed=lambda _: calls.append('later'))
        budget.register_cache('bad shed', order=20, cost_kib=lambda: 100, shed=lambda _: fail('shed'))
        budget.register_cache('bad cost', order=10, cost_kib=lambda: fail('cost'), shed=lambda _: None)
        with self.assertLogs('ui.memory', level='ERROR') as recorded:
            self.assertEqual(budget.shed_caches(SOFT_SHED), (True, 0))
            self.assertEqual(budget.shed_caches(SOFT_SHED), (True, 0))
        self.assertEqual(calls, ['cost', 'shed', 'later'] * 2)
        self.assertEqual(len(recorded.output), 2)

    def test_distinct_errors_log_tracebacks_and_quarantine_bounds_calls(self):
        budget = MemoryBudget(lambda: False)
        broken = Mock(side_effect=[RuntimeError('one'), KeyError('two'), KeyError('two')])
        other = Mock(return_value=True)
        budget.register_cache('broken', order=10, cost_kib=lambda: 1, shed=broken)
        budget.register_cache('other', order=20, cost_kib=lambda: 1, shed=other)
        with self.assertLogs('ui.memory', level='ERROR') as recorded:
            for _ in range(6):
                self.assertEqual(budget.shed_caches(SOFT_SHED), (True, 0))
        self.assertEqual(broken.call_count, memory_budget.SHED_FAILURE_LIMIT)
        self.assertEqual(other.call_count, 6)
        self.assertEqual(len(recorded.records), 3)
        self.assertIs(recorded.records[0].exc_info[0], RuntimeError)
        self.assertIs(recorded.records[1].exc_info[0], KeyError)
        self.assertIn('Quarantined', recorded.records[2].getMessage())
        budget.unregister_cache('broken')
        budget.register_cache('broken', order=10, cost_kib=lambda: 1, shed=lambda _: False)
        self.assertEqual(budget.shed_caches(SOFT_SHED), (False, 0))

    def test_trim_requests_do_not_move_a_pending_trim(self):
        timer, trim = Mock(), Mock()
        create_timer = Mock(return_value=timer)
        app = SimpleNamespace(touching=Mock(return_value=False), modal_open=Mock(return_value=False), last_touch=0)
        busy = Mock(return_value=False)
        with patch('ctypes.CDLL', return_value=SimpleNamespace(malloc_trim=trim)), \
                patch('os.confstr', return_value=None), patch('heap_trim.time.monotonic', return_value=40) as clock, \
                patch('idle_work.monotonic', clock):
            manager = HeapTrim()
            manager.start(SimpleNamespace(timer_create=create_timer), app, busy=busy)
            fire = create_timer.call_args.args[0]
            timer.set_period.assert_called_once_with(2000)
            clock.return_value = 42
            fire(timer)
            trim.assert_called_once_with(0)

            manager.request()
            timer.set_period.assert_called_with(30_000)
            clock.return_value = 43
            timer.reset.reset_mock()
            manager.request()
            manager.schedule(False)
            timer.reset.assert_not_called()

            manager.request(after_shed=True)
            timer.set_period.assert_called_with(1000)
            timer.reset.assert_called_once()
            clock.return_value = 44
            app.modal_open.return_value = True
            fire(timer)
            trim.assert_called_once()
            self.assertIsNone(manager.timer.at)

            app.modal_open.return_value = False
            app.last_touch = 46
            clock.return_value = 47
            manager.schedule(False)
            timer.set_period.assert_called_with(1000)
            clock.return_value = 48
            busy.return_value = True
            fire(timer)
            trim.assert_called_once()
            timer.set_period.assert_called_with(2000)
            clock.return_value = 50
            busy.return_value = False
            fire(timer)
            self.assertEqual(trim.call_count, 2)

            manager.warmup_done()
            timer.set_period.assert_called_with(2000)
            clock.return_value = 52
            fire(timer)
            manager.warmup_done()
            self.assertEqual(trim.call_count, 3)
            self.assertFalse(manager.pending)

    def test_memavailable_reuses_fd_and_observes_changes(self):
        with tempfile.TemporaryFile() as source, patch.object(kms_display, '_MEMINFO_FD', source.fileno()):
            data = b'MemTotal: 200000 kB\nMemFree: 30000 kB\nMemAvailable: 94000 kB\n'
            os.pwrite(source.fileno(), data, 0)
            self.assertEqual(kms_display.available_kib(), 94000)
            os.pwrite(source.fileno(), data.replace(b'94000', b'80000'), 0)
            self.assertEqual(kms_display.available_kib(), 80000)
            # The positioned reads leave other callers' offsets alone.
            self.assertEqual(source.tell(), 0)
        with patch.object(kms_display.os, 'pread', return_value=b'MemAvailable: 7'), \
                patch.object(kms_display, '_MEMINFO_FD', 3), \
                patch.object(kms_display, 'memory_fields', return_value={'MemAvailable': 70000}):
            self.assertEqual(kms_display.available_kib(), 70000)

    def test_psi_absence_and_live_some_avg10(self):
        with patch.object(memory_budget, '_PSI_FD', None), patch.object(memory_budget.os, 'pread') as read:
            self.assertIsNone(memory_budget.psi_avg10())
            self.assertIsNone(memory_budget.psi_avg10())
            read.assert_not_called()
        with tempfile.TemporaryFile() as source, patch.object(memory_budget, '_PSI_FD', source.fileno()):
            data = b'some avg10=2.73 avg60=0.00 avg300=0.00 total=318\nfull avg10=0.00 total=0\n'
            os.pwrite(source.fileno(), data, 0)
            self.assertEqual(memory_budget.psi_avg10(), 2.73)
            os.pwrite(source.fileno(), data.replace(b'2.73', b'0.14'), 0)
            self.assertEqual(memory_budget.psi_avg10(), .14)


if __name__ == '__main__':
    unittest.main()
