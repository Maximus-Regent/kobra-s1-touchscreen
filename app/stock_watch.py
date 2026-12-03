"""Keep a retained stock UI paused without scanning procfs on the render thread."""

import logging
import os
from pathlib import Path
import signal
import threading
import time

from stock_ui import PROC, proc_stat, process_list


log = logging.getLogger('ui')


class StockWatch(threading.Thread):
    def __init__(self, app_dir, paused):
        super().__init__(name='stock-watch', daemon=True)
        self.app_dir = Path(app_dir)
        self.paused = paused
        self.stopped = threading.Event()
        self.pid = None
        self.scan_at = 0.

    def retired(self):
        if os.environ.get('KOBRA_RETIRE_STOCK_UI') == '0' or (self.app_dir / '.keep-stock-ui').exists():
            return False
        marker = Path(os.environ.get('KOBRA_UI_RUNTIME') or '/tmp') / 'kobra-ui.wifi-boot'
        try:
            boot_id = (PROC / 'sys/kernel/random/boot_id').read_text().strip()
            return bool(boot_id) and marker.read_text().strip() == boot_id
        except OSError:
            return False

    @staticmethod
    def find():
        for process in process_list():
            try:
                if (process / 'comm').read_text().strip() == 'K3SysUi':
                    if proc_stat(int(process.name))[0] not in ('Z', 'X'):
                        return int(process.name)
            except (OSError, IndexError, ValueError):
                continue
        return None

    def check(self, pid):
        comm = PROC / str(pid) / 'comm'
        try:
            state, _, start = proc_stat(pid)
            if state in ('X', 'Z') or comm.read_text().strip() != 'K3SysUi':
                return False
            if state != 'T':
                if proc_stat(pid)[2] != start:
                    return False
                os.kill(pid, signal.SIGSTOP)
                log.info('re-paused K3SysUi %d', pid)
                self.paused()
            return True
        except (OSError, IndexError, ValueError):
            return False

    def poll(self, now):
        if self.pid is not None:
            if self.check(self.pid):
                return True
            self.pid = None
            self.scan_at = 0.
        if now >= self.scan_at:
            self.scan_at = now + 30
            self.pid = self.find()
            if self.pid is not None:
                self.check(self.pid)
            elif self.retired():
                # The marker is written before termination. Exit only after a
                # scan confirms there is no retained process for this boot.
                return False
        return True

    def run(self):
        try:
            os.setpriority(os.PRIO_PROCESS, 0, 19)
        except OSError:
            log.exception('Could not lower stock watchdog priority')
        while not self.stopped.is_set() and self.poll(time.monotonic()):
            self.stopped.wait(5)
