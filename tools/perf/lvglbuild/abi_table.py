"""Print ARM cffi record layouts from the installed binding without initializing LVGL."""

import json
import sys

sys.path.insert(0, "/useremain/rinkhals/.current/opt/rinkhals/ui")
import lvgl

ffi = lvgl.ffi
typedefs, structs, unions = ffi.list_types()
records = {}
types = (
    [name for name in typedefs if name.startswith("lv_")]
    + ["struct " + name for name in structs if name.startswith("_lv_")]
    + ["union " + name for name in unions if name.startswith("_lv_")]
)
for name in sorted(types):
    record = ffi.typeof(name)
    if record.kind not in ("struct", "union") or record.fields is None:
        continue
    fields = {}
    for field_name, field in record.fields:
        fields[field_name] = {
            "offset": field.offset,
            "bitshift": field.bitshift,
            "bitsize": field.bitsize,
        }

    records[name] = {
        "size": ffi.sizeof(record),
        "alignment": ffi.alignof(record),
        "fields": fields,
    }

print(json.dumps(records, indent=2))
