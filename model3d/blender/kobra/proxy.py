"""Grey stand-in blocks so a module can be judged in context before the others exist."""
from . import common as C, materials as M


def build(skip=()):
    grey = C.principled("Proxy_Grey", color=(0.08, 0.08, 0.09), rough=0.5)
    if "body" not in skip:
        C.box("PROXY_S1", C.mm(400, 410, 457), C.mm(0, 0, 6 + 457 / 2), grey, "PRINTER_BODY",
              bevel=C.mm(20))
        C.box("PROXY_Screen", C.mm(124, 14, 78), C.mm(109, -190, 466 + 39), grey, "PRINTER_BODY",
              bevel=C.mm(6))
    if "ace" not in skip:
        C.box("PROXY_ACE", C.mm(366, 283, 234), C.mm(0, 53.5, 463 + 117), grey, "ACE_PRO",
              bevel=C.mm(25))
