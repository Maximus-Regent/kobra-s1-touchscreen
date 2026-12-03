"""Check LVGL exports and ARM record layouts against the installed binding."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

# The generated binding carries two layouts that differ from the stock ARM code.
# See results/stock-layout-evidence.txt and REPORT.md for the decoded offsets.
STOCK_DIGEST = "fe8fa09c0d1fb2fab57e72bed25db7181220b8f7e895295d989e451dcbcbf501"
STOCK_LAYOUTS = {
    "lv_font_fmt_txt_glyph_dsc_t": {
        "size": 16, "alignment": 4,
        "fields": {"bitmap_index": (0, -1), "adv_w": (4, -1), "box_w": (8, -1),
                   "box_h": (10, -1), "ofs_x": (12, -1), "ofs_y": (14, -1)},
    },
    "lv_thread_sync_t": {
        "size": 80, "alignment": 8,
        "fields": {"mutex": (0, -1), "cond": (24, -1), "v": (72, -1)},
    },
}


def invoke(*command, source=None):
    return subprocess.check_output(command, input=source, text=True)


def exports(path):
    symbols = {}
    for line in invoke("readelf", "--dyn-syms", "--wide", str(path)).splitlines():
        parts = line.split()
        if len(parts) < 8:
            continue
        _, _, size, kind, binding, visibility, section, name = parts[:8]
        if (kind in ("FUNC", "OBJECT") and binding in ("GLOBAL", "WEAK")
                and visibility in ("DEFAULT", "PROTECTED") and section != "UND"
                and name.startswith(("lv_", "tvg_"))):
            symbols[name] = (kind, int(size) if kind == "OBJECT" else None)
    return symbols


def types_in(ast):
    names = set()
    pending = [ast]
    while pending:
        node = pending.pop()
        if node.get("kind") == "TypedefDecl" and "name" in node:
            names.add(node["name"])
        if node.get("kind") == "RecordDecl" and "name" in node:
            names.add(node["tagUsed"] + " " + node["name"])
        pending.extend(node.get("inner", []))
    return names


def parse_probes(layout):
    key = None
    result = {}
    for line in layout.splitlines():
        if "|" not in line:
            continue
        left, right = line.split("|", 1)
        if right.startswith(" struct abi_probe_"):
            key = right.strip().split("_")[-1]
            result[key] = {"fields": {}}
        elif key is not None and right.startswith(" [sizeof="):
            size, align = re.search(r"sizeof=(\d+), align=(\d+)", right).groups()
            result[key].update(size=int(size), alignment=int(align))
            key = None
        elif key is not None and right.startswith("     ") and not right.startswith("      "):
            field = right.strip().split()[-1]
            match = re.fullmatch(r"\s*(\d+)(?::(\d+)-(\d+))?\s*", left)
            if not match:
                continue
            offset, first, last = match.groups()
            if first is None:
                result[key]["fields"][field] = (int(offset), -1)
            else:
                result[key]["fields"][field] = (int(offset) * 8 + int(first), int(last) - int(first) + 1)
    return result


def main(args):
    if hashlib.sha256(args.stock_library.read_bytes()).hexdigest() != STOCK_DIGEST:
        raise RuntimeError("Stock ELF digest changed. Reverify the two stock layouts before comparing.")
    old, new = exports(args.stock_library), exports(args.implementation)
    if not old or not new:
        raise RuntimeError("Could not read LVGL ELF exports")
    drift = {name: (old[name], new.get(name)) for name in old if old[name] != new.get(name)}
    print(f"Exports: {len(old)} stock, {len(new)} candidate, {len(drift)} mismatches.")
    for name, record in sorted(drift.items()):
        print(name, record)
    print(f"Additional exports: {', '.join(sorted(new.keys() - old.keys())) or 'none'}")

    work = Path(os.environ.get("LVGL_WORK", Path.home() / "lvglbuild-work")).resolve()
    flags = [
        os.environ.get("LVGL_CC", "clang-18"), "-target", "armv7a-unknown-linux-gnueabihf",
        f"--sysroot={work / 'sysroot'}", "-mcpu=cortex-a7", "-mfpu=neon-vfpv4",
        "-mfloat-abi=hard", "-fno-short-enums", "-DLV_CONF_INCLUDE_SIMPLE",
        "-nostdlibinc", "-isystem", str(work / "sysroot/usr/include"),
        "-I", str(work / args.mode), "-I", str(work / "lvgl-src"),
        "-x", "c", "-fsyntax-only",
    ]
    include = '#include "lvgl.h"\n#include "lvgl_private.h"\n'
    ast = json.loads(invoke(*flags, "-Xclang", "-ast-dump=json", "-", source=include))
    records = json.loads(args.cffi_layout.read_text())
    if len(records) != 70 or not STOCK_LAYOUTS.keys() <= records.keys():
        raise RuntimeError("Expected the complete 70-record table from the pinned ARM binding")
    selected = sorted(types_in(ast) & records.keys())
    skipped = sorted(records.keys() - set(selected))

    probe = include + "\n".join(
        f"struct abi_probe_{index} {{ {name} value; }};"
        for index, name in enumerate(selected)
    )
    layouts = parse_probes(invoke(*flags, "-Xclang", "-fdump-record-layouts-complete", "-", source=probe))
    errors = []
    for index, name in enumerate(selected):
        src = records[name]
        cc = layouts[str(index)]
        if name in STOCK_LAYOUTS:
            expected = STOCK_LAYOUTS[name]
            print(f"{name}: CFFI size {src['size']}; comparing with pinned stock ARM size {expected['size']}.")
            if cc != expected:
                errors.append(f"{name}: pinned stock layout {expected} vs {cc}")
            continue
        if (src["size"], src["alignment"]) != (cc["size"], cc["alignment"]):
            errors.append(f"{name} size/alignment: {src['size']}/{src['alignment']} vs {cc['size']}/{cc['alignment']}")
        src_fields = {}
        for field, spec in src["fields"].items():
            off, shift, size = spec["offset"], spec["bitshift"], spec["bitsize"]
            src_fields[field] = (off if size == -1 else off * 8 + shift, size)
        if src_fields != cc["fields"]:
            missing = sorted(src_fields.keys() - cc["fields"].keys())
            extra = sorted(cc["fields"].keys() - src_fields.keys())
            delta = {f: (src_fields[f], cc["fields"][f])
                     for f in src_fields.keys() & cc["fields"].keys() if src_fields[f] != cc["fields"][f]}
            errors.append(f"{name} fields: missing {missing}, additional {extra}, changed {delta}")

    stock_count = len(STOCK_LAYOUTS.keys() & set(selected))
    print(f"Complete CFFI records: {len(selected) - stock_count} checked against CFFI, "
          f"{stock_count} checked against stock ARM, {len(skipped)} absent.")
    print(f"Absent: {', '.join(skipped) or 'none'}")
    for error in errors:
        print(error)
    print(f"Record layout mismatches: {len(errors)}")
    return bool(drift or errors or skipped)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stock_library", type=Path)
    parser.add_argument("implementation", type=Path)
    parser.add_argument("cffi_layout", type=Path)
    parser.add_argument("--mode", choices=("scalar", "tuned"), default="tuned")
    raise SystemExit(main(parser.parse_args()))
