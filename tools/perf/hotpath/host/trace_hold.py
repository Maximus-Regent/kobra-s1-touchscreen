"""Add optional partial rendering and flush-area evidence to a private perf-lab copy."""
from pathlib import Path
import sys


path = Path(sys.argv[1])
source = path.read_text(encoding='utf-8')
if 'args.render_mode' not in source:
    source = source.replace('        self.fb = ffi.new("uint8_t[]", 800 * 480 * 4)', '''        self.fb = ffi.new("uint8_t[]", 800 * 480 * 4)
        self.flushed_areas = []
        self.invalidated_areas = []
        self.underline_pixels = []
        trace = bool(os.environ.get("HOTPATH_TRACE_AREAS"))

        @ffi.callback("void (*)(lv_event_t*)")
        def invalidate(event):
            area = ffi.cast("lv_area_t *", c.lv_event_get_param(event))
            self.invalidated_areas.append((self.clock.ms, area.x1, area.y1, area.x2, area.y2))
''')
    source = source.replace('            self.flushes += 1', '''            self.flushes += 1
            if trace:
                self.flushed_areas.append((self.clock.ms, area.x1, area.y1, area.x2, area.y2))
                if area.y1 <= 453 <= area.y2 and area.x1 <= 763 and area.x2 >= 642:
                    stride = c.lv_display_get_buf_active(display).header.stride
                    start = max(642, area.x1)
                    end = min(763, area.x2)
                    offset = (453 - area.y1) * stride + (start - area.x1) * 4
                    row = ffi.buffer(pixels + offset, (end - start + 1) * 4)[:]
                    red = [start + i // 4 for i in range(0, len(row), 4) if row[i:i + 3] == b"\\x64\\x4d\\xff"]
                    self.underline_pixels.append((self.clock.ms, start, end, red))''')
    source = source.replace('            d.set_buffers(self.fb, None, len(self.fb), lv.DISPLAY_RENDER_MODE.FULL)', '''            mode = lv.DISPLAY_RENDER_MODE.PARTIAL if os.environ.get("HOTPATH_PARTIAL") else lv.DISPLAY_RENDER_MODE.FULL
            d.set_buffers(self.fb, None, len(self.fb), mode)
            if trace:
                d.add_event_cb(invalidate, lv.EVENT_CODE.INVALIDATE_AREA, None)''')
    source = source.replace('    meter = Meter(args)', '''    host.flushed_areas.clear()
    host.invalidated_areas.clear()
    host.underline_pixels.clear()
    start_ms = host.clock.ms
    meter = Meter(args)''')
    source = source.replace('    print(json.dumps(meter.result), flush=True)', '''    if os.environ.get("HOTPATH_TRACE_AREAS"):
        meter.result.update(start_ms=start_ms, flushed_areas=host.flushed_areas,
                            invalidated_areas=host.invalidated_areas, underline_pixels=host.underline_pixels)
    print(json.dumps(meter.result), flush=True)''')
source = source.replace('            self.gesture("hold.release", hold=1230)', '''            variant = os.environ.get("HOTPATH_HOLD_GESTURE")
            if variant == "slide":
                self.point = TARGETS["hold.release"]["point"]
                self.down = True
                self.drive(340)
                self.point = (590, 425)
                self.app.touch.read()
                self.drive(890)
                self.down = False
                self.drive(320)
            else:
                self.gesture("hold.release", hold=400 if variant == "short" else 1230)''')
source = source.replace('            if [event[:2] for event in self.fake.posts] != [("POST", "/printer/print/cancel")]:', '''            expected = [] if os.environ.get("HOTPATH_HOLD_GESTURE") else [("POST", "/printer/print/cancel")]
            if [event[:2] for event in self.fake.posts] != expected:''')
path.write_text(source, encoding='utf-8', newline='\n')
