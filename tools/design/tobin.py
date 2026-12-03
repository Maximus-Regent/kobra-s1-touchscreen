# PNG -> LVGL 9 .bin XRGB8888 (flattened onto a bg colour). usage: tobin.py in.png out.bin [bghex]
import sys
from PIL import Image
im = Image.open(sys.argv[1]).convert('RGBA')
bg = int(sys.argv[3], 16) if len(sys.argv) > 3 else 0
base = Image.new('RGBA', im.size, ((bg >> 16) & 255, (bg >> 8) & 255, bg & 255, 255))
base.alpha_composite(im)
w, h = im.size
r, g, b, a = base.split(); px = Image.merge("RGBA", (b, g, r, a)).tobytes()
hdr = (0x19 | (0x11 << 8)).to_bytes(4, 'little') + (w | (h << 16)).to_bytes(4, 'little') + (w * 4).to_bytes(4, 'little')
open(sys.argv[2], 'wb').write(hdr + px)
print(sys.argv[2], w, h, len(px))
