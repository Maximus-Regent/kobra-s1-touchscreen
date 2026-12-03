"""Panel benchmark. Run only with the panel lock and the fake Moonraker."""
import json
import logging
import os
import signal
import sys
import time
from pathlib import Path

if os.environ.get('KOBRA_MOONRAKER') != 'http://127.0.0.1:7199':
    raise SystemExit('Use the fake Moonraker on :7199')

# Keep the production app's shared log and PID files out of the benchmark.
SESSION = Path(os.environ['KOBRA_BENCH_RUN'])
Path(os.environ['KOBRA_APP_PID_PATH']).write_text(str(os.getpid()))
sys.path.insert(0, str(Path.cwd()))
from logging.handlers import RotatingFileHandler
logging.handlers.RotatingFileHandler = lambda path, **kw: RotatingFileHandler(SESSION / 'app.log', **kw)
import main
import moon

signal.signal(signal.SIGTERM, main.stop_requested)
Path('/proc/self/oom_score_adj').write_text('250')

if moon.BASE != os.environ['KOBRA_MOONRAKER']:
    raise SystemExit('App did not use the fake Moonraker')

lv = main.lv


def emit(event, **fields):
    print(json.dumps(dict(event=event, t=time.monotonic(), **fields)), flush=True)


class MeasuredApp(main.App):
    def __init__(self):
        self.area = [800, 480, -1, -1]
        self.invalidations = 0
        self.pixels = 0
        self.change = 0
        self.refresh_started = 0
        self.probing = False
        super().__init__()
        for code, fn in ((lv.EVENT_CODE.INVALIDATE_AREA, self.invalidation),
                         (lv.EVENT_CODE.REFR_START, self.refresh_start),
                         (lv.EVENT_CODE.RENDER_START, self.render_start),
                         (lv.EVENT_CODE.FLUSH_START, self.flush_start),
                         (lv.EVENT_CODE.FLUSH_FINISH, self.flush_finish)):
            self.disp.add_event_cb(fn, code, None)
        self.probing = True
        self._panel_timer = lv.timer_create(self.panel_requests, 60, None)

    def panel_requests(self, _):
        if (SESSION / 'force-dim').exists():
            self.tick()
        if (SESSION / 'observe').exists():
            self.observe()

    def keep_stock_paused(self):
        # The deployed supervisor already paused K3SysUi before the test.
        pass

    def invalidation(self, _):
        self.invalidations += 1

    def refresh_start(self, _):
        self.pixels = 0
        self.area[:] = [800, 480, -1, -1]

    def flush_start(self, event):
        param = event.get_param()
        if param == lv.ffi.NULL:
            return
        a = lv.ffi.cast('lv_area_t *', param)
        self.pixels += (a.x2 - a.x1 + 1) * (a.y2 - a.y1 + 1)
        self.area[0] = min(self.area[0], a.x1)
        self.area[1] = min(self.area[1], a.y1)
        self.area[2] = max(self.area[2], a.x2)
        self.area[3] = max(self.area[3], a.y2)

    def render_start(self, event):
        self.refresh_started = time.monotonic()

    def flush_finish(self, event):
        if self.disp.flush_is_last() and self.change:
            emit('framebuffer', change=self.change, view=self.view, area=self.area,
                 pixels=self.pixels, draw_ms=round(1000 * (time.monotonic() - self.refresh_started), TimeDigits))
            self.change = 0

    def render(self, *args, **kwargs):
        old = self.view
        t = time.monotonic()
        cpu = time.thread_time()
        cached = getattr(self, 'screens', ())
        roots_before = len(cached)
        scr_before = self.scr
        super().render(*args, **kwargs)
        self.change = t
        emit('render', change=t, old=old, view=self.view, wall_ms=round(1000 * (time.monotonic() - t), TimeDigits),
             cpu_ms=round(1000 * (time.thread_time() - cpu), TimeDigits),
             subtab=self.ctl_tab, page=self.files_page, slot=self.sel_slot,
             new_root=(len(cached) > roots_before if hasattr(self, 'screens') else scr_before is not self.scr))

    def tick(self):
        t = time.monotonic()
        cpu = time.thread_time()
        dim_request = SESSION / 'force-dim'
        if dim_request.exists():
            dim_request.unlink()
            self.last_touch = t - main.DIM_AFTER - 1
        prev_invalidations = self.invalidations
        changed = self.change
        super().tick()
        if self.probing:
            status = self.moon.state
            emit('tick', view=self.view, state=(status.get('print_stats') or {}).get('state'),
                 online=status.get('online'), webhooks=(status.get('webhooks') or {}).get('state'),
                 cpu_ms=round(1000 * (time.thread_time() - cpu), TimeDigits))
            if changed == self.change and self.invalidations != prev_invalidations:
                self.change = t
                emit('update', change=t, view=self.view, wall_ms=round(1000 * (time.monotonic() - t), TimeDigits),
                     cpu_ms=round(1000 * (time.thread_time() - cpu), TimeDigits))
            if (SESSION / 'observe').exists():
                self.observe()

    @staticmethod
    def labels(obj):
        if obj.has_flag(lv.OBJ_FLAG.HIDDEN):
            return
        if isinstance(obj, lv.label):
            yield obj.get_text()
        for i in range(obj.get_child_count()):
            yield from MeasuredApp.labels(obj.get_child(i))

    def observe(self):
        request = SESSION / 'observe'
        token = request.read_text()
        pipeline = self.display_pipeline
        if token.startswith('capture:'):
            lv.refr_now(self.disp)
        pipeline.present()
        scanout = pipeline.scanout
        device = scanout._device
        fb_id = device.read_crtc(device.original.crtc_id).buffer_id
        owned = {page.fb_id for page, _ in scanout._pages}
        owned.update(page.fb_id for page in getattr(scanout, '_snapshots', ()))
        if fb_id not in owned:
            raise RuntimeError(f'Incorrect scanned-out framebuffer {fb_id}: {owned}')
        with open('/proc/self/status') as f:
            rss = int(next(line for line in f if line.startswith('VmRSS:')).split()[1])
        result = dict(kms_framebuffer=fb_id, token=token, view=self.view, labels=list(self.labels(self.scr)) + list(self.labels(lv.layer_top())),
                      overlay=bool(self.overlay), dimmed=self.dimmed, finger=self.finger,
                      page=self.files_page, slot=self.sel_slot, ctl_tab=self.ctl_tab, light=self.moon.light,
                      rss_kib=rss, roots=len(getattr(self, 'screens', ())), objects=len(lv._objects))
        temporary = SESSION / 'screen.next'
        temporary.write_text(json.dumps(result))
        request.unlink()
        temporary.replace(SESSION / 'screen.json')

    def refresh_visible(self):
        if self.current.key == ('browse', 'settings') and (SESSION / 'break-settings').exists():
            (SESSION / 'break-settings').unlink()
            raise ValueError('injected settings refresh failure')
        return super().refresh_visible()

    def reboot(self, force=False):
        raise AssertionError('Reboot is disabled during the benchmark')

    def delete_file(self, path):
        raise AssertionError('File deletion is disabled during the benchmark')

    def to_stock(self, force=False):
        raise AssertionError('Stock screen restart is disabled during the benchmark')


TimeDigits = 2
app = MeasuredApp()
(SESSION / 'app.ready').touch()
app.run()
