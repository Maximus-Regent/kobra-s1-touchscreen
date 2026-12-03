"""Export the catalog notification bridge against Moonclient's current candidate."""
import difflib
from pathlib import Path
import sys

track = Path(__file__).resolve().parent
original = Path(sys.argv[1]).read_text() if len(sys.argv) > 1 else (
    track.parent / 'moonclient/app/moon.py').read_text()
source = original


def replace(old, new):
    global source
    if source.count(old) != 1:
        raise ValueError(f'Expected one Moonclient anchor: {old!r}')
    source = source.replace(old, new)


replace('        self._refresh_work = set()\n', '        self._refresh_work = set()\n        self._file_events = []\n')
replace('    def _refresh_loop(self):',
        """    def _schedule_file_change(self, notice):
        with self._refresh:
            if len(self._file_events) >= 128:
                self._file_events.clear()
                self._refresh_work.add('files')
            elif 'files' not in self._refresh_work:
                self._file_events.append(notice)
            self._refresh.notify()

    def _refresh_loop(self):""")
replace('                if not self._refresh_work:\n', '                if not self._refresh_work and not self._file_events:\n')
replace('                work, self._refresh_work = self._refresh_work, set()\n',
        '                work, self._refresh_work = self._refresh_work, set()\n'
        '                events, self._file_events = self._file_events, []\n')
replace("""            if 'files' in work:
                self.refresh_files()
            elif self._view in FILE_VIEWS and time.monotonic() - self._last_local >= LOCAL_REFRESH:
                self._refresh_local_files()
""", """            if 'files' in work or any(not self.apply_file_change(notice) for notice in events):
                self.refresh_files()
                self._last_local = time.monotonic()
            else:
                if 'history' in work:
                    self.refresh_history()
                if self._view in FILE_VIEWS and time.monotonic() - self._last_local >= LOCAL_REFRESH:
                    self.refresh_local_files()
                    self._last_local = time.monotonic()
""")
replace("""                elif method == 'notify_history_changed' or (method == 'notify_filelist_changed' and
                        any((notice.get(key) or {}).get('root') == 'gcodes' for key in ('item', 'source_item'))):
                    self._schedule_refresh('files')
""", """                elif method == 'notify_history_changed':
                    self._schedule_refresh('history')
                elif method == 'notify_filelist_changed' and any(
                        (notice.get(key) or {}).get('root') == 'gcodes' for key in ('item', 'source_item')):
                    self._schedule_file_change(notice)
""")
compile(source, 'moon.py', 'exec')
diff = difflib.unified_diff(original.splitlines(keepends=True), source.splitlines(keepends=True),
                           fromfile='a/moon.py', tofile='b/moon.py')
(track / 'MOONCLIENT.diff').write_text(''.join(diff))
