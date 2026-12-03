# Dumps the installed binding's typedef kinds, enum values and function C types. No lv_init.
import hashlib
import json
from pathlib import Path
import sys

# Reviewer capture of the binding on the ARM printer. Use it on the host only
# with the exact binding source it describes.
if len(sys.argv) == 3 and sys.argv[1] == '--snapshot':
    snapshot = Path(__file__).with_name('cffi_dump.json').read_bytes()
    with open(sys.argv[2], 'rb') as binding:
        digest = hashlib.file_digest(binding, 'sha256').hexdigest()
    if digest != '158aa37f65566a85805392d0732a4aace7763605f38aba1413a9b158214dc2a8':
        sys.exit('Stock binding differs from the ARM ABI snapshot')
    if hashlib.sha256(snapshot).hexdigest() != '232674557aea0e43fbe3eebe4b9ce4269bc1a22e28837c106114f6ceddb7ff94':
        sys.exit('Unexpected ARM ABI snapshot checksum')
    sys.stdout.buffer.write(snapshot)
    sys.exit()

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
