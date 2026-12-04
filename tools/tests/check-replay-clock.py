#!/usr/bin/env python3
"""Check that a real Controls minute tick is ignored by replay comparisons."""

from pathlib import Path
from tempfile import TemporaryDirectory

from replay_pixels import mask_topbar_clock
from screens import EPOCH, ROOT, Renderer, printer_state


def capture(renderer):
    renderer.app.request_update()
    renderer.pump()
    lv = renderer.lv
    lv._lvgl.lv_refr_now(lv.ffi.NULL)
    return bytes(lv.ffi.buffer(renderer.framebuffer))


def main():
    with TemporaryDirectory(prefix='kobra-replay-clock-') as directory:
        renderer = Renderer(Path(directory))
        renderer.install(ROOT, Path(directory))
        renderer.app.nav('controls')
        renderer.pump()
        renderer.clock.ms = (59 - EPOCH % 60) * 1000
        before = capture(renderer)
        renderer.clock.ms += 1000
        after = capture(renderer)
        assert before != after, 'Fixture did not cross a displayed minute'
        assert mask_topbar_clock(before) == mask_topbar_clock(after), 'Clock tick affected settle pixels'

        renderer.state(printer_state(extruder={'temperature': 38, 'target': 0}))
        temperature = capture(renderer)
        assert mask_topbar_clock(temperature) != mask_topbar_clock(after), 'Clock mask hid the nozzle update'

        partial = (640, 48, 660, 54)
        stride = 96
        pixels = bytes([255]) * (stride * 6)
        expected = (bytes(40) + bytes([255]) * 56) * 4 + bytes([255]) * stride * 2
        assert mask_topbar_clock(pixels, partial, stride=stride) == expected, 'Partial flush clock mask differs'
        # The same minute change in the 180° scanout used by the stress replay.
        rotated_before = memoryview(before).cast('I')[::-1].tobytes()
        rotated_after = memoryview(after).cast('I')[::-1].tobytes()
        assert mask_topbar_clock(rotated_before, rotated=True) == mask_topbar_clock(rotated_after, rotated=True)
        print('PASS replay clock: minute tick masked in logical and rotated frames; nozzle and neighboring pixels preserved')


if __name__ == '__main__':
    main()
