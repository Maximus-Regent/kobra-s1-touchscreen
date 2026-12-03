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
from rich_tints import TINT_RESERVE_KIB, loaded_colours, worker_reserve_kib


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

        budget.register_cache('rail', cost_kib=lambda: rail_count * 1500, shed=shed)
        budget.register_cache('other', cost_kib=lambda: 100, shed=other)
        self.assertEqual(budget.cache_costs_kib(), {'rail': 7500, 'other': 100})
        self.assertEqual(budget.shed_caches(SOFT_SHED), (True, 3000))
        self.assertEqual(budget.shed_caches(HARD_SHED), (False, 0))
        other.assert_called_with(HARD_SHED)
        available = True
        self.assertEqual(budget.shed_caches(LEAN_SHED), (True, 4500))
        budget.unregister_cache('rail')
        self.assertEqual(budget.cache_costs_kib(), {'other': 100})
        with self.assertRaises(ValueError):
            budget.register_cache('other', cost_kib=lambda: 0, shed=other)

    def test_trim_requests_do_not_move_a_pending_trim(self):
        timer, trim = Mock(), Mock()
        app = SimpleNamespace(touching=Mock(return_value=True), modal_open=lambda: False, last_touch=0)
        busy = Mock(return_value=False)
        with patch('ctypes.CDLL', return_value=SimpleNamespace(malloc_trim=trim)), \
                patch('os.confstr', return_value=None), patch('heap_trim.time.monotonic', return_value=40):
            manager = HeapTrim()
            manager.start(SimpleNamespace(timer_create=lambda *_: timer), app, busy=busy)
            manager.request(after_shed=True)
            manager._when_idle(timer)
            trim.assert_not_called()
            app.touching.return_value = False
            manager._when_idle(timer)
            trim.assert_called_once_with(0)

            manager.request()
            manager.request(after_shed=True)
            timer.reset.assert_called_once()
            timer.resume.assert_called_once()
            busy.return_value = True
            manager._when_idle(timer)
            trim.assert_called_once()
            busy.return_value = False
            manager._when_idle(timer)
            self.assertEqual(trim.call_count, 2)

            manager.warmup_done()
            manager._when_idle(timer)
            manager.warmup_done()
            self.assertEqual(trim.call_count, 3)
            self.assertEqual(timer.resume.call_count, 2)

    def test_tint_reserve_and_colours(self):
        current = SimpleNamespace(width=336, height=428)
        larger = SimpleNamespace(width=512, height=480)
        self.assertEqual(worker_reserve_kib(current), TINT_RESERVE_KIB)
        self.assertEqual(worker_reserve_kib(larger), TINT_RESERVE_KIB + 1195)
        mmu = {'gate_color': ['#E53935FF', 'e53935', '090909', '#123', 'ffba08'],
               'gate_status': [1, 2, 1, 1, 1]}
        self.assertEqual(loaded_colours(mmu), ('e53935',))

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
