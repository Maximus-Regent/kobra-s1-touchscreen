"""Reviewer analysis of a bench session: decompose latencies, settle time, frame gaps."""
import csv, json, sys, statistics as st
from pathlib import Path
s = Path(sys.argv[1])
tr = json.loads((s / "external.json").read_text())
ev = {}
p = s / "perf.csv"
if p.exists():
    for row in csv.reader(p.open()):
        if row[0] in ("frame", "render", "handler", "tick"):
            ev.setdefault(row[0], []).append((int(row[1]), int(row[2]), row[3:]))
MS = 1e6
def med(v): return f"{st.median(v):.0f}" if v else "-"
rows = {}
for ph in tr["phases"]:
    inp = {n: t for t, n, _ in ph["inputs"] if n in ("down", "up")}
    ch = [t for t, _ in ph["changes"]]
    d, u = inp.get("down"), inp.get("up")
    key = ph["scenario"]
    r = rows.setdefault(key, {"up_first": [], "up_last": [], "up_rstart": [], "render": [], "rend_firstfr": [], "fr_complete": [], "nch": [], "gapmax": [], "frames": []})
    r["nch"].append(len(ch))
    r["gapmax"].append(max(ph["sample_gaps_ns"]) / MS if ph["sample_gaps_ns"] else 0)
    if u is None:
        continue
    after = [t for t in ch if t >= u]
    if after:
        r["up_first"].append((after[0] - u) / MS)
        r["up_last"].append((after[-1] - u) / MS)
    rends = [e for e in ev.get("render", []) if e[0] >= d and e[0] < ph["end_ns"]]
    if rends:
        r0 = rends[0]
        r["up_rstart"].append((r0[0] - u) / MS)
        r["render"].append((r0[1] - r0[0]) / MS)
        frs = [f for f in ev.get("frame", []) if f[0] >= r0[1] and f[1] < ph["end_ns"]]
        if frs:
            r["rend_firstfr"].append((frs[0][0] - r0[1]) / MS)
            big = [f for f in frs if int(f[2][1]) >= 300000]
            if big:
                r["fr_complete"].append((big[0][1] - u) / MS)
    if key in ("hold", "swipe"):
        frs = [f[1] for f in ev.get("frame", []) if d <= f[1] < u]
        r["frames"].append([round((b - a) / MS) for a, b in zip(frs, frs[1:])])
        r.setdefault("first_frame_after_down", []).append(round((frs[0] - d) / MS) if frs else None)
        r.setdefault("ext_gaps", []).append([round((b - a) / MS) for a, b in zip([t for t in ch if d <= t < u], [t for t in ch if d <= t < u][1:])])
for k, r in rows.items():
    print(f"== {k}: n={len(r['nch'])} changes/phase={r['nch']} max sample gap/phase={[round(g) for g in r['gapmax']]}")
    for m in ("up_first", "up_last", "up_rstart", "render", "rend_firstfr", "fr_complete"):
        if r[m]:
            print(f"   {m:13s} med {med(r[m])}  all {[round(x) for x in r[m]]}")
    if r["frames"]:
        print("   in-app frame intervals during hold:", r["frames"])
        print("   first frame after down ms:", r["first_frame_after_down"])
        print("   external change intervals during hold:", r["ext_gaps"])
h = [e for e in ev.get("handler", [])]
if h:
    hs = sorted(e[1] - e[0] for e in h)
    print("handler calls", len(h), "max ms", hs[-1] / MS)
