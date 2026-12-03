"""Opt-in LVGL timing. Wall timestamps share the evdev sampler's monotonic clock."""
import csv
import io
import logging
import os
from functools import wraps
from pathlib import Path
from time import monotonic_ns, thread_time_ns

SECOND = 1_000_000_000
MAX_BYTES = 768 * 1024
LOG = logging.getLogger("perfmon")


class Monitor:
    def __init__(self, lv, path, widget_event=None):
        self.lv = lv
        self.widget_event = widget_event
        self.codes = lv.EVENT_CODE
        self.cast_area = lv.ffi.cast
        self.file = path.open("wb")
        self.written = 0
        self.rows = []
        self.last_write = monotonic_ns()
        self.display = None
        self.rect = None
        self.frame_box = None
        self.start = self.cpu = self.flush_start = self.flush_ns = self.pixels = self.chunks = 0
        self.draw_start = self.draw_end = self.first_flush = self.last_flush = 0

    def emit(self, *row):
        if self.file is not None:
            self.rows.append(row)

    def write(self):
        stream = io.StringIO()
        csv.writer(stream, lineterminator="\n").writerows(self.rows)
        remaining = MAX_BYTES - self.written
        batch = stream.getvalue().encode()
        self.rows.clear()
        try:
            if len(batch) > remaining:
                end = batch.rfind(b"\n", 0, remaining) + 1
                self.file.write(batch[:end])
                LOG.warning("perf trace reached its %d-byte cap", MAX_BYTES)
                self.file.close()
                self.file = None
                return
            self.file.write(batch)
            self.file.flush()
            self.written += len(batch)
        except OSError:
            LOG.exception("perf output disabled")
            try:
                self.file.close()
            except OSError:
                pass
            self.file = None

    def attach(self, display):
        """Attach before the first refresh if the app uses a different display factory."""
        if display._pointer == self.display:
            return display
        if self.display is not None:
            raise ValueError("perfmon supports one display per app")
        self.display = display._pointer
        for name in ("REFR_START", "REFR_READY", "RENDER_START", "RENDER_READY",
                     "FLUSH_START", "FLUSH_FINISH"):
            code = getattr(self.codes, name)
            if self.widget_event is None:
                display.add_event_cb(self.on_event, code, None)
            else:
                self.widget_event(display, self.on_event, code)
        return display

    def on_event(self, event):
        if self.file is None:
            return
        now = monotonic_ns()
        code = event.get_code()
        codes = self.codes
        if code == codes.REFR_START.value:
            self.start, self.cpu = now, thread_time_ns()
            self.draw_start = self.draw_end = self.first_flush = self.last_flush = 0
            self.flush_ns = self.pixels = self.chunks = 0
            self.frame_box = None
        elif code == codes.RENDER_START.value:
            self.draw_start = now
        elif code == codes.RENDER_READY.value:
            self.draw_end = now
        elif code == codes.FLUSH_START.value:
            self.flush_start = now
            self.first_flush = self.first_flush or now
            self.chunks += 1
            param = event.get_param()
            self.rect = None
            if param != self.lv.ffi.NULL:
                area = self.cast_area("lv_area_t *", param)
                x1, y1, x2, y2 = self.rect = (area.x1, area.y1, area.x2, area.y2)
                self.pixels += (x2 - x1 + 1) * (y2 - y1 + 1)
                if self.frame_box is not None:
                    a, b, c, d = self.frame_box
                    self.frame_box = min(a, x1), min(b, y1), max(c, x2), max(d, y2)
                else:
                    self.frame_box = self.rect
        elif code == codes.FLUSH_FINISH.value and self.flush_start:
            self.flush_ns += now - self.flush_start
            self.last_flush = now
            self.emit("flush", self.flush_start, now, self.start, *(self.rect or ()))
        elif code == codes.REFR_READY.value and self.chunks:
            self.emit("frame", self.start, now, thread_time_ns() - self.cpu, self.flush_ns,
                      self.pixels, self.chunks, self.draw_start, self.draw_end,
                      self.first_flush, self.last_flush, *(self.frame_box or ()))

    def app_method(self, kind, method):
        @wraps(method)
        def timed(app, *args, **kwargs):
            start, cpu = monotonic_ns(), thread_time_ns()
            try:
                return method(app, *args, **kwargs)
            finally:
                end, cpu_ns = monotonic_ns(), thread_time_ns() - cpu
                payload = ()
                if kind == "render":
                    view = getattr(app, "view", None)
                    name = view[1] if view else ""
                    payload = name, getattr(app, "files_page", "") if name == "files" else ""
                self.emit(kind, start, end, cpu_ns, *payload)
        return timed

    def handler(self, original):
        @wraps(original)
        def timed(*args, **kwargs):
            start, cpu = monotonic_ns(), thread_time_ns()
            result = original(*args, **kwargs)
            end = monotonic_ns()
            self.emit("handler", start, end, thread_time_ns() - cpu, result)
            if self.file is not None and end - self.last_write >= SECOND:
                self.write()
                self.last_write = end
            return result
        return timed


def install(lv, app_class, widget_event=None):
    """Install before App() when explicitly enabled."""
    if os.environ.get("KOBRA_PERF") != "1":
        return None
    if getattr(app_class, "_perf_monitor", None) is not None:
        return app_class._perf_monitor

    path = Path(os.environ.get("KOBRA_PERF_PATH", "/tmp/kobra-perf/perf.csv")).resolve()
    if not path.is_relative_to("/tmp") or path.parent == Path("/tmp"):
        raise ValueError("KOBRA_PERF_PATH must be under /tmp/<directory>")
    path.parent.mkdir(parents=True, exist_ok=True)
    perf = Monitor(lv, path, widget_event)
    original_create = getattr(lv, "linux_fbdev_create", None)
    if original_create is not None:
        @wraps(original_create)
        def create(*args, **kwargs):
            return perf.attach(original_create(*args, **kwargs))

        lv.linux_fbdev_create = create
    lv.timer_handler = perf.handler(lv.timer_handler)
    for kind in ("render", "tick"):
        method = getattr(app_class, kind, None)
        if method is not None:
            setattr(app_class, kind, perf.app_method(kind, method))
    app_class._perf_monitor = perf
    return perf
