"""Report deterministic interaction costs as a JSON file and a Markdown table."""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shutil
from statistics import median
import subprocess
import sys
import tempfile

from fixture import prepare
from worker import HEIGHT, PIXEL_BYTES, RAIL, WIDTH

LAB = Path(__file__).resolve().parent
SCENARIOS = ("cold.home", *(f"tabs.{name}" for name in RAIL), "files.next", "files.previous",
             "dialog.open", "dialog.close", "hold.confirm", "live.tick", "idle.home")


def native_sites(library):
    # The renderer's Clang build inlines lv_timer_exec into lv_timer_handler
    # and object deletion into lv_obj_delete. Resolve machine-code locations
    # once so Callgrind can count the sites even across stripped CFFI calls.
    asm = subprocess.check_output(["objdump", "-d", library], text=True)
    creates = re.search(r"^([0-9a-f]+) <lv_obj_class_create_obj>:", asm, re.M)
    deletes = re.findall(r"^\s*([0-9a-f]+):[^\n]*\bcall\s+[^\n]*<lv_obj_destruct@plt>", asm, re.M)
    timer = subprocess.check_output(["objdump", "-d", "--disassemble=lv_timer_handler", library], text=True)
    callbacks = re.findall(r"^\s*([0-9a-f]+):[^\n]*\bcall\s+\*", timer, re.M)
    if not creates or len(deletes) != 1 or len(callbacks) != 1:
        raise RuntimeError("cannot resolve the host LVGL lifecycle sites; use the design host build")
    return tuple(hex(int(addr, 16)) for addr in (creates[1], deletes[0], callbacks[0]))


def callgrind_result(path, sites):
    names = {}
    caller = callee = ""
    callbacks = Counter()
    costs = Counter()
    created = deleted = 0
    instructions = None
    calls = None
    for line in path.read_text().splitlines():
        if line.startswith("summary: "):
            instructions = int(line.split()[1])
        elif line.startswith(("fn=", "cfn=")):
            kind, name = line.split("=", 1)
            if name.startswith("("):
                key, _, literal = name.partition(" ")
                if literal:
                    names[key] = literal
                name = names[key]
            if kind == "fn":
                caller = name
            else:
                callee = name
        elif line.startswith("calls="):
            calls = int(line[6:].split()[0])
        elif line and line[0] in "0123456789*+-":
            pc, _, cost = line.split()
            if calls is not None:
                if pc == sites[2]:
                    callbacks["Python/cffi callback" if callee.startswith("0x") else callee] += calls
                elif pc == sites[1] and callee == "lv_obj_destruct":
                    # The compiled PLT call reports self cost on both sides
                    # of the call instruction. Count its call edge once.
                    deleted += calls
                calls = None
            else:
                costs[caller] += int(cost)
                if pc == sites[0]:
                    created += int(cost)
    if not instructions:
        raise RuntimeError(f"Callgrind produced no interaction counts: {path}")
    return {
        "instructions": instructions,
        "objects_created": created,
        "objects_deleted": deleted,
        "timer_callbacks": sum(callbacks.values()),
        "timer_callback_functions": callbacks,
        "native_profile": [{"function": fn, "instructions": count} for fn, count in costs.most_common(12)],
    }


def perf_instructions(output):
    for line in output.splitlines():
        fields = line.split(";")
        if len(fields) >= 3 and fields[2] == "instructions:u" and fields[0].isdigit():
            return int(fields[0])
    return None


def find_perf():
    configured = os.environ.get("PERF_LAB_PERF")
    candidates = [configured or shutil.which("perf")]
    if not configured:
        candidates.extend(str(p) for p in sorted(Path("/usr/lib/linux-tools").glob("*/perf"), reverse=True))
    for path in filter(None, candidates):
        test = subprocess.run([path, "stat", "-x", ";", "-e", "instructions:u", "--", "/bin/true"],
                              capture_output=True, text=True, timeout=15)
        if test.returncode == 0 and perf_instructions(test.stderr):
            return path
    return None


def app_sources(app):
    return {str(path.relative_to(app)): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted(app.glob("*.py"))}


class Laboratory:
    def __init__(self, root, requested_backend, render_mode):
        self.root = root
        self.host = Path(os.environ.get("PERF_LAB_HOST", Path.home() / ".cache/kobra-perf-lab")).resolve()
        self.library = self.host / "pylv/lvgl/lvgl-arm-linux-uclibc.so"
        self.render_mode = render_mode
        self.counter = root / "counter.so"
        self.valgrind = shutil.which("valgrind")
        if not self.library.is_file():
            raise RuntimeError(f"missing host LVGL: {self.library}. Run perf-lab/setup.sh.")
        if not self.valgrind:
            raise RuntimeError("Valgrind and its headers are required for native lifecycle and instruction counts.")
        self.buffers = self.draw_buffers()
        self.sites = native_sites(self.library)
        subprocess.run([os.environ.get("CC", "cc"), "-O2", "-shared", "-fPIC",
                        "-o", self.counter, LAB / "counter.c"], check=True)
        self.perf = find_perf() if requested_backend != "callgrind" else None
        if not self.perf and requested_backend == "perf":
            raise RuntimeError("perf stat instructions:u is unavailable")
        self.backend = "perf" if self.perf else "callgrind"
        self.version = subprocess.check_output([self.valgrind, "--version"], text=True).strip()
        prepare(root)

    def draw_buffers(self):
        rows, count = HEIGHT, 1
        if self.render_mode == "partial":
            config = self.host / "lv_conf.h"
            if not config.is_file():
                config = self.host / "build/lv_conf.h"
            settings = dict(re.findall(r"^\s*#define\s+LV_LINUX_FBDEV_(\w+)\s+(\w+)",
                                       config.read_text(), re.M))
            if settings.get("RENDER_MODE") != "LV_DISPLAY_RENDER_MODE_PARTIAL":
                raise RuntimeError(f"{config} must specify the printer's partial fbdev configuration")
            rows, count = (int(settings.get(key, "0")) for key in ("BUFFER_SIZE", "BUFFER_COUNT"))
            if rows < 1 or count not in (1, 2):
                raise RuntimeError(f"invalid fbdev draw-buffer dimensions in {config}")
        return {"rows_per_buffer": rows, "count": count, "bytes_per_buffer": WIDTH * PIXEL_BYTES * rows}

    def worker(self, app, scenario, mode):
        with tempfile.TemporaryDirectory(dir=self.root) as work:
            root = Path(work)
            (root / "gcodes").symlink_to(self.root / "gcodes")
            (root / "cache").mkdir()
            base = [sys.executable, "-B", LAB / "worker.py", app, self.host, root, self.counter, scenario, mode,
                    self.render_mode, str(self.buffers["rows_per_buffer"]), str(self.buffers["count"])]
            if mode == "callgrind":
                cmd = [self.valgrind, "--tool=callgrind", "--instr-atstart=no", "--compress-pos=no", "--dump-instr=yes",
                       "--callgrind-out-file=callgrind.out", "--log-file=valgrind.log", *base]
            elif mode == "perf":
                for name in ("control", "ack"):
                    os.mkfifo(root / name)
                cmd = [self.perf, "stat", "-D", "-1", "--control=fifo:control,ack",
                       "-x", ";", "-e", "instructions:u", "-o", "perf.out", "--", *base]
            else:
                cmd = base

            env = {k: v for k, v in os.environ.items()
                   if not k.startswith(("KOBRA_", "PYTHON")) and k not in ("LD_PRELOAD", "LD_LIBRARY_PATH")}
            env.update(PYTHONHASHSEED="0", LC_ALL="C.UTF-8")
            proc = subprocess.run(cmd, cwd=root, env=env, capture_output=True, text=True, timeout=120)
            if proc.returncode:
                logs = "\n".join((root / name).read_text(errors="replace")[-6000:]
                                 for name in ("app.log", "valgrind.log") if (root / name).is_file())
                raise RuntimeError(f"{scenario} ({mode}) exited {proc.returncode}\n"
                                   f"{proc.stdout}{proc.stderr}{logs}")
            result = json.loads(proc.stdout.splitlines()[-1])
            if mode == "callgrind":
                result.update(callgrind_result(root / "callgrind.out.1", self.sites))
            elif mode == "perf":
                count = perf_instructions((root / "perf.out").read_text())
                if not count:
                    raise RuntimeError(f"perf failed to count {scenario}")
                result["instructions"] = count
            return result

    def measure(self, app, scenarios, repeats, profile):
        rows = {}
        sources = app_sources(app)
        for scenario in scenarios:
            print(f"{app.name} {scenario} ({self.backend}, {repeats} run{'s' if repeats != 1 else ''})",
                  file=sys.stderr, flush=True)
            counts = []
            native = self.worker(app, scenario, "callgrind")
            for i in range(repeats):
                result = (native if i == 0 else self.worker(app, scenario, "callgrind")) if not self.perf \
                    else self.worker(app, scenario, "perf")
                if result["flushes"] != native["flushes"]:
                    raise RuntimeError(f"{app} {scenario}: flush count changed between instruction samples")
                counts.append(result["instructions"])
            middle = median(counts)
            row = dict(native, instructions=middle, instruction_repeats=counts,
                       max_deviation_pct=max(abs(x - middle) / middle * 100 for x in counts))
            if self.perf:
                row["callgrind_instructions"] = native["instructions"]
            if profile:
                row.update(self.worker(app, scenario, "gc"))
                row.update(self.worker(app, scenario, "python"))
            geometry = self.worker(app, scenario, "geometry")
            if geometry["flushes"] != native["flushes"] or geometry["wakeups"] != native["wakeups"]:
                raise RuntimeError(f"{app} {scenario}: geometry replay did not match the counted run")
            row.update(flushes=native["flushes"], wakeups=native["wakeups"],
                       flushed_pixels=geometry["flushed_pixels"], flush_rectangles=geometry["flush_rectangles"])
            if app_sources(app) != sources:
                raise RuntimeError(f"{app} sources changed during the run; measure a fixed snapshot")
            rows[scenario] = row
        return {"schema": 2, "app": str(app), "backend": self.backend,
                "render_mode": self.render_mode, "draw_buffers": self.buffers,
                "color_format": "XRGB8888", "display_size": [WIDTH, HEIGHT],
                "app_sources": sources,
                "host_arch": platform.machine(), "python": platform.python_version(),
                "valgrind": self.version, "lvgl_sha256": hashlib.sha256(self.library.read_bytes()).hexdigest(),
                "calibrated": False, "scenarios": rows}


def table(data):
    lines = [
        f"**{data['render_mode'].upper()}** · {data['backend']} · {data['host_arch']} · Python {data['python']}",
        "",
        "| Interaction | Instructions | Max dev. | Flushes | Flushed pixels | Wakeups | Timer callbacks | LVGL +/− | Traced blocks¹ | Peak KiB² | GC count | GC pause ms |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for name, row in data["scenarios"].items():
        peak = f"{row['traced_peak_extra_bytes'] / 1024:.1f}" if "traced_peak_extra_bytes" in row else "—"
        gc_ms = f"{row['gc_pause_ns'] / 1e6:.3f}" if "gc_pause_ns" in row else "—"
        spread = f"{row['max_deviation_pct']:.3f}%" if len(row["instruction_repeats"]) > 1 else "—"
        lines.append(f"| {name} | {row['instructions']:,.0f} | {spread} | "
                     f"{row['flushes']} | {row['flushed_pixels']:,} | "
                     f"{row['wakeups']} | {row['timer_callbacks']} | {row['objects_created']}/{row['objects_deleted']} | "
                     f"{row.get('traced_retained_blocks', '—')} | {peak} | {row.get('gc_collections', '—')} | {gc_ms} |")
    lines.extend(["", "¹ Sum of positive changes in retained tracemalloc block counts by source line.",
                  "² Peak traced bytes above the starting level."])
    return "\n".join(lines)


def compare(a, b):
    lines = [f"**{a['render_mode'].upper()}** · {a['backend']}", "",
             "| Interaction | A instructions | B instructions | Δ instructions | Δ % | Flushed pixels A → B | LVGL A → B (+/−) |",
             "|---|---:|---:|---:|---:|---:|---:|"]
    for name, old in a["scenarios"].items():
        new = b["scenarios"][name]
        before, after = old["instructions"], new["instructions"]
        lines.append(f"| {name} | {before:,.0f} | {after:,.0f} | {after - before:+,.0f} | "
                     f"{100 * (after / before - 1):+.2f}% | {old['flushed_pixels']:,} → {new['flushed_pixels']:,} | "
                     f"{old['objects_created']}/{old['objects_deleted']} → "
                     f"{new['objects_created']}/{new['objects_deleted']} |")
    return "\n".join(lines)


def scenarios_for(tokens, parser):
    if not tokens:
        return SCENARIOS
    selected = dict.fromkeys(name for token in tokens for name in SCENARIOS
                             if name == token or name.startswith(f"{token}."))
    for token in tokens:
        if not any(name == token or name.startswith(f"{token}.") for name in selected):
            parser.error(f"unknown scenario {token!r}. Choose from {', '.join(SCENARIOS)}.")
    return selected


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for command in ("run", "compare"):
        sub = commands.add_parser(command)
        sub.add_argument("app", type=Path)
        if command == "compare":
            sub.add_argument("candidate", type=Path)
        sub.add_argument("scenario", nargs="*")
        sub.add_argument("--backend", choices=("auto", "callgrind", "perf"), default="auto")
        sub.add_argument("--render-mode", choices=("partial", "full"), default="partial",
                         help="printer-style partial rendering (default) or full repaint")
        sub.add_argument("--repeat", type=int, default=1)
        sub.add_argument("--json", type=Path)
        sub.add_argument("--no-python", action="store_true", help="omit the separate Python and GC profiling passes")
    args = parser.parse_args()
    apps = [p.resolve() for p in (args.app, getattr(args, "candidate", None)) if p is not None]
    for app in apps:
        if not all((app / f).is_file() for f in ("main.py", "moon.py")):
            parser.error(f"{app} must contain main.py and moon.py")
    if args.repeat < 1:
        parser.error("--repeat must be positive")
    scenarios = scenarios_for(args.scenario, parser)
    try:
        with tempfile.TemporaryDirectory(prefix="perf-lab-") as path:
            lab = Laboratory(Path(path), args.backend, args.render_mode)
            measured = [lab.measure(app, scenarios, args.repeat, not args.no_python) for app in apps]
    except (OSError, subprocess.SubprocessError, RuntimeError, ValueError) as error:
        parser.exit(1, f"perf-lab: {error}\n")
    data = measured[0] if len(measured) == 1 else {"schema": 2, "a": measured[0], "b": measured[1]}
    target = (args.json or Path(f"perf-lab-{args.command}.json")).resolve()
    target.write_text(json.dumps(data, indent=2) + "\n")
    print(table(data) if len(measured) == 1 else compare(*measured))
    print(f"\nJSON → {target}", file=sys.stderr)
    unstable = [(item["app"], name) for item in measured for name, row in item["scenarios"].items()
                if row["max_deviation_pct"] > 1]
    if unstable:
        parser.exit(2, f"perf-lab: deviation exceeded 1%: {unstable}\n")


if __name__ == "__main__":
    main()
