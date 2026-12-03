"""Run the staged L8 app with test-only readiness markers."""
import os
from pathlib import Path
import signal
import sys

from panel_fixture import read, write

sys.path.insert(0, str(Path.cwd()))
import main
import moon


if moon.BASE != 'http://127.0.0.1:7199':
    raise SystemExit('The panel test app requires the local write-blocking fixture')


class PanelApp(main.App):
    def keep_stock_paused(self):
        pass  # The normal supervisor already paused K3SysUi.

    def backlight(self, _):
        pass

    def refresh_hidden(self, now):
        super().refresh_hidden(now)
        if not getattr(self, '_bench_prebuilt', False):
            keys = (main.BROWSE_VIEWS['filament'], main.BROWSE_VIEWS['files'])
            if all(key in self.screens for key in keys):
                self._bench_prebuilt = True
                write(SESSION / 'app-state.json', {'prebuilt': True})

    def capture_idle_snapshot(self, now):
        super().capture_idle_snapshot(now)
        snapshots = self.snapshots
        if snapshots is None:
            return
        key = main.BROWSE_VIEWS['filament']
        entry = snapshots.entries.get(key)
        view = self.screens.get(key)
        clean = entry is not None and view is not None and snapshots.matches(entry, view, self.snapshot_stamp(view))
        if clean and entry.screen.last_parts is not None:
            observed = entry.screen.last_parts[0] or {}
            colors = (observed.get('mmu') or {}).get('gate_color') or ()
            request = read(SESSION / 'snapshot-request.json', {})
            token = request.get('token')
            if (colors and token is not None and token != getattr(self, '_observed_token', None)
                    and self.view == ('browse', request['origin']) and not self.parts_changed(view)
                    and colors[0].lower() == request['colour']):
                self._observed_token = token
                write(SESSION / 'snapshot-ack.json', dict(token=token, colour=colors[0]))

    def next_update(self, now):
        deadline = super().next_update(now)
        if self.snapshots_enabled and not self.touching():
            request = read(SESSION / 'snapshot-request.json', {})
            if (request and request['token'] != getattr(self, '_observed_token', None)
                    and self.view == ('browse', request['origin'])):
                return min(deadline, max(now + .15, self.last_touch + 2))
        return deadline

    def run(self):
        try:
            super().run()
        finally:
            snapshots = self.snapshots
            write(SESSION / 'app-counters.json', dict(snapshot_hits=snapshots.hits if snapshots is not None else 0,
                                                     captures=snapshots.captures if snapshots is not None else 0))


SESSION = Path(os.environ['ACE_BENCH_SESSION'])
signal.signal(signal.SIGTERM, main.stop_requested)
signal.signal(signal.SIGINT, main.stop_requested)
signal.signal(signal.SIGUSR1, lambda *_: None)  # App.run() handles the byte on its existing signal wake pipe.
Path('/tmp/design3d/app.pid').write_text(str(os.getpid()))
PanelApp().run()
