# Dumps the installed binding's typedef kinds, enum values and function C types. No lv_init.
import json, sys
sys.path.insert(0, "/useremain/rinkhals/.current/opt/rinkhals/ui")
import lvgl
ffi, lib = lvgl.ffi, lvgl._lvgl
typedefs, structs, unions = ffi.list_types()
out = {"typedefs": {}, "enums": {}, "funcs": {}, "consts": {}}
for n in typedefs:
    try:
        t = ffi.typeof(n)
    except Exception as e:
        continue
    out["typedefs"][n] = [t.kind, t.cname]
    if t.kind == "enum":
        out["enums"][n] = t.elements
for n in dir(lib):
    try:
        v = getattr(lib, n)
    except Exception as e:
        out["funcs"][n] = "ERR " + str(e)[:80]
        continue
    if isinstance(v, int):
        out["consts"][n] = v
    else:
        try:
            out["funcs"][n] = ffi.typeof(v).cname
        except Exception as e:
            out["funcs"][n] = "ERR " + str(e)[:80]
print(json.dumps(out))
