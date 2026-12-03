"""Stage frame zero of the printer-only render in the prototype's static Home asset."""
from pathlib import Path
import struct

from PIL import Image, ImageOps


ROOT = Path(__file__).resolve().parents[3]
SOURCE = ROOT / 'project/model3d/device/kobra_printer_master/light_on/f000.png'
TARGET = ROOT / 'scratch/design3d/proto_fil/assets/hero.bin'
WIDTH, HEIGHT = 304, 404


with Image.open(SOURCE) as source:
    printer = ImageOps.contain(source.convert('RGB'), (WIDTH, HEIGHT), Image.Resampling.LANCZOS)
frame = Image.new('RGB', (WIDTH, HEIGHT))
frame.paste(printer, ((WIDTH - printer.width) // 2, (HEIGHT - printer.height) // 2))
# The prototype's lv_image_dsc_t.bin header and native BGRX byte order.
header = struct.pack('<III', 0x1119, WIDTH | (HEIGHT << 16), WIDTH * 4)
TARGET.write_bytes(header + frame.tobytes('raw', 'BGRX'))
