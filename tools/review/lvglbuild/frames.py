import re, subprocess, os, sys
W = os.path.expanduser("~/lvglbuild-work")
def frames(so):
    out = subprocess.run(["arm-linux-gnueabihf-objdump", "-d", "--no-show-raw-insn", so], capture_output=True, text=True).stdout
    res = {}; cur = None; n = 0
    for line in out.splitlines():
        m = re.match(r"^[0-9a-f]+ <([^>]+)>:", line)
        if m: cur = m.group(1); res[cur] = 0; n = 0; continue
        if cur is None: continue
        n += 1
        if n > 40: continue
        m = re.search(r"\tsub\s+sp, sp, #(\d+)", line)
        if m: res[cur] += int(m.group(1))
        m = re.search(r"\t(push|stmdb\s+sp!,)\s*\{([^}]*)\}", line)
        if m: res[cur] += 4 * len(m.group(2).split(","))
        m = re.search(r"\tvpush\s*\{d(\d+)(?:-d(\d+))?\}", line)
        if m: a = int(m.group(1)); b = int(m.group(2) or a); res[cur] += 8 * (b - a + 1)
    return res
s = frames(f"{W}/stock/lvgl-arm-linux-uclibc.so"); t = frames(f"{W}/tuned/lvgl-arm-linux-uclibc.so")
print("largest tuned frames:")
for k, v in sorted(t.items(), key=lambda x: -x[1])[:25]:
    print(f"  {v:6d}  stock {s.get(k,'-')!s:>6}  {k}")
print("biggest growth (tuned - stock, both present):")
for k, v in sorted(((k, t[k] - s[k]) for k in t if k in s), key=lambda x: -x[1])[:25]:
    print(f"  +{v:5d}  stock {s[k]:6d} tuned {t[k]:6d}  {k}")
