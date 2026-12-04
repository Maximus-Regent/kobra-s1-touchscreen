#!/usr/bin/env python3
"""Build pixel-fitted Lucide coverage bitmaps and review sheets."""
import ctypes as c
import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from xml.etree import ElementTree as ET

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"
FONT = ROOT.parents[1] / "app" / "fonts" / "Inter-SemiBold.ttf"
SVG_NS = "http://www.w3.org/2000/svg"
ET.register_namespace("", SVG_NS)

FINAL = {
    "home": "house", "files": "folder", "controls": "sliders-horizontal",
    "settings": "settings", "pause": "pause", "play": "play", "stop": "square",
    "again": "rotate-ccw", "restart": "refresh-cw", "power": "power",
    "delete": "trash-2", "load": "arrow-down-to-line", "unload": "arrow-up-from-line",
    "heat": "thermometer", "move": "move", "menu": "menu", "sun": "sun",
    "back": "chevron-left", "fwd": "chevron-right", "down": "chevron-down",
    "sort": "arrow-down-wide-narrow", "info": "info", "warn": "triangle-alert",
    "close": "x", "check": "check", "wifi": "wifi", "wifi_off": "wifi-off",
    "layers": "layers", "clock": "clock", "tune": "gauge", "dry": "flame",
    "filament": "spool", "motors_off": "zap-off", "stock": "monitor",
    "nozzle": "nozzle", "bed": "bed", "image-off": "image-off", "storage": "hard-drive",
    "unplug": "unplug",
}
ALTERNATIVES = {
    "filament": ("circle-dot", "disc", "cylinder"),
    "motors_off": ("power-off", "octagon-pause"),
    "stock": ("app-window", "undo-2", "monitor-smartphone"),
    "dry": ("heater", "thermometer-sun", "wind"),
    "tune": ("sliders-horizontal",),
    "sort": ("arrow-up-down", "list-filter"),
}
EMPTY_STATES = {"files": "folder", **{name: name for name in (
    "folder-open", "unplug", "triangle-alert", "power", "move",
)}}
TARGET_WIDTH = {16: 1.5, 24: 2.0, 28: 2.0, 48: 3.0}
SUPERSAMPLE = 16
PADDING = 3
GRID = tuple(range(-SUPERSAMPLE // 2, SUPERSAMPLE // 2 + 1, SUPERSAMPLE // 8))

THEMES = (
    ("#1c1f24", "#ffffff", "#aeb3bd"),
    ("#f2f3f5", "#000000", "#525863"),
    ("#000000", "#8a9099", "#8a9099"),
)


class Viewport(c.Structure):
    _fields_ = [(field, c.c_double) for field in ("x", "y", "width", "height")]


def bind(library, name, result, *args):
    call = getattr(library, name)
    call.restype = result
    call.argtypes = args
    return call


class Rasterizer:
    """Render SVGs into a padded, oversampled A8 Cairo surface through librsvg."""

    def __init__(self):
        cairo = c.CDLL("libcairo.so.2")
        rsvg = c.CDLL("librsvg-2.so.2")
        gobject = c.CDLL("libgobject-2.0.so.0")
        ptr, integer = c.c_void_p, c.c_int
        self.surface = bind(
            cairo, "cairo_image_surface_create_for_data",
            ptr, ptr, integer, integer, integer, integer,
        )
        self.surface_status = bind(cairo, "cairo_surface_status", integer, ptr)
        self.surface_flush = bind(cairo, "cairo_surface_flush", None, ptr)
        self.surface_destroy = bind(cairo, "cairo_surface_destroy", None, ptr)
        self.context = bind(cairo, "cairo_create", ptr, ptr)
        self.context_destroy = bind(cairo, "cairo_destroy", None, ptr)
        self.antialias = bind(cairo, "cairo_set_antialias", None, ptr, integer)
        self.document = bind(
            rsvg, "rsvg_handle_new_from_data", ptr, c.c_char_p, c.c_size_t, ptr,
        )
        self.render = bind(
            rsvg, "rsvg_handle_render_document", integer, ptr, ptr, c.POINTER(Viewport), ptr,
        )
        self.unref = bind(gobject, "g_object_unref", None, ptr)

    def coverage(self, svg, size):
        viewport_size = size * SUPERSAMPLE
        pad = PADDING * SUPERSAMPLE
        side = viewport_size + 2 * pad
        pixels = np.zeros((side, side), dtype=np.uint8)
        document = self.document(svg, len(svg), None)
        if not document:
            raise ValueError("librsvg could not open the source SVG")
        surface = self.surface(pixels.ctypes.data, 2, side, side, side)  # CAIRO_FORMAT_A8
        try:
            if self.surface_status(surface):
                raise RuntimeError("Cairo could not allocate the A8 surface")
            context = self.context(surface)
            try:
                self.antialias(context, 6)  # CAIRO_ANTIALIAS_BEST
                viewport = Viewport(pad, pad, viewport_size, viewport_size)
                if not self.render(document, context, c.byref(viewport), None):
                    raise ValueError("librsvg could not render the source SVG")
                self.surface_flush(surface)
            finally:
                self.context_destroy(context)
        finally:
            self.surface_destroy(surface)
            self.unref(document)
        return pixels


@lru_cache(maxsize=None)
def source_svg(source, size, width, inset=0):
    svg = ET.parse(SRC / f"{source}.svg").getroot()
    viewbox = svg.get("viewBox")
    if viewbox not in ("0 0 24 24", f"0 0 {size} {size}"):
        raise ValueError(f"{source}: expected a 24 × 24 or native-size viewBox")
    # Keep the ink width fixed while fitting the outline to the output grid.
    units_per_pixel = int(viewbox.split()[-1]) / (size - inset)
    margin = inset * units_per_pixel / 2
    view = size * units_per_pixel
    svg.set("viewBox", f"{-margin:.10f} {-margin:.10f} {view:.10f} {view:.10f}")
    svg.set("stroke", "#ffffff")
    svg.set("stroke-width", f"{width * units_per_pixel:.10f}")
    return ET.tostring(svg, encoding="utf-8")


def integral_image(coverage):
    # Image bounds guarantee that the sum of all samples fits in uint32.
    cumulative = coverage.cumsum(axis=0, dtype=np.uint32).cumsum(axis=1, dtype=np.uint32)
    return np.pad(cumulative, ((1, 0), (1, 0)))


def box_filter(integral, size, dx, dy):
    step = SUPERSAMPLE
    x0, y0 = PADDING * step - dx, PADDING * step - dy
    x1, y1 = x0 + size * step, y0 + size * step
    total = (
        integral[y0 + step:y1 + 1:step, x0 + step:x1 + 1:step]
        + integral[y0:y1:step, x0:x1:step]
        - integral[y0:y1:step, x0 + step:x1 + 1:step]
        - integral[y0 + step:y1 + 1:step, x0:x1:step]
    )
    samples = step * step
    return ((total + samples // 2) // samples).astype(np.uint8)


def measure(alpha):
    ink = alpha[alpha > 0]
    crispness = float(np.minimum(ink, 255 - ink).mean() / 255)
    # Use half coverage for the visible outline. A faint corner pixel does not
    # move the boundary by an entire pixel when the same shape is translated.
    rows, cols = np.nonzero(alpha >= 128)
    return crispness, (int(cols.min()), int(rows.min()), int(cols.max() + 1), int(rows.max() + 1))


def extent(bounds):
    left, top, right, bottom = bounds
    return right - left, bottom - top


def centre_error(bounds, size):
    left, top, right, bottom = bounds
    return abs((left + right - size) / 2), abs((top + bottom - size) / 2)


@dataclass
class Fit:
    alpha: np.ndarray
    naive: np.ndarray
    before: float
    after: float
    dx: float
    dy: float
    width: float


def fit_icon(rasterizer, source, size):
    width = TARGET_WIDTH[size]
    base = integral_image(rasterizer.coverage(source_svg(source, size, width), size))
    naive = box_filter(base, size, 0, 0)
    before, naive_bounds = measure(naive)
    naive_w, naive_h = extent(naive_bounds)
    best = None
    # Slight changes in the drawing's extent align more edges without
    # changing the canvas or making the stroke heavier.
    insets = (0, .5, -.5, 1, -1, 1.5, -1.5, 2, -2) if size in (24, 28) else (0,)
    vertical_grid = (0,) if source == "chevron-left" else GRID
    for inset in insets:
        integral = base if inset == 0 else integral_image(
            rasterizer.coverage(source_svg(source, size, width, inset), size))
        for dy in vertical_grid:
            for dx in GRID:
                alpha = box_filter(integral, size, dx, dy)
                crispness, bounds = measure(alpha)
                cx, cy = centre_error(bounds, size)
                width_px, height_px = extent(bounds)
                centre_penalty = 0.09 * (max(0, cx - 0.5) + max(0, cy - 0.5))
                extent_penalty = 0.09 * (
                    max(0, abs(width_px - naive_w) - 1) + max(0, abs(height_px - naive_h) - 1)
                )
                score = (
                    crispness + centre_penalty + 0.012 * abs(inset) + extent_penalty,
                    abs(inset), cx + cy, abs(dx) + abs(dy), abs(dx), abs(dy), dx, dy,
                )
                if best is None or score < best[0]:
                    best = score, Fit(
                        alpha, naive, before, crispness, dx / SUPERSAMPLE, dy / SUPERSAMPLE,
                        width,
                    )
    return best[1]


def reorient_chevron(fit, source):
    # Fit one stroke and rotate/mirror its coverage at build time. Independently
    # fitting the three directions can put the paging arrows on different phases.
    if source == "chevron-right":
        return Fit(np.fliplr(fit.alpha), np.fliplr(fit.naive), fit.before, fit.after,
                   -fit.dx, fit.dy, fit.width)
    return Fit(np.rot90(fit.alpha), np.rot90(fit.naive), fit.before, fit.after,
               fit.dy, -fit.dx, fit.width)


def build_packs(fits):
    png_dir = ROOT / "png"
    png_dir.mkdir(exist_ok=True)
    a8_index, argb_index = {}, {}
    with (ROOT / "icons.pack").open("wb") as a8, (ROOT / "icons_argb.pack").open("wb") as argb:
        for (name, size), fit in fits.items():
            key = f"{name}_{size}"
            rgba = np.full((size, size, 4), 255, dtype=np.uint8)
            rgba[:, :, 3] = fit.alpha
            # White RGB means BGRA memory order has the same bytes as RGBA here.
            for stream, index, stride, data in (
                (a8, a8_index, size, fit.alpha), (argb, argb_index, size * 4, rgba),
            ):
                index[key] = {"off": stream.tell(), "w": size, "h": size, "stride": stride}
                stream.write(data.tobytes())
            Image.fromarray(rgba).save(png_dir / f"{key}.png")
    for filename, index in (("icons.json", a8_index), ("icons_argb.json", argb_index)):
        (ROOT / filename).write_text(json.dumps(index, indent=2) + "\n", encoding="utf-8")


@lru_cache(maxsize=None)
def font(size):
    return ImageFont.truetype(str(FONT), size)


def label(draw, xy, text, color, size=14):
    draw.text(xy, text, fill=color, font=font(size), anchor="lt")


def paint(image, xy, alpha, color, scale=1):
    mask = Image.fromarray(alpha)
    if scale != 1:
        mask = mask.resize((mask.width * scale, mask.height * scale), Image.Resampling.NEAREST)
    image.paste(color, (xy[0], xy[1], xy[0] + mask.width, xy[1] + mask.height), mask)


def sheets(fits):
    panel_w, cell_w = 432, 199
    large_y = 68 + ((len(FINAL) + 1) // 2) * 64
    panel_h = large_y + 22 + ((len(EMPTY_STATES) + 1) // 2) * 71
    image = Image.new("RGB", (panel_w * len(THEMES), panel_h))
    draw = ImageDraw.Draw(image)
    for panel, (background, ink, muted) in enumerate(THEMES):
        panel_x = panel * panel_w
        draw.rectangle((panel_x, 0, panel_x + panel_w - 1, panel_h - 1), fill=background)
        label(draw, (panel_x + 18, 18), f"{background} / {ink}", muted, 14)
        for column in range(2):
            x = panel_x + 18 + column * cell_w
            label(draw, (x, 45), "24 px", muted, 12)
            label(draw, (x + 101, 45), "28 px", muted, 12)
        for i, name in enumerate(FINAL):
            x = panel_x + 18 + (i % 2) * cell_w
            y = 68 + (i // 2) * 64
            label(draw, (x, y), name, muted, 13)
            for col, size in enumerate((24, 28)):
                sample_x = x + col * 101
                paint(image, (sample_x, y + 20 + (28 - size) // 2), fits[name, size].alpha, ink)
                label(draw, (sample_x + 36, y + 26), "Label", ink, 18)
        label(draw, (panel_x + 18, large_y), "48 px", muted, 12)
        for i, name in enumerate(EMPTY_STATES):
            x = panel_x + 18 + (i % 2) * cell_w
            y = large_y + 22 + (i // 2) * 71
            label(draw, (x, y), name, muted, 13)
            paint(image, (x, y + 17), fits[name, 48].alpha, ink)
            label(draw, (x + 60, y + 31), "Label", ink, 18)
    image.save(ROOT / "sheet_1x.png")
    image.resize((image.width * 4, image.height * 4), Image.Resampling.NEAREST).save(
        ROOT / "sheet_4x.png"
    )


def candidate_sheet(fits):
    background, ink, muted = THEMES[0]
    row_height = 75
    image = Image.new("RGB", (1120, 78 + len(ALTERNATIVES) * row_height), background)
    draw = ImageDraw.Draw(image)
    label(draw, (20, 15), "Candidate icons", ink, 20)
    label(draw, (20, 42), "Current source is first in each row", muted)
    for row, (semantic, sources) in enumerate(ALTERNATIVES.items()):
        top = 68 + row * row_height
        label(draw, (20, top), semantic, ink, 17)
        for col, (name, source) in enumerate(((semantic, FINAL[semantic]), *((s, s) for s in sources))):
            x = 130 + col * 246
            label(draw, (x, top), source, ink, 15)
            for i, size in enumerate((24, 28)):
                alpha = fits[name, size].alpha
                y = top + 25
                label(draw, (x + 5 + i * 40, y), str(size), muted, 11)
                paint(image, (x + i * 40, y + 17), alpha, ink)
    zoom = Image.new("RGB", (1120, 50 + len(ALTERNATIVES) * 153), background)
    draw = ImageDraw.Draw(zoom)
    label(draw, (20, 15), "4× nearest-neighbour", ink, 20)
    for row, (semantic, sources) in enumerate(ALTERNATIVES.items()):
        top = 50 + row * 153
        label(draw, (20, top), semantic, ink, 17)
        for col, (name, source) in enumerate(((semantic, FINAL[semantic]), *((s, s) for s in sources))):
            x = 130 + col * 246
            label(draw, (x, top), source, ink, 15)
            for i, size in enumerate((24, 28)):
                xx = x + i * 113
                label(draw, (xx + 4, top + 21), str(size), muted, 11)
                paint(zoom, (xx, top + 37), fits[name, size].alpha, ink, 4)
    combined = Image.new("RGB", (image.width, image.height + zoom.height), background)
    combined.paste(image, (0, 0))
    combined.paste(zoom, (0, image.height))
    combined.save(ROOT / "candidates.png")


def before_after_sheet(fits):
    background, ink, muted = THEMES[0]
    names = ("stop", "pause", "files", "controls", "delete", "warn")
    image = Image.new("RGB", (825, 430), background)
    draw = ImageDraw.Draw(image)
    label(draw, (18, 14), "28 px at 4×", ink, 20)
    for i, name in enumerate(names):
        fit = fits[name, 28]
        x, y = 18 + (i % 3) * 270, 48 + (i // 3) * 184
        label(draw, (x, y), name, ink, 16)
        for column, (title, alpha, score) in enumerate(
            (("Naive", fit.naive, fit.before), ("Fitted", fit.alpha, fit.after))
        ):
            xx = x + column * 132
            label(draw, (xx, y + 23), f"{title}  {score:.4f}", muted, 13)
            draw.rectangle((xx, y + 46, xx + 111, y + 157), fill="#16191d")
            paint(image, (xx, y + 46), alpha, ink, 4)
    image.save(ROOT / "before_after.png")


def readme(fits, sources):
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    start = "<!-- BEGIN GENERATED CRISPNESS -->"
    end = "<!-- END GENERATED CRISPNESS -->"
    intro, rest = text.split(start, 1)
    _, outro = rest.split(end, 1)
    rows = []
    for size in TARGET_WIDTH:
        batch = [fit for (name, s), fit in fits.items() if s == size]
        before = sum(fit.before for fit in batch) / len(batch)
        after = sum(fit.after for fit in batch) / len(batch)
        rows.append(f"| {size} | {len(batch)} | {before:.4f} | {after:.4f} | {1 - after / before:.1%} |")
    table = [
        start, "",
        "| Canvas | Bitmaps | Mean naive | Mean fitted | Reduction |",
        "| ---: | ---: | ---: | ---: | ---: |",
        *rows, "",
        "| Name | SVG | Size | Naive | Fitted | Stroke | Fit dx, dy |",
        "| --- | --- | ---: | ---: | ---: | ---: | --- |",
    ]
    for (name, size), fit in fits.items():
        table.append(
            f"| `{name}` | `{sources[name, size]}` | {size} | {fit.before:.4f} | {fit.after:.4f}"
            f" | {fit.width:.3f} | {fit.dx:+.3f}, {fit.dy:+.3f}"
            " |"
        )
    (ROOT / "README.md").write_text(intro + "\n".join((*table, "", end)) + outro, encoding="utf-8")


def main():
    sources = {(name, size): source for name, source in FINAL.items() for size in (24, 28)}
    sources["controls", 28] = "sliders-horizontal-28"
    sources["sort_az", 24] = "arrow-down-a-z"
    sources.update({(name, 48): source for name, source in EMPTY_STATES.items()})
    sources.update({(name, 16): name for name in ('check', 'circle-alert', 'triangle-alert')})
    sources['log', 24] = 'log'
    shipped = tuple(sources)
    sources.update({
        (name, size): name for group in ALTERNATIVES.values() for name in group for size in (24, 28)
    })
    rasterizer = Rasterizer()

    @lru_cache(maxsize=None)
    def render(source, size):
        if source in ("chevron-right", "chevron-down"):
            return reorient_chevron(render("chevron-left", size), source)
        return fit_icon(rasterizer, source, size)

    fits = {key: render(source, key[1]) for key, source in sources.items()}
    # A 15 px disk under a 12 px chip dot gives an antialiased 1.5 px separator.
    def chip_mask(size, circle):
        svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {size} {size}">{circle}</svg>'.encode()
        alpha = box_filter(integral_image(rasterizer.coverage(svg, size)), size, 0, 0)
        return Fit(alpha, alpha, 0, 0, 0, 0, 0)

    chip_masks = {
        ('chip-separator', 16): chip_mask(16, '<circle cx="8" cy="8" r="7.5" fill="white"/>'),
        ('chip-dark-rim', 12): chip_mask(12, '<circle cx="6" cy="6" r="6" fill="white"/>'),
        ('chip-dark-fill', 12): chip_mask(12, '<circle cx="6" cy="6" r="4.5" fill="white"/>'),
    }
    build_packs({**{key: fits[key] for key in shipped}, **chip_masks})
    sheets(fits)
    candidate_sheet(fits)
    before_after_sheet(fits)
    readme(fits, sources)
    print(f"Built {len(shipped)} icon bitmaps and {len(chip_masks)} chip masks in {ROOT}")


if __name__ == "__main__":
    main()
