"""Scripted Kobra panel benchmark. Run from a session directory via panel-run.sh."""
import argparse
import json
import os
import signal
from pathlib import Path
from time import monotonic_ns, process_time_ns, sleep
from urllib.request import ProxyHandler, build_opener

from fbprobe import Framebuffer, SECOND, Touch, capture, gesture, require_bench_app

BASE = "http://127.0.0.1:7199"
OPENER = build_opener(ProxyHandler({}))
TICKS = os.sysconf("SC_CLK_TCK")

RAIL = (("filament", (52, 126)), ("files", (52, 205)),
        ("controls", (52, 286)), ("settings", (52, 442)), ("home", (52, 48)))
CONTENT = (122, 64, 650, 294)
FILES = (124, 124, 642, 340)
DIALOG = (127, 122, 545, 239)
STOP = (629, 397, 145, 58)
LIVE = (20, 290, 760, 69)


def get(path):
    with OPENER.open(BASE + path, timeout=3) as response:
        return json.load(response)


def preflight():
    if get("/bench-ready") != {"fake": True}:
        raise RuntimeError("track fake Moonraker did not respond")
    status = get("/printer/objects/query?print_stats=state&webhooks=state")["result"]["status"]
    if status["print_stats"]["state"] not in {"standby", "complete", "cancelled"}:
        raise RuntimeError("printer must be idle before the panel is taken")
    if status["webhooks"]["state"] != "ready":
        raise RuntimeError("printer backend is not ready")


def overlay(printing=False, step=0):
    # Hold top-bar readings stable so the print ROI reflects deliberate state changes.
    state = {
        "print_stats": {
            "state": "printing" if printing else "standby",
            "filename": "__bench_simulated__.gcode" if printing else "",
            "print_duration": 2400 + step * 75, "message": "",
            "info": {"current_layer": 48 + step, "total_layer": 119},
        },
        "display_status": {"progress": .38 + .025 * step},
        "virtual_sdcard": {"progress": .38 + .025 * step},
        "extruder": {"temperature": 22},
        "heater_bed": {"temperature": 22},
        "gcode_move": {"speed_factor": 1.0},
    }
    Path("fake.next.json").write_text(json.dumps({"status": state}))
    Path("fake.next.json").replace("fake.json")


def cpu_ticks(pid):
    stat = Path(f"/proc/{pid}/stat").read_text().rsplit(") ", 1)[1].split()
    return int(stat[11]) + int(stat[12])


class Benchmark:
    def __init__(self, args, pid, fb, touch):
        self.args = args
        self.pid = pid
        self.fb = fb
        self.touch = touch
        self.phases = []

    def phase(self, name, action, roi, point=None, *, hold_ms=110, end=None,
              seconds=1.02, expected=None, page=None, measure=True):
        region = self.fb.region(roi, self.args.rows, self.args.rotation, full_rows=self.args.full_rows)
        frames = () if point is None else gesture(point, hold_ms, end)
        cpu_before = cpu_ticks(self.pid)
        sampler_before = process_time_ns()
        start = monotonic_ns()
        changes, inputs, gaps = capture(region, seconds, self.args.hz, self.touch, frames)
        finish = monotonic_ns()
        sampler_cpu = process_time_ns() - sampler_before
        app_ticks = cpu_ticks(self.pid) - cpu_before
        if measure:
            self.phases.append({
                "scenario": name, "action": action, "expected_view": expected, "expected_page": page, "roi": roi,
                "start_ns": start, "end_ns": finish, "changes": changes, "inputs": inputs,
                "sample_gaps_ns": gaps, "cpu_ticks": app_ticks, "clk_tck": TICKS,
                "sampler_ns": sampler_cpu,
            })
        if point is not None and not any(stamp > inputs[0][0] for stamp, _ in changes):
            print(f"{name}/{action}: no sampled change", flush=True)

    def run(self):
        selected = self.args.only
        enabled = lambda name: not selected or name in selected
        if enabled("idle"):
            print("Idle on Home", flush=True)
            self.phase("idle", "home", (0, 0, 800, 480), seconds=self.args.idle_seconds,
                       expected="home")

        if enabled("tabs"):
            print("Rail tabs", flush=True)
            for _ in range(self.args.rounds):
                for view, point in RAIL:
                    self.phase("tabs", view, CONTENT, point, expected=view, seconds=self.args.navigation_seconds)

        if enabled("files"):
            print("Files paging", flush=True)
            self.phase("setup", "files", FILES, (52, 205), seconds=self.args.navigation_seconds, measure=False)
            for _ in range(self.args.rounds):
                self.phase("files", "next", FILES, (748, 86), expected="files", page=1,
                           seconds=self.args.navigation_seconds)
                self.phase("files", "previous", FILES, (680, 86), expected="files", page=0,
                           seconds=self.args.navigation_seconds)

        if any(enabled(name) for name in ("dialog", "hold", "swipe", "live")):
            print("Setting up fake print state", flush=True)
            overlay(printing=True)
            sleep(3.6)

        if enabled("dialog"):
            print("Tune dialog open and close", flush=True)
            for _ in range(self.args.rounds):
                self.phase("dialog", "open", DIALOG, (520, 426))
                self.phase("dialog", "close", DIALOG, (400, 309))

        if enabled("hold"):
            print("Hold fill, released before completion", flush=True)
            for _ in range(self.args.rounds):
                self.phase("hold", "release", STOP, (722, 425), hold_ms=700, seconds=1.05)

        if enabled("swipe"):
            print("Hold fill, slide off", flush=True)
            for _ in range(self.args.rounds):
                self.phase("swipe", "slide-off", STOP, (722, 425), hold_ms=670,
                           end=(568, 367), seconds=1.02)

        if enabled("live"):
            print("Live values during fake print", flush=True)
            for step in range(1, 7):
                overlay(printing=True, step=step)
                self.phase("live", f"update-{step}", LIVE, seconds=1.50)

    def save(self):
        payload = {"sample_hz": self.args.hz, "sample_rows": self.args.rows,
                   "full_rows": self.args.full_rows, "navigation_seconds": self.args.navigation_seconds,
                   "fb_rotation": self.args.rotation, "phases": self.phases}
        Path("external.json").write_text(json.dumps(payload, separators=(",", ":")) + "\n")


def alarm(*args):
    raise TimeoutError("panel scenario deadline exceeded")


def interrupted(*args):
    raise InterruptedError("panel runner stopped the scenarios")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--validate", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--preflight", action="store_true")
    parser.add_argument("--rounds", type=int, default=3)
    parser.add_argument("--idle-seconds", type=float, default=12)
    parser.add_argument("--hz", type=int, default=120)
    parser.add_argument("--rows", type=int, default=10)
    parser.add_argument("--full-rows", action="store_true", help="read the entire width of each sampled row")
    parser.add_argument("--navigation-seconds", type=float, default=3.0, help="capture time per tab or page action")
    parser.add_argument("--rotation", type=int, choices=(0, 180), default=180)
    parser.add_argument("--only", nargs="+", choices=("idle", "tabs", "files", "dialog", "hold", "swipe", "live"))
    args = parser.parse_args()
    if not (1 <= args.rounds <= 12 and 1 <= args.idle_seconds <= 60 and
            20 <= args.hz <= 500 and 1 <= args.rows <= 480 and 1.02 <= args.navigation_seconds <= 3):
        parser.error("invalid rounds, idle duration, sampling frequency, row count, or navigation duration")
    if args.validate:
        return
    if args.preflight:
        preflight()
        overlay()
        return
    signal.signal(signal.SIGALRM, alarm)
    signal.signal(signal.SIGTERM, interrupted)
    signal.alarm(420)
    pid = require_bench_app()
    with Framebuffer() as fb, Touch() as touch:
        benchmark = Benchmark(args, pid, fb, touch)
        try:
            benchmark.run()
        finally:
            benchmark.save()


if __name__ == "__main__":
    main()
