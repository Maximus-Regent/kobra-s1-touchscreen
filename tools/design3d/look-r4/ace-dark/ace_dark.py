"""ace_dark.py ACE_DIR OUT.png: slots 1 white, 2 black (variants), 3 orange, 4 empty; LVGL additive tint maths."""
import json, sys, zlib
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
root, out = Path(sys.argv[1]), sys.argv[2]
m = json.loads((root / 'manifest.json').read_text()); W, H = m['width'], m['height']
base = np.frombuffer(zlib.decompress((root / m['base']).read_bytes()), np.uint8).reshape(H, W, 4)[..., [2, 1, 0]].astype(np.int32)
def mask(s):
    e = m['spool_masks'][str(s)]; a = np.frombuffer(zlib.decompress((root / e['file']).read_bytes()), np.uint8).reshape(e['h'], e['w']).astype(np.int32)
    return e, a
def patch(key):
    e = m['empty_patches'][key]; p = np.frombuffer(zlib.decompress((root / e['file']).read_bytes()), np.uint8).reshape(e['h'], e['w'], 4).astype(np.int32)
    return e, p
def add(img, e, a, col):
    c = np.array([(col >> 16) & 255, (col >> 8) & 255, col & 255])
    reg = img[e['y']:e['y'] + e['h'], e['x']:e['x'] + e['w']]
    ml = (a[..., None] * 255) >> 8; s = np.minimum(255, reg + c)
    reg[:] = np.where(ml == 0, reg, np.where(ml >= 253, s, (s * ml + reg * (255 - ml)) >> 8))
def normal(img, e, p):
    reg = img[e['y']:e['y'] + e['h'], e['x']:e['x'] + e['w']]; a = p[..., 3:4]
    reg[:] = (p[..., [2, 1, 0]] * a + reg * (255 - a) + 127) // 255
def compose(dark):
    img = base.copy()
    e, p = patch('4'); normal(img, e, p)
    for s, col in ((1, 0xF2F2EE), (3, 0xFF6A1A)):
        e, a = mask(s); add(img, e, a, col)
    e, a = mask(2)
    if dark: dark(img, e, a)
    return img
def rim(op, width=2):
    def f(img, e, a):
        bin_ = Image.fromarray((a >= 128).astype(np.uint8) * 255)
        er = np.asarray(bin_.filter(ImageFilter.MinFilter(2 * width + 1))).astype(np.int32)
        edge = np.clip(np.asarray(bin_).astype(np.int32) - er, 0, 255) * a // 255
        add(img, e, (edge * op) // 255, 0x9AA0A8)
    return f
def lift(col):
    return lambda img, e, a: add(img, e, a, col)
def both(op, col):
    return lambda img, e, a: (lift(col)(img, e, a), rim(op)(img, e, a))
def sheen(col, g=2.0):
    return lambda img, e, a: add(img, e, (255 * (a / 255.0) ** g).astype(np.int32), col)
def srim(op, col=0x9AA0A8):
    def f(img, e, a):
        b = Image.fromarray(((a >= 96) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(3))
        b = np.asarray(b).astype(np.int32); sil = (b >= 128).astype(np.uint8) * 255
        er = np.asarray(Image.fromarray(sil).filter(ImageFilter.MinFilter(3))).astype(np.int32)
        edge = np.clip(sil.astype(np.int32) - er, 0, 255)
        add(img, e, (edge * op) // 255, col)
    return f
vs = [('black now', None), ('lift 0x26', lift(0x262628)), ('lift 0x30', lift(0x303134)), ('sheen^2 0x50', sheen(0x4c4e52)),
      ('lift 0x1c + smooth rim 45%', lambda i, e, a: (lift(0x1c1d1f)(i, e, a), srim(115)(i, e, a))), ('sheen^2 0x50 + smooth rim 35%', lambda i, e, a: (sheen(0x4c4e52)(i, e, a), srim(90)(i, e, a)))]
cells = [(n, Image.fromarray(compose(f).astype(np.uint8))) for n, f in vs]
Z = 2; cw, ch = W, H
S = Image.new('RGB', (3 * (cw + cw * Z // 1 * 0 + 8), len(cells) // 3 * (ch + 20)), (28, 28, 32))
S = Image.new('RGB', (3 * (cw + 8), 2 * (ch + 20) + (ch * Z + 20) * 2), (28, 28, 32)); d = ImageDraw.Draw(S)
for i, (n, c) in enumerate(cells):
    x, y = (i % 3) * (cw + 8), (i // 3) * (ch + 20)
    d.text((x + 4, y + 2), n + ' (1:1)', fill=(220, 220, 220)); S.paste(c, (x, y + 16))
y0 = 2 * (ch + 20)
for i, (n, c) in enumerate(cells[:6]):
    crop = c.crop((40, 40, 330, 180)).resize((290 * 2, 140 * 2), Image.NEAREST)
    x, y = (i % 2) * (290 * 2 + 8), y0 + (i // 2) * (140 * 2 + 18)
    if y + 140 * 2 + 18 > S.height: break
    d.text((x + 4, y + 2), n + ' (2x)', fill=(220, 220, 220)); S.paste(crop, (x, y + 16))
S.save(out); print('saved', out, S.size)
