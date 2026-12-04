"""Bake-time 6-bit ordered dither for the panel glass (2026-12-02).

blender -b --python dither6.py -- --dir ../device/kobra_printer_master     (or ../device/ace_master)

The plane is XRGB8888, but the DPI bus is RGB666 (`RGB666_1X18`, kernel track's DRM dump). Whether the VOP
truncates or dithers down is unknown. So every colour channel of the opaque imagery is put on an exact 6-bit
level q, encoded as (q << 2) | (q >> 4):
  * truncation keeps it (v >> 2 == q);
  * rounding keeps it (round(v * 63 / 255) == q);
so there is never a second dither, and smooth gradients (lid, floor pool, plate) use the existing 4x4 Bayer threshold for turntables and ranked high-pass noise for ACE stills.  Exact black stays exactly 0 (the UI's field is pure #000).

Applied to: the base frames (both light variants) or the ACE base, and the RGB of the NORMAL-blended patches
(strand / empty-bay), with the Bayer phase taken from the patch's position in the frame, so a fully opaque patch
pixel lands on the same lattice as the base it replaces.  Tint masks, LEDs and alpha stay linear: the runtime
blend makes new values anyway.

Run it on the masters after rendering and before pack_device.py (build_all.sh does).  Idempotent: the manifest
records "dither6" and a second run is a no-op.  Prints the zlib size change of the layers it touched (encoded as
the packer does: XRGB8888 level 6 for bases, ARGB8888 level 9 for patches).
"""
import sys, os, json, zlib, argparse

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np

BAYER4 = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]], dtype=np.float64)


def ordered6(a, x0=0, y0=0):
    """uint8 (H, W, 3|4) -> the same with every RGB channel on an exact 6-bit level, (q<<2)|(q>>4).
    q = floor(v * 63/255 + b), b = the Bayer threshold (k + 0.5)/16 at frame position (x0 + x, y0 + y):
    the mean of q over the 4x4 cell equals v * 63/255, and v = 0 always gives q = 0."""
    h, w = a.shape[:2]
    out = a.copy()
    lv = a[..., :3].astype(np.float64) * (63.0 / 255.0)
    out[..., :3] = quantize6(lv, bayer_threshold(w, h, x0, y0))
    return out


def bayer_threshold(w, h, x0=0, y0=0):
    rows = (np.arange(h) + y0)[:, None] % 4
    cols = (np.arange(w) + x0)[None, :] % 4
    return (BAYER4[rows, cols] + 0.5) / 16.0


def noise_threshold(w, h):
    """Use the ranks of high-pass noise to give each threshold equal weight."""
    rng = np.random.Generator(np.random.PCG64(1234))
    white = rng.integers(0, 1 << 24, size=(h, w), dtype=np.int64)
    high = 4 * white - np.roll(white, 1, 0) - np.roll(white, -1, 0)
    high -= np.roll(white, 1, 1) + np.roll(white, -1, 1)
    order = np.argsort(high.ravel(), kind="stable")
    ranks = np.empty(high.size, dtype=np.int64)
    ranks[order] = np.arange(high.size)
    return (ranks.reshape(h, w) + 0.5) / ranks.size


def quantize6(levels, threshold):
    q = np.clip(np.floor(levels + threshold[..., None]), 0, 63).astype(np.uint8)
    return (q << 2) | (q >> 4)


def _z(a, level):
    """Bytes as the packer encodes them: BGRX/BGRA, zlib."""
    h, w = a.shape[:2]
    o = np.zeros((h, w, 4), np.uint8)
    o[..., 0], o[..., 1], o[..., 2] = a[..., 2], a[..., 1], a[..., 0]
    if a.shape[2] == 4:
        o[..., 3] = a[..., 3]
    return len(zlib.compress(o.tobytes(), level))


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--dir", required=True)
    p.add_argument("--dry", action="store_true", help="measure only, write nothing")
    A = p.parse_known_args(argv)[0]
    import post
    d = os.path.abspath(A.dir)
    mp = os.path.join(d, "manifest.json")
    man = json.load(open(mp))
    if man.get("dither6"):
        print(f"[dither6] {d}: already dithered ({man['dither6'].get('method')}), nothing to do")
        return
    jobs = []                        # (file, x0, y0, zlib level)
    turntable = bool(man.get("frames"))
    if turntable:
        for fr in man["frames"]:
            for v in ("light_on", "light_off"):
                if v in fr:
                    jobs.append((fr[v], 0, 0, 6))
                    lay = fr.get("filament", {}).get(v, {})
                    if "patch" in lay:
                        r = lay["patch"]
                        jobs.append((r["file"], r["x"], r["y"], 9))
    else:
        jobs.append((man["base"], 0, 0, 6))
        for r in man.get("empty_patches", {}).values():
            jobs.append((r["file"], r["x"], r["y"], 9))
    threshold = None
    before = after = 0
    peak = 0
    for f, x0, y0, lvl in jobs:
        path = os.path.join(d, f)
        a = post.read_u8(path)
        if turntable:
            o = ordered6(a, x0, y0)
        else:
            h, w = a.shape[:2]
            if threshold is None:  # The first ACE job is the full base.
                threshold = noise_threshold(w, h)
            o = a.copy()
            o[..., :3] = quantize6(a[..., :3] * (63.0 / 255.0), threshold[y0:y0 + h, x0:x0 + w])
        before += _z(a, lvl)
        after += _z(o, lvl)
        peak = max(peak, int(o[..., :3].max()))
        if not A.dry:
            post.save_u8(path, o)
    pct = 100.0 * (after - before) / max(before, 1)
    print(f"[dither6] {d}: {len(jobs)} layers, zlib {before / 1e6:.2f} MB -> {after / 1e6:.2f} MB "
          f"({pct:+.1f} %), max channel {peak}{' (dry run)' if A.dry else ''}")
    if not A.dry:
        method = "bayer4x4, frame-anchored" if turntable else "ranked high-pass noise, frame-anchored"
        man["dither6"] = {"method": method, "encode": "(q<<2)|(q>>4)",
                          "layers": "bases + NORMAL patch RGB (masks / LEDs / alpha linear)",
                          "zlib_growth_pct": round(pct, 1)}
        json.dump(man, open(mp, "w"), indent=1)


if __name__ == "__main__":
    main()
