"""Capture scripted touchscreen workloads from a printer bench run directory."""
import argparse
import json
import os
import random
import signal
from pathlib import Path
from time import monotonic_ns, sleep, thread_time_ns
from urllib.request import ProxyHandler, build_opener

from fbprobe import Framebuffer, Touch, capture, gesture, values
from panel_state import BenchApp, PROC, process

FAKE = "http://127.0.0.1:7199"
REAL = "http://127.0.0.1:7125"
OPENER = build_opener(ProxyHandler({}))
TICKS = os.sysconf("SC_CLK_TCK")
SCENARIOS = ("idle", "tabs", "files", "dialog", "hold", "swipe", "live", "custom")
RAIL = ("filament", "files", "controls", "settings", "home")
ROIS = {
    "idle": (0, 0, 800, 480), "tabs": (122, 64, 650, 294),
    "files": (124, 124, 642, 340), "dialog": (127, 122, 545, 239),
    "hold": (629, 397, 145, 58), "swipe": (629, 397, 145, 58), "live": (20, 290, 760, 69),
}
TARGETS = {
    **{f"tabs.{name}": {"point": (52, y)} for name, y in zip(RAIL, (126, 205, 286, 442, 48))},
    "files.next": {"point": (748, 86)}, "files.previous": {"point": (680, 86)},
    "dialog.open": {"point": (520, 426)}, "dialog.close": {"point": (400, 309)},
    "hold.release": {"point": (722, 425), "hold_ms": 700},
    "swipe.slide-off": {"point": (722, 425), "end": (568, 367), "hold_ms": 670},
}


def get(base, path):
    with OPENER.open(base + path, timeout=3) as response:
        return json.load(response)


def preflight():
    status = get(REAL, "/printer/objects/query?print_stats=state&webhooks=state")["result"]["status"]
    if status["print_stats"]["state"] not in {"standby", "complete", "cancelled"}:
        raise RuntimeError("printer must be idle before stopping the normal panel app")
    if status["webhooks"]["state"] != "ready":
        raise RuntimeError("printer backend is not ready")


def overlay(printing=False, step=0):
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
    path = Path("../fake.json")
    temporary = path.with_suffix(".next.json")
    temporary.write_text(json.dumps({"status": state}))
    stamp = monotonic_ns()
    temporary.replace(path)
    return stamp


def ticks(fields):
    return int(fields[11]) + int(fields[12])


def system_ticks():
    values = (PROC / "stat").read_text().splitlines()[0].split()
    return list(map(int, values[1:9]))


def find_competitors():
    competitors = {}
    for path in PROC.glob("[0-9]*/cmdline"):
        try:
            name, *args = path.read_bytes().rstrip(b"\0").split(b"\0")
            name = name.rsplit(b"/", 1)[-1].lower()
            if name in {b"gklib", b"mjpg_streamer"}:
                group = name.decode()
            elif name.startswith(b"python") and any(arg.endswith(b"/moonraker.py") for arg in args):
                group = "moonraker"
            else:
                continue
            pid = int(path.parent.name)
            competitors[pid] = group, process(pid)[19]
        except (FileNotFoundError, ProcessLookupError):
            continue
    return competitors


def cpu_snapshot(pid, competitors):
    measured = {}
    for other, (_, start) in competitors.items():
        try:
            fields = process(other)
            if fields[19] == start:
                measured[other] = ticks(fields)
        except (FileNotFoundError, ProcessLookupError):
            continue
    return ticks(process(pid)), system_ticks(), measured


def validate_roi(roi):
    if len(roi) != 4 or any(type(value) is not int for value in roi):
        raise ValueError(f"invalid ROI: {roi}")
    x, y, w, h = roi
    if not (0 <= x < x + w <= 800 and 0 <= y < y + h <= 480):
        raise ValueError(f"invalid ROI: {roi}")


def validate_target(target, seconds):
    if set(target) - {"point", "hold_ms", "end", "move_ms", "points"}:
        raise ValueError(f"unknown gesture option: {target}")
    for name in ("point", "end"):
        if name in target:
            x, y = target[name]
            if type(x) is not int or type(y) is not int or not (0 <= x < 800 and 0 <= y < 480):
                raise ValueError(f"invalid target {name}: {target[name]}")
    if not 1 <= target.get("hold_ms", 110) <= (seconds - .19) * 1000:
        raise ValueError("hold must fit in the capture after the randomized input delay")
    if not 2 <= target.get("points", 20) <= 100 or not 1 <= target.get("move_ms", 250) <= 5000:
        raise ValueError("invalid gesture movement")
    gesture(**{"start": target["point"], **{k: v for k, v in target.items() if k != "point"}})


def layout(args):
    config = json.loads(args.scenario_file.read_text()) if args.scenario_file else {}
    if set(config) - {"targets", "rois", "custom"}:
        raise ValueError("scenario JSON accepts targets, rois and custom")
    rois = {**ROIS, **config.get("rois", {})}
    for roi in rois.values():
        validate_roi(roi)
    overrides = config.get("targets", {})
    if set(overrides) - TARGETS.keys():
        raise ValueError("unknown built-in target")
    targets = {name: {**target, **overrides.get(name, {})} for name, target in TARGETS.items()}
    for name, target in targets.items():
        seconds = args.navigation_seconds if name.startswith(("tabs.", "files.")) else 1.2
        validate_target(target, seconds)

    custom = config.get("custom", [])
    if args.touch is not None:
        target = {"point": args.touch, "hold_ms": args.hold_ms}
        if args.end is not None:
            target["end"] = args.end
        custom = [{"name": "one-off", "roi": args.roi, "seconds": args.seconds, "target": target,
                   "motion": args.end is not None}]
    names = set()
    for entry in custom:
        if set(entry) - {"name", "roi", "seconds", "target", "motion"}:
            raise ValueError("unknown custom phase option")
        name, roi, seconds = entry["name"], entry["roi"], entry.get("seconds", 2)
        if not isinstance(name, str) or not name or name in names or not 1 <= seconds <= 10:
            raise ValueError("custom phases need unique names and a 1–10 second capture")
        names.add(name)
        validate_roi(roi)
        validate_target(entry["target"], seconds)
    if args.only and "custom" in args.only and not custom:
        raise ValueError("custom phases require --scenario-file or --touch")
    return rois, targets, custom


class Benchmark:
    def __init__(self, args, app, fb, touch, config):
        self.args = args
        self.app = app
        self.fb = fb
        self.touch = touch
        self.rois, self.targets, self.custom = config
        self.phases = []
        self.competitors = find_competitors()
        self.random = random.Random(args.seed)
        self.cache = Path(os.environ["KOBRA_BENCH_CACHE"])
        # The panel runner creates a new empty cache before launching each arm.
        self.cache_counts = {"before": 0, "at_ready": self.cache_count()}

    def cache_count(self):
        return sum(entry.is_file() for entry in self.cache.rglob("*"))

    def phase(self, name, action, *, key=None, roi=None, target=None, seconds=1.2,
              expected=None, page=None, motion=False, measure=True, update=None):
        self.app.check_phase()
        self.fb.check_pan()
        key = key or f"{name}.{action}"
        roi = roi or self.rois.get(key) or self.rois[name]
        target = target or self.targets.get(key)
        region = self.fb.region(roi, self.args.rows, self.args.rotation, full_rows=self.args.full_rows)
        frames = ()
        if target is not None:
            frames = gesture(target["point"], **{k: v for k, v in target.items() if k != "point"})
        hz = self.args.small_hz if roi[2] <= 160 and roi[3] <= 100 else self.args.hz
        cpu_before, system_before, competing_before = cpu_snapshot(self.app.pid, self.competitors)
        sampler_before = thread_time_ns()
        start = monotonic_ns()
        changes, inputs, gaps = capture(
            region, seconds, hz, self.touch, frames, random_source=self.random, update=update,
        )
        finish = monotonic_ns()
        sampler_cpu = thread_time_ns() - sampler_before
        self.app.check_alive()
        self.fb.check_pan()
        cpu_after, system_after, competing_after = cpu_snapshot(self.app.pid, self.competitors)
        competing = {}
        for pid in competing_before.keys() & competing_after.keys():
            group = self.competitors[pid][0]
            competing[group] = competing.get(group, 0) + competing_after[pid] - competing_before[pid]
        system_delta = [end - begin for begin, end in zip(system_before, system_after)]
        if measure:
            self.phases.append({
                "scenario": name, "action": action, "expected_view": expected, "expected_page": page,
                "motion": motion, "roi": roi, "sample_hz": hz, "start_ns": start, "end_ns": finish,
                "changes": changes, "inputs": inputs, "sample_gaps_ns": gaps, "clk_tck": TICKS,
                "cpu_ticks": cpu_after - cpu_before, "sampler_ns": sampler_cpu,
                "system_ticks": system_delta,
                "system_idle_pct": 100 * system_delta[3] / sum(system_delta) if sum(system_delta) else None,
                "competitor_ticks": competing,
            })
        if inputs and not any(stamp > inputs[0][0] for stamp, _ in changes):
            print(f"{name}/{action}: no sampled change", flush=True)

    def nav(self, view, measure=False):
        self.phase("tabs", view, expected=view, seconds=self.args.navigation_seconds, measure=measure)

    def page(self, step, measure=False):
        self.phase("files", ("previous", "next")[step], expected="files", page=step,
                   seconds=self.args.navigation_seconds, measure=measure)

    def run(self):
        if get(FAKE, "/bench-ready") != {"fake": True}:
            raise RuntimeError("fake Moonraker is not ready")
        selected = self.args.only or SCENARIOS
        if self.args.warm_cache:
            print("Warming Files pages 1–2", flush=True)
            self.nav("files")
            self.page(1)
            self.page(0)
            self.nav("home")
        self.cache_counts["after_warmup"] = self.cache_count()
        if "idle" in selected:
            self.phase("idle", "home", seconds=self.args.idle_seconds, expected="home")
        if "tabs" in selected:
            for _ in range(self.args.rounds):
                for view in RAIL:
                    self.nav(view, measure=True)
        if "files" in selected:
            self.nav("files")
            for _ in range(self.args.rounds):
                self.page(1, measure=True)
                self.page(0, measure=True)
            self.nav("home")
        if set(selected) & {"dialog", "hold", "swipe", "live"}:
            overlay(printing=True)
            sleep(3.6)
        if "dialog" in selected:
            for _ in range(self.args.rounds):
                self.phase("dialog", "open", seconds=self.args.navigation_seconds)
                self.phase("dialog", "close", seconds=self.args.navigation_seconds)
        if "hold" in selected:
            for _ in range(self.args.rounds):
                self.phase("hold", "release", seconds=1.5, motion=True)
        if "swipe" in selected:
            for _ in range(self.args.rounds):
                self.phase("swipe", "slide-off", seconds=1.5, motion=True)
        if "live" in selected:
            for step in range(1, 7):
                self.phase("live", f"update-{step}", seconds=1.50,
                           update=lambda: overlay(printing=True, step=step))
        if "custom" in selected and self.custom:
            if set(selected) & {"dialog", "hold", "swipe", "live"}:
                overlay()
                sleep(3.6)
            for entry in self.custom:
                self.phase("custom", entry["name"], roi=entry["roi"], target=entry["target"],
                           seconds=entry.get("seconds", 2), motion=entry.get("motion", False))

    def save(self):
        self.cache_counts["end"] = self.cache_count()
        config = {key: getattr(self.args, key) for key in (
            "hz", "small_hz", "rows", "full_rows", "navigation_seconds", "rotation",
            "only", "seed", "rounds", "idle_seconds", "warm_cache",
        )}
        config.update(rois=self.rois, targets=self.targets, custom=self.custom)
        payload = {
            "schema": 2, "settings": config, "uptime_seconds": self.args.uptime,
            "slot": os.environ["KOBRA_BENCH_SLOT"], "arm": os.environ["KOBRA_BENCH_ARM"],
            "instrumented": os.environ["KOBRA_PERF"] == "1",
            "cache_counts": self.cache_counts, "phases": self.phases,
        }
        Path("external.json").write_text(json.dumps(payload, separators=(",", ":")) + "\n")
        with Path("provenance.txt").open("a") as provenance:
            print("sampler settings:", json.dumps(config, sort_keys=True), file=provenance)
            print("cache file counts:", json.dumps(self.cache_counts), file=provenance)


def alarm(*args):
    raise TimeoutError("panel scenario deadline exceeded")


def interrupted(*args):
    raise InterruptedError("panel runner stopped the scenarios")


def main(argv=None, *, hosted=False):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--validate", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--preflight", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--uptime", type=float, help=argparse.SUPPRESS)
    parser.add_argument("--rounds", type=int, default=3)
    parser.add_argument("--idle-seconds", type=float, default=12)
    parser.add_argument("--hz", type=int, default=120)
    parser.add_argument("--small-hz", type=int, default=240)
    parser.add_argument("--rows", type=int, default=10)
    parser.add_argument("--full-rows", action="store_true")
    parser.add_argument("--navigation-seconds", type=float, default=3)
    parser.add_argument("--rotation", type=int, choices=(0, 180), default=180)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--warm-cache", action="store_true")
    parser.add_argument("--scenario-file", type=Path)
    parser.add_argument("--only", nargs="+", choices=SCENARIOS)
    parser.add_argument("--touch", type=values, metavar="X,Y")
    parser.add_argument("--end", type=values, metavar="X,Y")
    parser.add_argument("--hold-ms", type=int, default=110)
    parser.add_argument("--roi", type=values, default=(122, 64, 650, 294), metavar="X,Y,W,H")
    parser.add_argument("--seconds", type=float, default=3)
    args = parser.parse_args(argv)
    if not (1 <= args.rounds <= 12 and 1 <= args.idle_seconds <= 60 and
            20 <= args.hz <= 500 and 20 <= args.small_hz <= 500 and
            1 <= args.rows <= 480 and 1.02 <= args.navigation_seconds <= 5):
        parser.error("invalid rounds, idle duration, sampling frequency, row count, or navigation duration")
    if args.touch is not None:
        args.only = ["custom"]
    elif args.end is not None:
        parser.error("--end requires --touch")
    try:
        config = layout(args)
    except (OSError, KeyError, TypeError, ValueError) as error:
        parser.error(f"invalid scenario layout: {error}")
    if args.validate:
        return
    if args.preflight:
        preflight()
        return
    signal.signal(signal.SIGALRM, alarm)
    if not hosted:
        signal.signal(signal.SIGTERM, interrupted)
    signal.alarm(420)
    try:
        app = BenchApp()
        with Framebuffer() as fb, Touch(app.check_injection) as touch:
            touch.reset_axes()
            benchmark = Benchmark(args, app, fb, touch, config)
            try:
                benchmark.run()
            finally:
                benchmark.save()
    finally:
        signal.alarm(0)


if __name__ == "__main__":
    main()
