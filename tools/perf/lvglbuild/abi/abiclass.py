# Compare ABI register class of every binding function's params/return against tuned (or given) headers.
import hashlib
import json, re, subprocess, os, sys
W = os.path.realpath(os.environ.get("LVGL_WORK", os.path.expanduser("~/lvglbuild-work")))
mode = sys.argv[1] if len(sys.argv) > 1 else "tuned"
d = json.load(open("cffi_dump.json"))
flags = ["clang-18", "-target", "armv7a-unknown-linux-gnueabihf", f"--sysroot={W}/sysroot",
         "-mcpu=cortex-a7", "-mfloat-abi=hard", "-fno-short-enums", "-DLV_CONF_INCLUDE_SIMPLE",
         "-nostdlibinc", "-isystem", f"{W}/sysroot/usr/include", "-I", f"{W}/{mode}", "-I", f"{W}/lvgl-src",
         "-x", "c", "-fsyntax-only", "-w", "-Xclang", "-ast-dump=json", "-Xclang", "-ast-dump-filter=lv_", "-"]
want = {n for n, c in d["funcs"].items() if not c.startswith("ERR")}
out = subprocess.run(flags, input='#include "lvgl.h"\n#include "lvgl_private.h"\n',
                     text=True, stdout=subprocess.PIPE, check=True).stdout
# -ast-dump-filter prints a sequence of JSON objects; split them
dec = json.JSONDecoder(); i = 0; decls = {}
while i < len(out):
    while i < len(out) and out[i] in " \n\r\t": i += 1
    if i >= len(out): break
    if out[i] != "{":
        j = out.find("\n{", i); 
        if j < 0: break
        i = j + 1; continue
    obj, i = dec.raw_decode(out, i)
    if obj.get("kind") in ("FunctionDecl", "VarDecl") and obj.get("name") in want and obj["name"] not in decls:
        decls[obj["name"]] = obj
INTS = {"int","unsigned int","char","signed char","unsigned char","short","unsigned short","_Bool","bool","long","unsigned long",
        "int8_t","uint8_t","int16_t","uint16_t","int32_t","uint32_t","size_t","intptr_t","uintptr_t","ssize_t","wchar_t"}
def cls_c(qt):
    q = qt.get("desugaredQualType", qt["qualType"])
    q = re.sub(r"\b(const|volatile)\b", "", q).strip()
    if "*" in q or "[" in q: return "ptr"
    if q in ("float",): return "f32"
    if q in ("double",): return "f64"
    if q in ("long long", "unsigned long long", "int64_t", "uint64_t"): return "i64"
    if q.startswith("enum ") or q in INTS: return "i32"
    if q == "void": return "void"
    if q.startswith("struct ") or q.startswith("union "): return "rec:" + q.split()[-1].lstrip("_")
    return "?" + q
TD = d["typedefs"]
def cls_ffi(t):
    t = t.strip()
    if "*" in t or "[" in t: return "ptr"
    for _ in range(5):
        if t in TD and TD[t][0] == "primitive": t = TD[t][1]; break
        if t in TD and TD[t][0] == "enum": return "i32"
        if t in TD and TD[t][0] in ("struct", "union"): return "rec:" + TD[t][1].split()[-1].lstrip("_")
        break
    if t == "float": return "f32"
    if t == "double": return "f64"
    if t in ("long long", "unsigned long long", "int64_t", "uint64_t"): return "i64"
    if t in INTS or t.startswith("enum "): return "i32"
    if t == "void": return "void"
    if t.startswith("struct ") or t.startswith("union "): return "rec:" + t.split()[-1].lstrip("_")
    return "?" + t
def split_args(s):
    depth = 0; cur = ""; res = []
    for ch in s:
        if ch == "," and depth == 0: res.append(cur); cur = ""; continue
        if ch in "(": depth += 1
        if ch in ")": depth -= 1
        cur += ch
    if cur.strip(): res.append(cur)
    return res
mism = []; missing = []
for n in sorted(want):
    c = d["funcs"][n]
    m = re.match(r"^([^()]*?)\(\*\)\((.*)\)$", c)
    if not m: missing.append(n + " (cname " + c + ")"); continue
    ret, args = m.group(1), split_args(m.group(2))
    f_ret = cls_ffi(ret); f_args = [cls_ffi(a) for a in args if a.strip() != "void" and a.strip() != "..."]
    decl = decls.get(n)
    if not decl: missing.append(n); continue
    ret_c = decl["type"]["qualType"]
    rq = ret_c[:ret_c.index("(")].strip()
    c_ret = cls_c({"qualType": rq})
    parms = [x for x in decl.get("inner", []) if x.get("kind") == "ParmVarDecl"]
    c_args = [cls_c(p["type"]) for p in parms]
    if ("..." in c) != decl.get("variadic", False):
        raise SystemExit(f"Variadic ABI drift: {n}")
    if (f_ret, f_args) != (c_ret, c_args):
        mism.append((n, c, f"cffi {f_ret} {f_args}", f"hdr {c_ret} {c_args}"))
complex_declarators = {
    "lv_event_dsc_get_cb", "lv_group_get_edge_cb", "lv_group_get_focus_cb", "lv_indev_get_read_cb",
    "lv_color_filter_shade", "lv_font_default", "lv_font_montserrat_14", "lv_tree_node_class",
}
if {item.split()[0] for item in missing} != complex_declarators:
    raise SystemExit(f"Unexpected unclassified bindings: {missing}")

# Check complete declaration types, including pointees and nested callbacks,
# against the separately pinned stock-compatible scalar headers.
signatures = {}
for name, decl in sorted(decls.items()):
    params = [param["type"] for param in decl.get("inner", []) if param.get("kind") == "ParmVarDecl"]
    types = [decl["type"], *params]
    signatures[name] = [decl["kind"], [t.get("desugaredQualType", t["qualType"]) for t in types]]
if signatures.keys() != want:
    raise SystemExit(f"Missing declarations: {sorted(want - signatures.keys())}")
digest = hashlib.sha256(json.dumps(signatures, sort_keys=True).encode()).hexdigest()
if digest != "2dc38535102e33dcd363853fc04bd0cfc48426e42b0fd21502c9db4e5dbde5c1":
    raise SystemExit(f"ARM declaration types differ from the stock-compatible headers: {digest}")
print("ARM declaration types SHA-256:", digest)
print("functions compared:", len(want) - len(missing), "callback getters and data:", len(missing))
print("ABI-class mismatches:", len(mism))
for x in mism: print(" ", x[0], "|", x[2], "|", x[3])
