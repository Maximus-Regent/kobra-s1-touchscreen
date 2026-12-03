"""Compare paired Kobra panel runs from one lock hold with matching capture settings."""
import argparse
from pathlib import Path

from summarize import load, scalar_metrics, show

LABELS = {
    "settle_ms": "Settle median (ms)", "first_ms": "First FB median (ms)",
    "down_ms": "Down → first FB median (ms)", "first_flush_ms": "First ROI flush median (ms)",
    "ready_ms": "Expected refresh ready median (ms)", "app_ms": "App CPU median per phase (ms)",
    "render_wall_ms": "Render wall median (ms)", "render_cpu_ms": "Render thread CPU median (ms)",
    "full_wall_ms": "Full refresh wall median (ms)", "full_cpu_ms": "Full refresh thread CPU median (ms)",
    "partial_wall_ms": "Partial refresh wall median (ms)",
    "partial_cpu_ms": "Partial refresh thread CPU median (ms)",
    "frames": "LVGL frames per phase (median)", "observed": "Observed updates per phase (median)",
    "motion_fps": "Motion FPS", "motion_p95_ms": "Motion interval p95 (ms)",
    "motion_max_ms": "Motion max interval (ms)", "app_cpu_pct": "App CPU (%)",
    "sampler_cpu_pct": "Sampler CPU (%)", "system_idle_pct": "System idle (%)",
}


def plan(run):
    return [(p["scenario"], p["action"], p["roi"], p["sample_hz"]) for p in run["phases"]]


def compare(a_path, b_path, allow_instrumentation_change=False):
    a, left, left_warnings = load(a_path)
    b, right, right_warnings = load(b_path)
    if a["slot"] != b["slot"] or a["arm"] == b["arm"]:
        raise ValueError("comparison requires distinct arms from the same panel slot")
    if a["settings"] != b["settings"] or plan(a) != plan(b) or not a["phases"]:
        raise ValueError("sampler settings, layout, cache policy and measured phase order must match")
    if a["instrumented"] != b["instrumented"] and not allow_instrumentation_change:
        raise ValueError("profiler setting differs; use --allow-instrumentation-change for overhead checks")
    if a["cache_counts"]["before"] != b["cache_counts"]["before"]:
        raise ValueError("arms did not start with the same cache file count")

    yield f"## Arm {a['arm']} vs {b['arm']}"
    yield ""
    yield (f"Slot {a['slot']} · uptime {a['uptime_seconds']:.0f} / {b['uptime_seconds']:.0f} s · "
           f"warm-cache files {a['cache_counts']['after_warmup']} / {b['cache_counts']['after_warmup']}")
    if a["uptime_seconds"] < 900 or b["uptime_seconds"] < 900:
        yield "**UNSTABLE** · printer uptime under 15 minutes."
    if a["instrumented"] != b["instrumented"]:
        yield "Instrumentation differs. Compare wall/CPU and latency. The update counts use different estimators."
    yield ""
    yield "| Scenario | Metric | A | B | B − A | Relative Δ |"
    yield "|---|---|---:|---:|---:|---:|"
    for name in left:
        x, y = scalar_metrics(left[name]), scalar_metrics(right[name])
        for key, label in LABELS.items():
            if a["instrumented"] != b["instrumented"] and key.startswith(("observed", "motion_")):
                continue
            if x.get(key) is None or y.get(key) is None:
                continue
            delta = y[key] - x[key]
            relative = f"{delta / x[key]:+.1%}" if x[key] else "—"
            yield f"| {name} | {label} | {show(x[key])} | {show(y[key])} | {delta:+.1f} | {relative} |"
    for run, warnings in [(a, left_warnings), (b, right_warnings)]:
        if warnings:
            yield ""
            yield f"Arm {run['arm']} has {len(warnings)} flagged phases. See its SUMMARY.md before quoting results."


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--allow-instrumentation-change", action="store_true")
    parser.add_argument("sessions", type=Path, nargs="+")
    args = parser.parse_args()
    if len(args.sessions) % 2:
        parser.error("pass one or more pairs of session directories")
    try:
        for a, b in zip(args.sessions[::2], args.sessions[1::2]):
            print("\n".join(compare(a, b, args.allow_instrumentation_change)))
            print()
    except (OSError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
