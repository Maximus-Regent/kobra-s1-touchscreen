"""Exercise the UI's schedstat paths with synthetic proc contents."""
import errno
from pathlib import Path
import sys
import unittest
from unittest.mock import patch


sys.path.insert(0, str(Path(sys.argv.pop(1)).resolve()))
import rail_cadence as cadence


class SchedulerSources(unittest.TestCase):
    def sample(self, files):
        opened = {}

        def open_own(path, flags):
            self.assertTrue(path.startswith('/proc/self/'), path)
            if path not in files:
                raise FileNotFoundError(errno.ENOENT, 'fixture')
            fd = len(opened) + 3
            opened[fd] = files[path]
            return fd

        with (patch.object(cadence.threading, 'get_native_id', return_value=111),
              patch.object(cadence.os, 'getpid', return_value=111),
              patch.object(cadence.os, 'open', side_effect=open_own),
              patch.object(cadence.os, 'pread', side_effect=lambda fd, n, at: opened[fd][at:at+n]),
              patch.object(cadence.os, 'close')):
            counter = cadence.SchedulerSample()
            result = counter.source, counter.read(), counter.fd >= 0
            counter.close()
            return result

    def test_schedstat_uses_task_or_leader(self):
        for path in ('/proc/self/task/111/schedstat', '/proc/self/schedstat'):
            self.assertEqual(self.sample({path: b'1200 200 3\n'}), ('schedstat', (200, 3), True))

    def test_sched_wait_sum_is_a_ui_slide_counter(self):
        path = '/proc/self/task/111/sched'
        value = b'se.sum_exec_runtime : 33.000000\nse.statistics.wait_sum : 17.062113\n'
        self.assertEqual(self.sample({path: value}), ('sched:wait_sum', (17062113, None), False))
        self.assertEqual(self.sample({'/proc/self/task/111/schedstat': b'', path: value}),
                         ('sched:wait_sum', (17062113, None), False))

    def test_absent_counter_stays_unknown(self):
        self.assertEqual(self.sample({}), (None, None, False))
        self.assertEqual(self.sample({'/proc/self/task/111/sched': b'nr_switches : 2\n'}),
                         (None, None, False))


unittest.main()
