"""Pack the PNG master turntable into what the screen app ships (2026-12-02).

blender -b --python pack_device.py -- [--src ../device/kobra_printer_master] [--dst ../device/kobra_printer]
                                      [--frames 0,36]      (subset, for format samples)
blender -b --python pack_device.py -- --src ../device/ace_master --dst ../device/ace   (the ACE still)

Runs in Blender's Python (numpy + OpenImageIO only), so the whole model3d pipeline needs nothing but Blender.
Byte-identical to the panel benchmark's frame packer for the chosen format:

  light_on|light_off/fNNN.z   zlib(level 6) of XRGB8888 rows, bytes B,G,R,0xFF (LVGL 9 XRGB8888, little
                              endian), stride = width*4, no header.  Inflated straight into an lv_image_dsc_t.
  spool/sS_fNNN.a8.z          zlib(level 9) of the cropped 8-bit mask (w*h bytes, row-major, no header).
                              The runtime writes it into the alpha bytes of an ARGB8888 buffer pre-filled with
                              0xFF and draws it with image_recolor = slot colour, recolor_opa 255, ADDITIVE.
  spool/eRUN_fNNN.argb.z      zlib(level 9) of the cropped empty-bay patch as ARGB8888 (bytes B,G,R,A, straight
                              alpha, stride = w*4; RGB zeroed where A = 0). RUN = a run of adjacent empty slots
                              ("1".."4", "12", "23", "34", "123", "234", "1234"). Drawn as an LV_COLOR_FORMAT_ARGB8888
                              image, blend NORMAL, BEFORE the masks of the loaded slots.
  filament/{v}_patch_fNNN.argb.z   printer layout (the Home hero): per frame and light variant, the feed-tube
                              strand patch (ARGB8888, NORMAL, = the strand loaded with black filament) ...
  filament/{v}_mask_fNNN.a8.z     ... and its additive mask (recolour = active filament colour).  No filament
                              loaded: draw neither (the base frame shows the empty tube).
  display/{v}_gain_fNNN.a8.z     printer layout, r4: the printer's own display (tools/design3d/integ3d/home/DISPLAY-BAKE.md). Per frame and light
                              variant, the additive gain (zlib level 9 of w*h bytes) ...
  display/uv_fNNN.uv.z        ... and the texture coordinate of every pixel of the same rect (zlib level 9 of
                              w*h*2 bytes, u,v interleaved, row-major; one file shared by both variants).  The app
                              adds gain * statusface(u, v) after the filament layers.  No "display" key in a
                              frame = the display isn't visible there.
  ACE still (manifest without "frames"): base.z (XRGB8888), spool/sS.a8.z, spool/eRUN.argb.z, led/lS.a8.z,
                              same encodings; draw order in its manifest.
  manifest.json               the master manifest with file names swapped and format = "xrgb8888-zlib",
                              mask_format = "a8-zlib", empty_format = "argb8888-zlib", plus the packed size of
                              every file ("bytes": frames[i].bytes.light_on, masks/patches .bytes) and
                              "pack_id" = sha256 over every packed file (name + content).  The app validates
                              and fingerprints the pack from the manifest alone: no per-file stat at start-up
                              (~1,150 files would cost seconds cold on the printer's flash); a truncated or
                              corrupt file still fails its exact-length inflate and falls back.

Why not PNG on the panel: lodepng decode of a 320x428 frame costs ~30 ms median / 176 ms p90 on the A7 and
needs the image cache; raw XRGB8888 inflate is ~15-18 ms with a fixed two-bank buffer (RUNTIME-REPORT.md).
"""
import sys, os, json, zlib, argparse, shutil, hashlib
import numpy as np
import OpenImageIO as oiio

HERE = os.path.dirname(os.path.abspath(__file__))


def args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    p = argparse.ArgumentParser()
    p.add_argument("--src", default=os.path.join(HERE, "..", "device", "kobra_printer_master"))
    p.add_argument("--dst", default=os.path.join(HERE, "..", "device", "kobra_printer"))
    p.add_argument("--frames", default="", help="comma list of frame indices to pack (default: all)")
    return p.parse_known_args(argv)[0]


def u8(path, channels):
    cfg = oiio.ImageSpec()
    cfg.attribute("oiio:UnassociatedAlpha", 1)   # patches are STRAIGHT alpha: never let OIIO premultiply them
    a = oiio.ImageBuf(path, 0, 0, cfg).get_pixels(oiio.UINT8)
    if a is None or a.size == 0:
        raise ValueError(f"cannot read {path}")
    if a.ndim == 2:
        a = a[..., None]
    if channels == 1:
        return a[..., 0]
    if channels == 4:
        if a.shape[2] != 4:
            raise ValueError(f"{path} has no alpha channel")
        return a
    if a.shape[2] == 1:
        a = np.repeat(a, 3, axis=2)
    return a[..., :3]


def main():
    a = args()
    src, dst = os.path.abspath(a.src), os.path.abspath(a.dst)
    if src == dst:
        raise SystemExit("src and dst must differ")
    man = json.load(open(os.path.join(src, "manifest.json")))
    W, H = man["width"], man["height"]
    if os.path.isdir(dst):
        shutil.rmtree(dst)
    os.makedirs(dst)
    total = {"base": 0, "masks": 0, "patches": 0, "display": 0}
    uv_done = {}
    pid = hashlib.sha256(b"kobra-hero-pack-v1\0")

    def put(rel, blob):
        path = os.path.join(dst, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        open(path, "wb").write(blob)
        pid.update(rel.replace(os.sep, "/").encode() + b"\0" + hashlib.sha256(blob).digest())
        return len(blob)

    def xrgb(rel_png):
        rgb = u8(os.path.join(src, rel_png), 3)
        if rgb.shape[:2] != (H, W):
            raise ValueError(f"{rel_png} is {rgb.shape[1]}x{rgb.shape[0]}, expected {W}x{H}")
        px = np.empty((H, W, 4), np.uint8)
        px[..., :3] = rgb[..., ::-1]
        px[..., 3] = 255
        rel = os.path.splitext(rel_png)[0] + ".z"
        n = put(rel, zlib.compress(px.tobytes(), 6))
        total["base"] += n
        return rel.replace(os.sep, "/"), n

    def a8(m):                          # m: {"file", "x", "y", "w", "h"} -> packed in place
        g = u8(os.path.join(src, m["file"]), 1)
        if g.shape != (m["h"], m["w"]):
            raise ValueError(f"{m['file']} does not match its mask rect")
        rel = os.path.splitext(m["file"])[0] + ".a8.z"
        m["bytes"] = put(rel, zlib.compress(np.ascontiguousarray(g).tobytes(), 9))
        total["masks"] += m["bytes"]
        m["file"] = rel.replace(os.sep, "/")

    def argb(e):
        px = u8(os.path.join(src, e["file"]), 4)
        if px.shape[:2] != (e["h"], e["w"]):
            raise ValueError(f"{e['file']} does not match its patch rect")
        out = np.zeros((e["h"], e["w"], 4), np.uint8)
        out[..., :3] = px[..., 2::-1]
        out[..., 3] = px[..., 3]
        out[px[..., 3] == 0] = 0
        rel = os.path.splitext(e["file"])[0] + ".argb.z"
        e["bytes"] = put(rel, zlib.compress(out.tobytes(), 9))
        total["patches"] += e["bytes"]
        e["file"] = rel.replace(os.sep, "/")

    def uvz(e):                         # raw u,v bytes (master) -> zlib, shared by both variants
        if e["file"] not in uv_done:
            raw = open(os.path.join(src, e["file"]), "rb").read()
            if len(raw) != e["w"] * e["h"] * 2:
                raise ValueError(f"{e['file']} does not match its uv rect")
            rel = os.path.splitext(e["file"])[0] + ".uv.z"
            n = put(rel, zlib.compress(raw, 9))
            total["display"] += n
            uv_done[e["file"]] = (rel.replace(os.sep, "/"), n)
        e["file"], e["bytes"] = uv_done[e["file"]]

    def gain(e):
        before = total["masks"]
        a8(e)
        total["display"] += total["masks"] - before
        total["masks"] = before

    if "frames" in man:                 # turntable (printer hero; legacy combo)
        if a.frames:
            keep = [int(x) for x in a.frames.split(",")]
            man["frames"] = [man["frames"][i] for i in keep]
            man["sample_of_frames"] = keep
        for fr in man["frames"]:
            for v in ("light_on", "light_off"):
                fr[v], n = xrgb(fr[v])
                fr.setdefault("bytes", {})[v] = n
            for m in fr.get("spool_masks", {}).values():
                a8(m)
            for e in fr.get("empty_patches", {}).values():
                argb(e)
            for lay in fr.get("filament", {}).values():
                if "patch" in lay:
                    argb(lay["patch"])
                if "mask" in lay:
                    a8(lay["mask"])
            for v in ("light_on", "light_off"):
                lay = (fr.get("display") or {}).get(v)
                if lay:
                    gain(lay["gain"])
                    uvz(lay["uv"])
    else:                               # ACE still
        man["base"], man["base_bytes"] = xrgb(man["base"])
        for m in man.get("spool_masks", {}).values():
            a8(m)
        for e in man.get("empty_patches", {}).values():
            argb(e)
        for m in man.get("leds", {}).values():
            a8(m)
    man["format"] = "xrgb8888-zlib"
    man["mask_format"] = "a8-zlib"
    man["patch_format"] = "argb8888-zlib"
    man["formats"] = {
        "xrgb8888-zlib": "zlib(level 6) of XRGB8888 rows (B,G,R,0xFF), stride = width*4, no header",
        "a8-zlib": ("zlib(level 9) of the cropped 8-bit mask (w*h bytes); the runtime expands it into the alpha "
                    "of an ARGB8888 buffer pre-filled with 0xFF, recolour = the colour, recolor_opa 255, ADDITIVE"),
        "argb8888-zlib": ("zlib(level 9) of the cropped patch as ARGB8888 (B,G,R,A, straight alpha, RGB = 0 where "
                          "A = 0), blend NORMAL, drawn before the masks")}
    if any("display" in fr for fr in man.get("frames", [])):
        man["display_format"] = {"gain": "a8-zlib (w*h bytes)",
                                 "uv": "zlib(level 9) of w*h*2 bytes, u,v interleaved, row-major, 0..255"}
    if "spool_tint" in man:             # legacy combo keys, kept for the old runtime
        man["empty_format"] = "argb8888-zlib"
        man["spool_tint"]["mask_format"] = man["formats"]["a8-zlib"]
        man["spool_tint"]["empty_format"] = man["formats"]["argb8888-zlib"]
    man["pack_id"] = pid.hexdigest()
    man["packed_from"] = os.path.relpath(src, dst).replace(os.sep, "/")
    json.dump(man, open(os.path.join(dst, "manifest.json"), "w"), indent=1)
    n = len(man.get("frames", [None]))
    print(f"[pack] {n} frame(s)  base {total['base'] / 1e6:.2f} MB  masks {total['masks'] / 1e6:.2f} MB  "
          f"patches {total['patches'] / 1e6:.2f} MB  display {total['display'] / 1e6:.2f} MB  -> {dst}")


main()
