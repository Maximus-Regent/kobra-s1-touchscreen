import json, sys
tr = json.load(open(sys.argv[1]))
P = 1e9 / tr["sample_hz"]
for ph in tr["phases"]:
    inp = {n: t for t, n, _ in ph["inputs"] if n in ("down", "up")}
    if "down" not in inp or not ph["changes"]:
        continue
    d = inp["down"]; c = [t for t, _ in ph["changes"] if t >= d]
    if not c: continue
    lat = (c[0] - d) / 1e6
    print(ph["scenario"], ph["action"], f"down->first {lat:.2f} ms = {lat*1e6/P:.2f} periods; input offset from phase start {(d-ph['start_ns'])/1e6:.2f} ms")
