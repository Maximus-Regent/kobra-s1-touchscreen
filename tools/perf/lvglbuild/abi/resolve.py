import re, subprocess, os, sys
from pathlib import Path

W = os.path.realpath(os.environ.get("LVGL_WORK", os.path.expanduser("~/lvglbuild-work"))); mode = sys.argv[1]
txt = open(f"abiclass-{mode}.txt").read()
names = sorted(set(re.findall(r"\?(\w+)", txt)))
body = '#include "lvgl.h"\n#include "lvgl_private.h"\n' + "\n".join(
    f"enum {{ zz_{n} = __builtin_classify_type(*({n}*)0)*1000 + sizeof({n}) }};" for n in names)
flags = ["clang-18", "-target", "armv7a-unknown-linux-gnueabihf", f"--sysroot={W}/sysroot", "-mcpu=cortex-a7",
         "-mfloat-abi=hard", "-fno-short-enums", "-DLV_CONF_INCLUDE_SIMPLE", "-nostdlibinc", "-isystem",
         f"{W}/sysroot/usr/include", "-I", f"{W}/{mode}", "-I", f"{W}/lvgl-src", "-x", "c", "-fsyntax-only", "-w",
         "-Xclang", "-ast-dump=json", "-Xclang", "-ast-dump-filter=zz_", "-"]
out = subprocess.run(flags, input=body, text=True, stdout=subprocess.PIPE, check=True).stdout
vals = dict(re.findall(r'"name": "zz_(\w+)".*?"value": "(\d+)"', out, re.S))
# classify_type: 1 int, 3 enum, 5 pointer, 8 real, 12 record, 13 union, 4 bool
def cl(v):
    k, sz = divmod(int(v), 1000)
    return {1: "i64" if sz == 8 else "i32", 3: "i32", 4: "i32", 5: "ptr", 8: "f32" if sz == 4 else "f64"}.get(k, f"rec{sz}")
res = {n: cl(vals[n]) for n in names if n in vals}
unresolved = [n for n in names if n not in vals]
if unresolved:
    sys.exit(f"Unresolved ABI classes: {unresolved}")
real = []
for line in txt.splitlines()[3:]:
    n, f, h = [x.strip() for x in line.split("|")]
    h2 = re.sub(r"\?(\w+)", lambda m: res.get(m.group(1), "?" + m.group(1)), h)
    f2 = re.sub(r"rec:\w+", lambda m: "REC", f[5:]); h3 = re.sub(r"rec\d+|rec:\w+", "REC", h2[4:])
    if f2.replace("'", "") != h3.replace("'", ""):
        real.append(f"{n} | {f} | {h2}")
print("true ABI-class mismatches:", len(real)); print("\n".join(real))
expected = Path(__file__).with_name("stock-precise-mismatches.txt").read_text().splitlines()
if real != expected:
    sys.exit("ABI-class differences no longer match the twelve known stock binding mismatches")
