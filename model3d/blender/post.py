"""Post-processing for device frames and stills (runs inside Blender's Python: numpy + OpenImageIO).

Pipeline for every frame (see README "Device frames"):
  1. Cycles renders at SS x the final size (supersampling), view transform applied, 16-bit PNG.
  2. Downsample in display space with Lanczos-3 (OIIO).  Display space, not linear light, because the
     runtime spool tint is ADDITIVE in display space: base + colour * mask must equal the downsampled
     composite, which only holds if base and masks are filtered in the same (display) space.
  3. Light unsharp mask (gaussian ~0.8 px, amount ~0.25) to restore micro-contrast lost to the film
     filter + denoiser; threshold keeps flat areas/noise untouched; no halos on black (undershoot clips).
  4. Highlight shoulder: display values above a knee (0.72) roll off smoothly to <= #D8 (0.847), so on the
     panel the white primary button (#F2F3F5) stays the brightest object (UI review H7); hue is kept
     (RGB scaled by the max-channel curve).  Midtones and shadows are untouched.
  5. Smooth toe to pure black + a static, frame-independent TPDF dither (+-1 LSB) before 8-bit
     quantisation, applied only in the dark range where 8-bit banding is visible (it fades out between
     24/255 and 64/255; elsewhere it would only cost ~10 % flash): exact #000 background, and no dither
     "sparkle" when frames change because every frame uses the same noise field.
  6. Bottom fade ending at a given row, so the floor reflection ends where the UI's content ends
     (screen y ~470) instead of running into the screen edge (UI review, Home).
"""
import struct

import numpy as np
import OpenImageIO as oiio

LSB = 1.0 / 255.0


def load(path):
    """Float RGB array (H, W, 3), display-referred 0..1."""
    buf = oiio.ImageBuf(path)
    a = buf.get_pixels(oiio.FLOAT)
    return np.ascontiguousarray(a[..., :3])


def _buf(arr):
    if arr.ndim == 2:          # OIIO needs an explicit channel axis (a 2-D array is mis-strided)
        arr = arr[..., None]
    h, w = arr.shape[:2]
    c = 1 if arr.ndim == 2 else arr.shape[2]
    spec = oiio.ImageSpec(w, h, c, oiio.FLOAT)
    b = oiio.ImageBuf(spec)
    b.set_pixels(oiio.ROI(0, w, 0, h, 0, 1, 0, c), np.ascontiguousarray(arr, dtype=np.float32))
    return b


def _arr(buf):
    a = buf.get_pixels(oiio.FLOAT)
    return a


def downsample(arr, w, h, filt="lanczos3"):
    if arr.shape[:2] == (h, w):
        return arr
    src = _buf(arr)
    c = 1 if arr.ndim == 2 else arr.shape[2]
    dst = oiio.ImageBufAlgo.resize(src, filtername=filt, roi=oiio.ROI(0, w, 0, h, 0, 1, 0, c))
    out = _arr(dst)
    if arr.ndim == 2:
        out = out[..., 0]
    return out


def unsharp(arr, sigma=0.8, amount=0.25, threshold=1.5 * LSB):
    """Classic unsharp mask on display values. threshold: ignore differences below it (noise/flat)."""
    if amount <= 0:
        return arr
    src = _buf(arr)
    # OIIO's gaussian 'width' is the full filter width; ~ 4*sigma covers the kernel
    blur = _arr(oiio.ImageBufAlgo.convolve(src, oiio.ImageBufAlgo.make_kernel("gaussian", 4 * sigma, 4 * sigma)))
    if arr.ndim == 2:
        blur = blur[..., 0]
    d = arr - blur
    d = np.where(np.abs(d) < threshold, 0.0, d)
    return arr + amount * d


_NOISE = {}


def tpdf(h, w, c=3, seed=1234):
    """Static triangular-PDF noise in [-1, 1] LSB, identical for every frame of a given size."""
    k = (h, w, c, seed)
    if k not in _NOISE:
        rng = np.random.default_rng(seed)
        _NOISE[k] = (rng.random((h, w, c)) - rng.random((h, w, c))).astype(np.float32)
    return _NOISE[k]


def toe(arr, lo=0.6 * LSB, hi=3.0 * LSB):
    """Multiply by a smoothstep that is 0 at/below `lo` and 1 above `hi`: near-black -> exact black,
    with a C1-smooth transition (no visible contour where the floor fade meets the background)."""
    m = arr.max(axis=-1, keepdims=True) if arr.ndim == 3 else arr
    t = np.clip((m - lo) / (hi - lo), 0.0, 1.0)
    s = t * t * (3 - 2 * t)
    return arr * s, s


def bottom_fade(arr, px, end=None):
    """Fade to black with a smoothstep over the `px` rows above row `end` (default: the frame bottom);
    rows at/below `end` are black.  The floor reflection never hits an edge hard."""
    if px <= 0:
        return arr
    h = arr.shape[0]
    end = h if end is None else min(h, end)
    y = np.arange(h, dtype=np.float32)
    t = np.clip((end - 1 - y) / float(px), 0.0, 1.0)
    f = t * t * (3 - 2 * t)
    return arr * (f[:, None, None] if arr.ndim == 3 else f[:, None])


def side_fade(arr, px):
    """Smoothstep to black over the `px` columns at the left and right frame edges.  For stills whose floor
    pool / reflection is wider than the frame (the ACE): the frame edge then never shows as a box against the
    UI's pure-black field.  Keep `px` outside the product's silhouette."""
    if px <= 0:
        return arr
    w = arr.shape[1]
    x = np.arange(w, dtype=np.float32)
    t = np.clip(np.minimum(x, w - 1 - x) / float(px), 0.0, 1.0)
    f = t * t * (3 - 2 * t)
    return arr * (f[None, :, None] if arr.ndim == 3 else f[None, :])


def shoulder(arr, knee=0.72, peak=216.0 / 255.0):
    """Soft highlight roll-off on the max channel: identity below `knee`, C1-continuous exponential
    shoulder above it that approaches `peak` (never exceeds it).  RGB scaled together (hue kept)."""
    if peak >= 1.0:
        return arr
    m = arr.max(axis=-1, keepdims=True)
    r = peak - knee
    mm = np.where(m > knee, knee + r * (1.0 - np.exp(-(m - knee) / r)), m)
    return arr * np.where(m > 1e-6, mm / np.maximum(m, 1e-6), 1.0)


def quantize(arr, dither=True, seed=1234, dark_lo=24 * LSB, dark_hi=64 * LSB):
    """Float display values -> uint8 with static TPDF dither in the dark range, black stays exactly 0."""
    a, s = toe(arr)
    if dither:
        n = tpdf(a.shape[0], a.shape[1], a.shape[2] if a.ndim == 3 else 1, seed)
        n = n if a.ndim == 3 else n[..., 0]
        m = a.max(axis=-1, keepdims=True) if a.ndim == 3 else a
        t = np.clip((m - dark_lo) / (dark_hi - dark_lo), 0.0, 1.0)
        w = 1.0 - t * t * (3 - 2 * t)          # 1 in the darks, 0 from dark_hi up
        a = a + n * LSB * s * w
    q = np.clip(np.floor(a * 255.0 + 0.5), 0, 255).astype(np.uint8)
    if q.ndim == 3:
        q[(arr.max(axis=-1) <= 0.6 * LSB)] = 0
    return q


def read_u8(path):
    """uint8 (H, W, C) exactly as stored in the file: RGBA stays STRAIGHT alpha (OIIO would otherwise premultiply
    on read).  Use this for every RGBA master (patches); PIL reads the same values."""
    cfg = oiio.ImageSpec()
    cfg.attribute("oiio:UnassociatedAlpha", 1)
    a = oiio.ImageBuf(path, 0, 0, cfg).get_pixels(oiio.UINT8)
    if a is None or a.size == 0:
        raise ValueError(f"cannot read {path}")
    return a if a.ndim == 3 else a[..., None]


def save_u8(path, q, compression=9):
    if q.ndim == 2:            # OIIO needs an explicit channel axis (a 2-D array is mis-strided)
        q = q[..., None]
    h, w = q.shape[:2]
    c = 1 if q.ndim == 2 else q.shape[2]
    spec = oiio.ImageSpec(w, h, c, oiio.UINT8)
    spec.attribute("png:compressionLevel", compression)
    if c == 4:                 # our RGBA is STRAIGHT alpha: without this OIIO assumes premultiplied input and
        spec.attribute("oiio:UnassociatedAlpha", 1)   # divides RGB by alpha (clamped) when writing the PNG
    o = oiio.ImageOutput.create(path)
    o.open(path, spec)
    o.write_image(np.ascontiguousarray(q))
    o.close()


def strip_png_metadata(path):
    """Drop text and EXIF (including XMP) without changing the PNG pixel data."""
    with open(path, "rb") as stream:
        png = stream.read()
    signature = b"\x89PNG\r\n\x1a\n"
    if not png.startswith(signature):
        raise ValueError(f"{path} is not a PNG")
    chunks = [signature]
    offset = len(signature)
    while offset < len(png):
        if len(png) - offset < 12:
            raise ValueError(f"{path} has a truncated PNG chunk header")
        size, kind = struct.unpack_from(">I4s", png, offset)
        end = offset + size + 12
        if end > len(png):
            raise ValueError(f"{path} has a truncated PNG chunk")
        if kind not in (b"tEXt", b"zTXt", b"iTXt", b"eXIf"):
            chunks.append(png[offset:end])
        offset = end
        if kind == b"IEND":
            if offset != len(png):
                raise ValueError(f"{path} has trailing bytes after IEND")
            with open(path, "wb") as stream:
                stream.writelines(chunks)
            return
    raise ValueError(f"{path} has no final PNG chunk")


def finish(arr, w, h, sharpen=0.25, sigma=0.8, fade_px=0, dither=True, fade_end=None, peak=216.0 / 255.0,
           side_px=0):
    """Full pipeline for one supersampled display-referred frame -> uint8 (h, w, 3)."""
    d = downsample(arr, w, h)
    d = unsharp(d, sigma=sigma, amount=sharpen)
    d = np.clip(d, 0.0, 1.0)
    d = shoulder(d, peak=peak)
    d = bottom_fade(d, fade_px, fade_end)
    d = side_fade(d, side_px)
    return quantize(d, dither=dither)


def mask_from(base_hi, slot_hi, w, h, sharpen=0.25, sigma=0.8, fade_px=0, floor=1.5 * LSB, fade_end=None,
              peak=216.0 / 255.0, side_px=0):
    """Additive tint mask (float 0..1, final size) = filtered(slot white) - filtered(base), mean of RGB.
    Uses the SAME filter chain as the base (incl. the highlight shoulder) so mask edges sit exactly on the
    base edges (no halos) and a white spool composites to <= peak, like everything else in the frame."""
    a = shoulder(np.clip(unsharp(downsample(base_hi, w, h), sigma=sigma, amount=sharpen), 0.0, 1.0), peak=peak)
    b = shoulder(np.clip(unsharp(downsample(slot_hi, w, h), sigma=sigma, amount=sharpen), 0.0, 1.0), peak=peak)
    d = np.clip(b - a, 0.0, 1.0).mean(axis=-1)
    d = bottom_fade(d, fade_px, fade_end)
    d = side_fade(d, side_px)
    d[d < floor] = 0.0
    return d
