"""Preflight the staged evdev packet writer without opening a physical input device."""
import io
from time import monotonic_ns
from types import SimpleNamespace as NS
from unittest.mock import patch

from panel_input import EVENT, Touch, capture


written = io.BytesIO()
checked = []
with patch('panel_input.open', return_value=written, create=True):
    touch = Touch(lambda: checked.append(True))
    down = touch.frame((160, 58), True)
    up = touch.frame(None, False)
    assert checked == [True, True] and down <= up and not touch.down
    assert (3, 0x35, 639) in [event[2:] for event in EVENT.iter_unpack(written.getvalue())]
region = NS(sample=lambda: (monotonic_ns(), False, 0))
assert capture(region, .025, 100, delay=0)[2]
print('touch verifier, down/up packets, and framebuffer sampling loop passed')
