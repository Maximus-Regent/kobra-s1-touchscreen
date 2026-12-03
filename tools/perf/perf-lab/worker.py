"""Run one interaction in a fresh host LVGL process."""
import argparse
import cProfile
import ctypes
import gc
import importlib
import json
import logging.handlers
import os
from pathlib import Path
import pstats
import socket
import sys
import threading
import time
import tracemalloc
from types import SimpleNamespace

from fixture import EPOCH, NAMES, Replay

LAB = Path(__file__).resolve().parent
DESIGN = LAB.parents[1] / "design"
WIDTH, HEIGHT, PIXEL_BYTES = 800, 480, 4
sys.path.insert(0, str(LAB.parent / "bench"))
from scenarios import RAIL, TARGETS  # noqa: E402


class EndWindow(BaseException):
    pass


class Clock:
    def __init__(self):
        self.ms = 0
        self.deadline = 0
        self.wakeups = 0

    def time(self):
        return EPOCH + self.ms / 1000

    def monotonic(self):
        # App.run truncates elapsed milliseconds. A slight positive bias
        # prevents binary-float subtraction from losing a whole LVGL tick.
        return 2048 + self.ms * .001000001

    def sleep(self, seconds):
        if self.ms >= self.deadline:
            raise EndWindow
        self.ms = min(self.deadline, self.ms + max(1, round(seconds * 1000)))
        self.wakeups += 1

    def __getattr__(self, attr):
        return getattr(time, attr)


def noop(*args, **kwargs):
    pass


def offline(*args, **kwargs):
    raise RuntimeError("perf-lab worker cannot connect to sockets")


class Host:
    def __init__(self, args):
        self.args = args
        self.clock = Clock()
        self.fake = Replay()
        self.flushes = 0
        self.flush_rectangles = []
        self.point = (0, 0)
        self.down = False
        self.pointer_down = False

    def boot(self):
        args = self.args
        socket.socket.connect = socket.socket.connect_ex = offline
        os.environ.update(TZ="UTC", KOBRA_MOONRAKER="http://127.0.0.1:7199",
                          KOBRA_DIM_AFTER="900", KOBRA_CACHE=str(args.root / "cache"))
        sys.path[:0] = [str(args.host / "pylv"), str(args.app)]
        os.chdir(args.app)
        lv = self.lv = importlib.import_module("lvgl")
        ffi, c = lv.ffi, lv._lvgl
        def flush(display, area, pixels):
            self.flushes += 1
            c.lv_display_flush_ready(display)

        def trace_flush(display, area, pixels):
            self.flush_rectangles.append((area.x1, area.y1, area.x2, area.y2))
            flush(display, area, pixels)

        flush_cb = ffi.callback("void (*)(lv_display_t*, lv_area_t*, uint8_t*)",
                                trace_flush if args.mode == "geometry" else flush)

        @ffi.callback("void (*)(lv_indev_t*, lv_indev_data_t*)")
        def read(indev, data):
            data.point.x, data.point.y = self.point
            data.state = int(self.down)

        def display():
            d = lv.display_create(WIDTH, HEIGHT)
            c.lv_display_set_color_format(d._pointer, 0x11)
            buf_bytes = WIDTH * PIXEL_BYTES * args.buffer_rows
            self.buffers = [ffi.new("uint8_t[]", buf_bytes) for _ in range(args.buffer_count)]
            second = self.buffers[1] if args.buffer_count == 2 else None
            mode = getattr(lv.DISPLAY_RENDER_MODE, args.render_mode.upper())
            d.set_buffers(self.buffers[0], second, buf_bytes, mode)
            d.set_flush_cb(flush_cb)
            return d

        def pointer(*args):
            i = lv.indev_create()
            i.set_type(lv.INDEV_TYPE.POINTER)
            i.set_read_cb(read)
            return i

        self.pointer = pointer
        lv.linux_fbdev_create = display
        lv.linux_fbdev_set_file = lv.display.set_rotation = noop
        lv.evdev_create = pointer
        lv.evdev_grab_device = lv.evdev_set_calibration = noop

        moon = self.moon = importlib.import_module("moon")
        moon.GCODES = str(args.root / "gcodes")
        moon.CACHE = str(args.root / "cache")
        moon._req = self.fake.request
        moon.time = self.clock
        # Preserve Moon's real cache, queue, refresh and metadata code. Service
        # workers at explicit fixture boundaries in place of OS scheduling.
        moon.threading = SimpleNamespace(Thread=lambda *a, **k: SimpleNamespace(start=noop),
                                         Event=threading.Event)
        if hasattr(moon, "_lower_worker_priority"):
            moon._lower_worker_priority = noop

        handler = logging.handlers.RotatingFileHandler
        logging.handlers.RotatingFileHandler = lambda path, *a, **k: handler(args.root / "app.log", *a, **k)
        try:
            m = self.main = importlib.import_module("main")
        finally:
            logging.handlers.RotatingFileHandler = handler
        app_prefix = str(args.app) + os.sep
        for module in tuple(sys.modules.values()):
            source = getattr(module, "__file__", None)
            if source and source.startswith(app_prefix) and getattr(module, "time", None) is time:
                # Motion and other app modules share the same replay clock.
                module.time = self.clock
        if not (args.app / "fonts").is_dir():
            create_font = lv.tiny_ttf_create_file

            def host_font(path, *a, **k):
                source = Path(path)
                if source.parent.name == "fonts" and not source.is_file():
                    path = str(DESIGN / "assets/src-fonts" / source.name)
                return create_font(path, *a, **k)

            lv.tiny_ttf_create_file = host_font
        if hasattr(m, "ICONS"):
            m.ICONS = str(DESIGN / "assets/src-fonts/MaterialIcons-Regular.ttf")
        if hasattr(m, "CJK"):
            m.CJK = str(args.host / "NotoSansHans-Medium.otf")
        for name in ("backlight", "keep_stock_paused", "reboot", "to_stock"):
            setattr(m.App, name, noop)
        m.App.reset_touch_axes = staticmethod(noop)
        self.adapt_input()
        self.app = m.App()
        self.publish_status()
        client = self.app.moon
        client.net = {"ip": "192.0.2.1", "ssid": "perf-lab", "signal": -48}
        client._poll_light()
        client.refresh_files()
        for file in client.files:
            path = file["path"]
            if hasattr(client, "_meta_ready"):
                meta = moon._meta_moonraker(path, client._meta_ready.wait)
            else:
                meta = moon._meta_moonraker(path)
            meta["_mod"] = file["modified"]
            client._meta[path] = meta
            client.meta_ver += 1
        self.drive(650)

    def adapt_input(self):
        m = self.main
        self.app_advances_lvgl = "tick_inc" in m.App.run.__code__.co_names
        if hasattr(m, "WakePipe"):
            host = self

            class VirtualWakePipe:
                fd = 43
                write_fd = 44
                notified = False
                pointer_down = False

                def notify(self):
                    self.notified = True

                def drain(self):
                    self.notified = False

                def wait(self, pointer_fd, drm_fd, delay_ms):
                    ready = []
                    if pointer_fd is not None and self.pointer_down != host.down:
                        self.pointer_down = host.down
                        ready.append(pointer_fd)
                    if self.notified:
                        ready.append(self.fd)
                    if ready:
                        host.clock.wakeups += 1
                        return ready
                    if delay_ms == 0xffffffff:
                        delay_ms = host.clock.deadline - host.clock.ms
                    host.select_wait([], [], [], delay_ms / 1000)
                    return []

            m.WakePipe = VirtualWakePipe
            m.App.evdev_fd = lambda app, path: 42
            if hasattr(m, "signal"):
                m.signal = SimpleNamespace(**(vars(m.signal) | {"set_wakeup_fd": lambda *a, **k: -1}))
        if hasattr(m, "DisplayPipeline"):
            def no_drm(*args, **kwargs):
                raise OSError("headless LVGL fixture")
            m.DisplayPipeline = no_drm
        if hasattr(m, "QueuedPointer"):
            # The fd-driven loop waits in select rather than time.sleep.
            # Use the same LVGL pointer and virtualize its select deadline.
            def queued(lv, display, w, h, wake):
                indev = self.pointer()
                indev.set_display(display)
                indev.set_mode(lv.INDEV_MODE.EVENT)
                return SimpleNamespace(indev=indev, fd=42, error=None, close=noop,
                                       reports=SimpleNamespace(queue=()))

            self.main.QueuedPointer = queued
            self.main.select = SimpleNamespace(select=self.select_wait)

    def select_wait(self, reads, writes, errors, timeout):
        if 42 in reads and self.pointer_down != self.down:
            self.pointer_down = self.down
            self.clock.wakeups += 1
            return [42], [], []
        self.clock.sleep(timeout if timeout is not None else .05)
        # Baseline fbdev installs a clock in C. The synthetic display uses
        # tick_inc, so advance it explicitly for event-driven app loops.
        if not self.app_advances_lvgl:
            self.lv.tick_inc(self.clock.ms - self.last_tick)
            self.last_tick = self.clock.ms
        return [], [], []

    def publish_status(self):
        client = self.app.moon
        state = self.fake.request("/printer/objects/query")["result"]["status"]
        state["online"] = True
        client.last_online = client.state = state
        if hasattr(self.app, "ui_wake"):
            self.app.ui_wake.notify()

    def drive(self, ms):
        self.clock.deadline = self.clock.ms + ms
        self.last_tick = self.clock.ms
        try:
            self.app.run()
        except EndWindow:
            return
        raise RuntimeError("app loop exited before the virtual deadline")

    def gesture(self, target, hold=110):
        self.point = TARGETS[target]["point"]
        self.down = True
        self.drive(hold)
        self.down = False
        self.drive(320)

    def prepare(self, scenario):
        self.boot()
        self.view("home")
        if scenario.startswith("tabs."):
            for tab in RAIL:
                if scenario == f"tabs.{tab}":
                    break
                self.gesture(f"tabs.{tab}")
                self.view(tab)
        elif scenario.startswith("files."):
            self.gesture("tabs.files")
            self.view("files")
            if scenario == "files.previous":
                self.gesture("files.next")
        elif scenario.startswith(("dialog.", "hold.", "live.")):
            self.fake.printing = True
            self.publish_status()
            self.drive(500)
            self.view("print")
            if scenario == "dialog.close":
                self.gesture("dialog.open")
                if self.app.overlay is None:
                    raise RuntimeError("Tune setup did not open")
            if scenario == "live.tick":
                self.fake.step = 1
                self.publish_status()

    def view(self, name):
        got = self.app.view
        if got[1] != name:
            raise RuntimeError(f"expected {name} view, got {got!r}")

    def perform(self, scenario):
        if scenario == "cold.home":
            self.boot()
        elif scenario == "idle.home":
            self.drive(10_000)
        elif scenario == "live.tick":
            self.drive(400)
        elif scenario == "hold.confirm":
            self.gesture("hold.release", hold=1230)
        else:
            self.gesture(scenario)

    def verify(self, scenario, before_flushes):
        app = self.app
        if scenario in ("cold.home", "idle.home"):
            self.view("home")
        elif scenario.startswith("tabs."):
            self.view(scenario.split(".")[1])
        elif scenario.startswith("files."):
            self.view("files")
            page = int(scenario.endswith("next"))
            if app.files_page != page:
                raise RuntimeError(f"expected Files page {page + 1}, got {app.files_page + 1}")
            self.verify_thumbnails(page)
        elif scenario.startswith("dialog."):
            if (app.overlay is not None) != scenario.endswith("open"):
                raise RuntimeError(f"Tune did not {scenario.split('.')[1]}")
        elif scenario == "hold.confirm":
            # Execute the real Moon job after the timed window and confirm its
            # request hit the offline POST sink. Emptying the queue ends it.
            queue = app.moon._urgent
            get = queue.get
            queue.get = lambda: get(block=False)
            try:
                app.moon._job_loop(queue)
            except self.moon.queue.Empty:
                pass
            if [event[:2] for event in self.fake.posts] != [("POST", "/printer/print/cancel")]:
                raise RuntimeError(f"hold did not confirm Stop: {self.fake.posts!r}")
        elif scenario == "live.tick":
            if app.progress() < .4 or str(app.cache.get("pct")).rstrip("%") != "40":
                raise RuntimeError("the live progress label did not update to 40%")
        if scenario != "idle.home" and self.flushes <= before_flushes:
            raise RuntimeError("no display flush in measured window")
        if getattr(app, "fails", []):
            raise RuntimeError("app renderer failed; see the worker log")

    def verify_thumbnails(self, page):
        def images(obj):
            yield isinstance(obj, self.lv.image)
            for i in range(obj.get_child_count()):
                yield from images(obj.get_child(i))

        expected = NAMES[page * 6:page * 6 + 6]
        for name in expected:
            if not Path(self.app.moon.meta(name)["thumb_small"]).is_file():
                raise RuntimeError(f"missing thumbnail fixture for {name}")
        if sum(images(self.app.scr)) < 6:
            raise RuntimeError("expected six LVGL thumbnail images on Files")


class Meter:
    def __init__(self, args):
        self.args = args
        self.gc_events = []
        self.result = {}
        if args.mode == "callgrind":
            self.counter = ctypes.CDLL(str(args.counter))
        if args.mode == "perf":
            self.control = os.open(args.root / "control", os.O_RDWR)
            self.ack = os.open(args.root / "ack", os.O_RDWR)

    def perf(self, command):
        os.write(self.control, command + b"\n")
        reply = bytearray()
        while not reply.endswith(b"\n"):
            reply.extend(os.read(self.ack, 1))
        if reply != b"ack\n":
            raise RuntimeError(f"unexpected perf control response: {reply!r}")

    def collect(self, phase, info):
        now = time.perf_counter_ns()
        if phase == "start":
            self.gc_start = now
        else:
            self.gc_events.append((info["generation"], now - self.gc_start))

    def measure(self, operation):
        mode = self.args.mode
        gc.collect()
        if mode == "callgrind":
            self.counter.perf_lab_start()
        elif mode == "perf":
            self.perf(b"enable")
        elif mode == "gc":
            gc.callbacks.append(self.collect)
        elif mode == "python":
            self.profile = cProfile.Profile(time.process_time)
            tracemalloc.start(5)
            self.before = tracemalloc.take_snapshot()
            self.traced_start = tracemalloc.get_traced_memory()[0]
            tracemalloc.reset_peak()
            self.profile.enable()

        try:
            operation()
        finally:
            if mode == "callgrind":
                self.counter.perf_lab_stop()
            elif mode == "perf":
                self.perf(b"disable")
            elif mode == "gc":
                gc.callbacks.remove(self.collect)
            elif mode == "python":
                self.profile.disable()
                self.traced_peak = tracemalloc.get_traced_memory()[1]
                self.after = tracemalloc.take_snapshot()
                tracemalloc.stop()

        if mode == "gc":
            self.result.update(gc_collections=len(self.gc_events),
                               gc_pause_ns=sum(ns for _, ns in self.gc_events),
                               gc_by_generation=[sum(gen == n for gen, _ in self.gc_events) for n in range(3)])
        elif mode == "python":
            self.python_result()

    def python_result(self):
        stats = pstats.Stats(self.profile).stats
        deltas = [d for d in self.after.compare_to(self.before, "lineno") if d.count_diff > 0]
        self.result.update(
            traced_peak_extra_bytes=max(0, self.traced_peak - self.traced_start),
            traced_retained_blocks=sum(d.count_diff for d in deltas),
            traced_retained_bytes=sum(d.size_diff for d in deltas),
            allocations=[{"location": str(d.traceback[0]), "blocks": d.count_diff, "bytes": d.size_diff}
                         for d in deltas[:10]],
            profile=[{"file": path, "line": line, "function": name, "calls": calls,
                      "self_ms": round(1000 * own, 4), "cumulative_ms": round(1000 * total, 4)}
                     for (path, line, name), (_, calls, own, total, _) in
                     sorted(stats.items(), key=lambda item: -item[1][2])[:12]],
        )


def main():
    parser = argparse.ArgumentParser()
    for arg in ("app", "host", "root", "counter"):
        parser.add_argument(arg, type=Path)
    parser.add_argument("scenario")
    parser.add_argument("mode", choices=("callgrind", "perf", "gc", "python", "geometry"))
    parser.add_argument("render_mode", choices=("partial", "full"))
    parser.add_argument("buffer_rows", type=int)
    parser.add_argument("buffer_count", type=int)
    args = parser.parse_args()
    host = Host(args)
    if args.scenario != "cold.home":
        host.prepare(args.scenario)
    meter = Meter(args)
    before = host.clock.wakeups, host.flushes
    meter.measure(lambda: host.perform(args.scenario))
    host.verify(args.scenario, before[1])
    meter.result.update(wakeups=host.clock.wakeups - before[0], flushes=host.flushes - before[1])
    if args.mode == "geometry":
        rectangles = host.flush_rectangles[before[1]:]
        if any(not (0 <= x1 <= x2 < WIDTH and 0 <= y1 <= y2 < HEIGHT) for x1, y1, x2, y2 in rectangles):
            raise RuntimeError(f"LVGL flushed outside the logical display: {rectangles}")
        meter.result.update(flush_rectangles=rectangles,
                            flushed_pixels=sum((x2 - x1 + 1) * (y2 - y1 + 1)
                                               for x1, y1, x2, y2 in rectangles))
    print(json.dumps(meter.result), flush=True)


if __name__ == "__main__":
    main()
