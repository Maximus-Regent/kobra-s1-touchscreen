# Static-asserts every binding enum value / constant / function type against the tuned build headers.
import json, re, subprocess, os, sys
W = os.path.expanduser("~/lvglbuild-work")
mode = sys.argv[1] if len(sys.argv) > 1 else "tuned"
d = json.load(open("cffi_dump.json"))
flags = ["clang-18", "-target", "armv7a-unknown-linux-gnueabihf", f"--sysroot={W}/sysroot",
         "-mcpu=cortex-a7", "-mfloat-abi=hard", "-fno-short-enums", "-DLV_CONF_INCLUDE_SIMPLE",
         "-nostdlibinc", "-isystem", f"{W}/sysroot/usr/include", "-I", f"{W}/{mode}", "-I", f"{W}/lvgl-src",
         "-x", "c", "-fsyntax-only", "-ferror-limit=0", "-w", "-"]
hdr = '#include "lvgl.h"\n#include "lvgl_private.h"\n'
def run(body):
    r = subprocess.run(flags, input=hdr + body, text=True, capture_output=True)
    return r.stderr
# 1) constants (enum elements and #define ints)
lines = []
names = []
for n, v in d["consts"].items():
    names.append(n)
    lines.append(f"#if defined({n}) || 1\nenum {{ chk_{len(names)} = sizeof(char[({n}) == ({v}) ? 1 : -1]) }};\n#endif")
err = run("\n".join(lines))
bad_c = sorted(set(re.findall(r"chk_(\d+)", err)))
und = sorted(set(re.findall(r"use of undeclared identifier '(\w+)'", err)))
print("consts checked", len(names), "value mismatches:", [names[int(i)-1] for i in bad_c if names[int(i)-1] not in und][:50])
print("consts undeclared in headers:", und[:50])
# 2) functions
def ctype(c):
    c = re.sub(r"struct (_?lv_\w+)", lambda m: "struct " + m.group(1), c)
    return c
lines = []; fn = []
for n, c in d["funcs"].items():
    if c.startswith("ERR"):
        continue
    fn.append(n)
    # cname like 'void(*)(struct _lv_obj_t *, int32_t)'; build a typedef via name substitution
    t = c.replace("(*)", f"(*T{len(fn)})", 1)
    lines.append(f"typedef {t};\n_Static_assert(__builtin_types_compatible_p(__typeof__(&{n}), T{len(fn)}), \"F{len(fn)}\");")
err = run("\n".join(lines))
badf = sorted(set(int(i) for i in re.findall(r'"F(\d+)"', err)))
undf = sorted(set(re.findall(r"use of undeclared identifier '(\w+)'", err)))
print("funcs checked", len(fn), "type mismatches", len(badf), "undeclared", len(undf), undf[:20])
other = [l for l in err.splitlines() if "error" in l and "static assertion" not in l and "undeclared" not in l]
print("other errors", len(other), other[:10])
json.dump({"bad_funcs": [(fn[i-1], d["funcs"][fn[i-1]]) for i in badf]}, open(f"sig-{mode}.json", "w"), indent=0)
