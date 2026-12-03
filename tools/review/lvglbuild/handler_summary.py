# Per-step handler work: sum of wall/CPU ms of timer_handler calls >4 ms between step markers; max single call.
import sys, glob, os, statistics as st
d = sys.argv[1]
arms = {}
for f in sorted(glob.glob(os.path.join(d, "*_handler.tsv"))):
    arm = os.path.basename(f)[:-12]
    steps = {}; cur = None
    for line in open(f):
        p = line.split()
        if not p: continue
        if p[0] == "#":
            cur = p[1]; steps.setdefault(cur, [])
        elif cur:
            steps[cur].append((float(p[1]), float(p[2])))
    arms[arm] = steps
names = [n for n in next(iter(arms.values())) if n != "end"]
print("%-13s" % "step" + "".join("%28s" % a for a in arms))
print("%-13s" % "" + "".join("%28s" % "sumWall/sumCPU/maxWall ms" for a in arms))
for n in names:
    row = "%-13s" % n
    for a, s in arms.items():
        v = s.get(n, [])
        row += "%28s" % ("%.0f/%.0f/%.0f" % (sum(x[0] for x in v), sum(x[1] for x in v), max([x[0] for x in v] or [0])))
    print(row)
# group compare: stock* vs tuned*
def tot(prefix, key):
    vals = []
    for a, s in arms.items():
        if a.startswith(prefix):
            vals.append(sum(x[key] for n in names if n != "home" for x in s.get(n, [])))
    return vals
for pfx in ("stock", "tuned"):
    print(pfx, "total wall", [round(v) for v in tot(pfx, 0)], "total CPU", [round(v) for v in tot(pfx, 1)])
