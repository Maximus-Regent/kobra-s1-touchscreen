"""Summarize schema-2 Kobra panel traces and expose metrics for paired comparisons."""
import argparse
import csv
import json
import math
import statistics
from bisect import bisect_right
from collections import defaultdict
from pathlib import Path

MS = 1_000_000
SECOND = 1_000 * MS
QUIET = 250 * MS
FULL_PIXELS = 800 * 480 // 2


def percentile(values, fraction):
    return sorted(values)[math.ceil(len(values) * fraction) - 1]


def pair(values, scale=1):
    if not values:
        return "—"
    return f"{statistics.median(values) / scale:.1f} / {percentile(values, .95) / scale:.1f}"


def events(path):
    grouped = defaultdict(list)
    if path.exists():
        with path.open(newline="") as stream:
            for kind, start, end, *payload in csv.reader(stream):
                grouped[kind].append((int(start), int(end), payload))
    return grouped


def intersects(rect, roi):
    if not rect:
        return False
    x1, y1, x2, y2 = map(int, rect)
    x, y, w, h = roi
    return x1 < x + w and x2 >= x and y1 < y + h and y2 >= y


def merge_changes(changes, period):
    """Coalesce adjacent signature changes at most one target interval apart."""
    merged = []
    for previous, stamp in zip([None, *changes], changes):
        if previous is None or stamp - previous > period:
            merged.append(stamp)
    return merged


def observed_frames(changes, flushes, frame_ends, tolerance):
    """Match each change to the most recent overlapping flush in its sample gap."""
    seen = {}
    starts = [s for s, _, _ in flushes]
    unmatched = 0
    for stamp in changes:
        i = bisect_right(starts, stamp)
        if i:
            _, end, payload = flushes[i - 1]
            frame_id = int(payload[0])
            if stamp <= end + tolerance and frame_id in frame_ends:
                seen.setdefault(frame_id, frame_ends[frame_id])
                continue
        unmatched += 1
    return sorted(seen.values()), unmatched


def load(session):
    trace = json.loads((session / "external.json").read_text())
    if trace.get("schema") != 2:
        raise ValueError(f"unsupported trace schema in {session}; use results from the current runner")
    app = events(session / "perf.csv")
    if trace["instrumented"] and not app:
        raise ValueError(f"missing profiler samples in {session}")
    metrics = defaultdict(lambda: defaultdict(list))
    warnings = []
    frame_ends = {start: stop for start, stop, _ in app["frame"]}
    for phase in trace["phases"]:
        stat = metrics[phase["scenario"]]
        label = f"{phase['scenario']}/{phase['action']}"
        start, stop = phase["start_ns"], phase["end_ns"]
        inputs = {kind: stamp for stamp, kind, _ in phase["inputs"]}
        down, up = inputs.get("down"), inputs.get("up")
        origin = inputs.get("update", down if phase["motion"] else up)
        span = stop - start
        stat["duration_ns"].append(span)
        stat["app_ms"].append(1000 * phase["cpu_ticks"] / phase["clk_tck"])
        stat["sampler_ms"].append(phase["sampler_ns"] / MS)
        stat["system_ticks"].append(sum(phase["system_ticks"]))
        stat["idle_ticks"].append(phase["system_ticks"][3])
        stat["gaps"].extend(phase["sample_gaps_ns"])
        stat["hz"].append(phase["sample_hz"])
        stat["motion"].append(phase["motion"])
        for name, ticks in phase["competitor_ticks"].items():
            stat[f"competitor_{name}_ms"].append(1000 * ticks / phase["clk_tck"])

        motion_end = up if phase["motion"] and up is not None else stop
        changes = [stamp for stamp, _ in phase["changes"] if (origin or start) <= stamp < motion_end]
        after_down = [stamp for stamp, _ in phase["changes"] if down is not None and down <= stamp < stop]
        after_origin = [stamp for stamp, _ in phase["changes"] if origin is not None and origin <= stamp < stop]
        period = round(SECOND / phase["sample_hz"])
        if after_down:
            stat["down_ms"].append((after_down[0] - down) / MS)
        if after_origin:
            stat["first_ms"].append((after_origin[0] - origin) / MS)
            if stop - after_origin[-1] >= QUIET:
                stat["settle_ms"].append((after_origin[-1] - origin) / MS)
            else:
                warnings.append(f"{label}: settle censored by capture end")
        elif origin is not None:
            warnings.append(f"{label}: no sampled response after action trigger")

        frames = [f for f in app["frame"] if (down or origin or start) <= f[1] < motion_end]
        chunks = [f for f in app["flush"] if start - period <= f[1] < stop and
                  intersects(f[2][1:], phase["roi"])]
        relevant = {int(payload[0]) for _, _, payload in chunks}
        if trace["instrumented"]:
            observed, unmatched = observed_frames(
                changes, chunks, frame_ends, max([period, *phase["sample_gaps_ns"]]),
            )
            observed = [stamp for stamp in observed if (origin or start) <= stamp < motion_end]
            relevant_frames = sum(f[0] in relevant for f in frames if (origin or start) <= f[1])
            stat["missed"].append(max(0, relevant_frames - len(observed)))
            stat["unmatched"].append(unmatched)
            stat["frames"].append(len(frames))
            for a, b, data in frames:
                cpu, flush, pixels, _, draw_a, draw_b, *_ = map(int, data)
                group = "full" if pixels >= FULL_PIXELS else "partial"
                stat[f"{group}_wall_ms"].append((b - a) / MS)
                stat[f"{group}_cpu_ms"].append(cpu / MS)
                stat[f"{group}_draw_ms"].append((draw_b - draw_a) / MS)
                stat["flush_ms"].append(flush / MS)
            if origin is not None:
                flush = next((stamp for stamp, _, _ in chunks if stamp >= origin), None)
                if flush is not None:
                    stat["first_flush_ms"].append((flush - origin) / MS)

            renders = [(a, b, data) for a, b, data in app["render"] if (down or start) <= b < stop]
            for a, b, data in renders:
                stat["render_wall_ms"].append((b - a) / MS)
                stat["render_cpu_ms"].append(int(data[0]) / MS)
            if phase["expected_view"] and up is not None:
                expected = phase["expected_view"]
                page = phase["expected_page"]
                render = next((r for r in renders if r[2][1] == expected and
                               (page is None or r[2][2] == str(page))), None)
                if render is None:
                    warnings.append(f"{label}: expected view/page was not rendered")
                else:
                    stat["input_to_render_ms"].append((render[0] - up) / MS)
                    ready = next((b for a, b, _ in frames if a >= render[1] and a in relevant), None)
                    if ready is not None:
                        stat["ready_ms"].append((ready - up) / MS)
                    else:
                        warnings.append(f"{label}: no ROI flush followed the expected render")
        else:
            observed = merge_changes(changes, period)
        stat["observed"].append(len(observed))
        if phase["motion"] and len(observed) >= 2:
            stat["motion_span_ns"].append(observed[-1] - observed[0])
            stat["intervals_ms"].extend((b - a) / MS for a, b in zip(observed, observed[1:]))
    return trace, metrics, warnings


def rate(values, windows, scale=1):
    return sum(values) / (sum(windows) / scale) if sum(windows) else None


def scalar_metrics(stat):
    values = {}
    for key in ("first_ms", "settle_ms", "down_ms", "first_flush_ms", "ready_ms", "input_to_render_ms",
                "app_ms", "render_wall_ms", "render_cpu_ms", "full_wall_ms", "full_cpu_ms",
                "partial_wall_ms", "partial_cpu_ms", "frames", "observed"):
        if stat[key]:
            values[key] = statistics.median(stat[key])
    if stat["intervals_ms"]:
        values["motion_fps"] = len(stat["intervals_ms"]) * SECOND / sum(stat["motion_span_ns"])
        values["motion_p95_ms"] = percentile(stat["intervals_ms"], .95)
        values["motion_max_ms"] = max(stat["intervals_ms"])
    values["system_idle_pct"] = rate(stat["idle_ticks"], stat["system_ticks"], 100)
    values["app_cpu_pct"] = rate(stat["app_ms"], stat["duration_ns"], 100 * MS)
    values["sampler_cpu_pct"] = rate(stat["sampler_ms"], stat["duration_ns"], 100 * MS)
    return values


def show(value, decimals=1):
    return "—" if value is None else f"{value:.{decimals}f}"


def summarize(session):
    trace, metrics, warnings = load(session)
    yield f"Slot {trace['slot']} · arm {trace['arm']} · uptime {trace['uptime_seconds']:.0f} s"
    if trace["uptime_seconds"] < 900:
        yield "**UNSTABLE** · printer uptime under 15 minutes."
    yield ""
    if not metrics:
        yield "No capture phase completed. See the runner log and any startup trace."
        return
    yield "| Scenario | n | Down → first FB ms med / p95 | Trigger → first FB ms med / p95 | Trigger → settle ms med / p95 (n) | App CPU ms / phase med / p95 | App / sampler / system idle % | Observed updates / phase med | Motion FPS | Motion interval ms p95 / max |"
    yield "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"
    for name, stat in metrics.items():
        scalar = scalar_metrics(stat)
        cpu = " / ".join(show(scalar[k]) for k in ("app_cpu_pct", "sampler_cpu_pct", "system_idle_pct"))
        intervals = f"{show(scalar.get('motion_p95_ms'))} / {show(scalar.get('motion_max_ms'))}"
        yield (f"| {name} | {len(stat['duration_ns'])} | {pair(stat['down_ms'])} | {pair(stat['first_ms'])} | "
               f"{pair(stat['settle_ms'])} ({len(stat['settle_ms'])}) | {pair(stat['app_ms'])} | {cpu} | "
               f"{show(scalar['observed'])} | {show(scalar.get('motion_fps'))} | {intervals} |")
    yield ""
    yield ("Trigger is release for taps, down for motion and the overlay update for live data. Settle is the last "
           "observed ROI change followed by at least 250 ms of quiet through phase end. CPU percentages use each "
           "full capture window. Motion FPS uses first-to-last motion update per gesture, through release. "
           "External-only updates are framebuffer change clusters within one nominal sample interval. "
           "p95 is nearest rank and is the maximum for n < 20.")
    if trace["instrumented"]:
        yield ""
        yield ("| Scenario | Full / partial n | Full refresh wall / CPU med / p95 ms | Full draw med / p95 ms | "
               "Partial refresh wall / CPU med / p95 ms | Render wall / CPU med / p95 ms (n) | "
               "Trigger → ROI flush start med / p95 ms | Release → expected render / refresh ready med / p95 ms | "
               "ROI frames unseen / FB changes unmatched |")
        yield "|---|---:|---:|---:|---:|---:|---:|---:|---:|"
        for name, stat in metrics.items():
            render = f"{pair(stat['render_wall_ms'])} · {pair(stat['render_cpu_ms'])} ({len(stat['render_cpu_ms'])})"
            ready = f"{pair(stat['input_to_render_ms'])} · {pair(stat['ready_ms'])}"
            yield (f"| {name} | {len(stat['full_cpu_ms'])} / {len(stat['partial_cpu_ms'])} | "
                   f"{pair(stat['full_wall_ms'])} · {pair(stat['full_cpu_ms'])} | {pair(stat['full_draw_ms'])} | "
                   f"{pair(stat['partial_wall_ms'])} · {pair(stat['partial_cpu_ms'])} | {render} | "
                   f"{pair(stat['first_flush_ms'])} | {ready} | {sum(stat['missed'])} / {sum(stat['unmatched'])} |")
        yield ""
        yield ("Full refreshes flush at least 192,000 pixels, summed across rectangles. Thread CPU time excludes "
               "scheduler wait. Flush timestamps come from LVGL callbacks and identify ROI overlap.")
    yield ""
    yield "| Scenario | Target Hz | Sample gap ms med / p95 | Max gap ms | gklib / mjpg_streamer / Moonraker CPU % |"
    yield "|---|---:|---:|---:|---:|"
    for name, stat in metrics.items():
        gaps = stat["gaps"]
        competitors = " / ".join(
            show(rate(stat[f"competitor_{name}_ms"], stat["duration_ns"], 100 * MS))
            if stat[f"competitor_{name}_ms"] else "—" for name in ("gklib", "mjpg_streamer", "moonraker")
        )
        yield (f"| {name} | {', '.join(map(str, sorted(set(stat['hz']))))} | {pair(gaps, MS)} | "
               f"{show(max(gaps) / MS if gaps else None)} | {competitors} |")
    yield ""
    yield ("Nominal framebuffer timestamp resolution is one sample period, with larger uncertainty on missed "
           "deadlines. LCD scanout and pixel response require optical measurement. "
           f"Cache files before / after warm-up / at end are "
           f"{trace['cache_counts']['before']} / {trace['cache_counts']['after_warmup']} / "
           f"{trace['cache_counts']['end']}.")
    if warnings:
        yield ""
        for warning in warnings:
            yield f"- {warning}"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("session", type=Path)
    args = parser.parse_args()
    print("\n".join(summarize(args.session)))


if __name__ == "__main__":
    main()
