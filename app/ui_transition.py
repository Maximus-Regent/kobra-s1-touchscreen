"""Produce native-cadence navigation frames for the KMS page-flip loop."""
from pathlib import Path

from ui_motion import ease_out


WIDTH, HEIGHT, CONTENT_WIDTH = 800, 480, 696
STRIDE = WIDTH * 4
PERIOD_NS = 13_120_000
# Rail slides use the same eight vblanks (~105 ms) in either direction.
STEPS = {'slide': 8, 'fade': 17}


class Neon:
    def __init__(self):
        from cffi import FFI
        path = Path(__file__).with_name('artifacts') / 'ui_transition.so'
        self.ffi = FFI()
        self.ffi.cdef("""
            unsigned fx_dirty_rows(const uint8_t *, const uint8_t *, unsigned, uint8_t *);
            void fx_paint(uint8_t *, const uint8_t *, const uint8_t *, unsigned,
                          unsigned, unsigned, unsigned, unsigned, const uint8_t *);
        """)
        self.lib = self.ffi.dlopen(str(path))
        self.dirty_buffer = self.new_rows()
        self.classify_rows = self.lib.fx_dirty_rows
        self.paint = self.lib.fx_paint

    def new_rows(self):
        return self.ffi.new('uint8_t[]', HEIGHT)


class FrameProducer:
    """Render a slot into an exclusively borrowed, packed XRGB8888 page."""

    period_ns = PERIOD_NS
    stage_shadow_on_offer = False

    def __init__(self, engine, acquire, shadow, incoming, width, effect, reverse):
        if width not in (CONTENT_WIDTH, WIDTH) or effect not in STEPS:
            raise ValueError('Unsupported navigation transition')
        self.engine = engine
        self.acquire = acquire
        self.shadow, self.incoming = shadow, incoming
        self.width, self.effect, self.reverse = width, effect, bool(reverse)
        self.filled_pages = set()
        self.slots = STEPS[effect]
        self.pace_late_slots = effect == 'fade'
        self.first_submit_timeout = (6 if self.pace_late_slots else 3) * PERIOD_NS / 1e9
        self.dirty = engine.ffi.NULL
        self.final_page = None

    def next_frame(self, t):
        """Use the uneased native slot fraction. The KMS owner submits the returned page."""
        if not 0 < t <= 1:
            raise ValueError('Expected a native transition slot in (0, 1]')
        slot = round(t * self.slots)
        if not 1 <= slot <= self.slots:
            raise ValueError('Expected a native transition slot')
        page = self.acquire()
        if page.pitch != STRIDE:
            raise ValueError('Expected packed XRGB8888 scanout rows')
        initial = page.fb_id not in self.filled_pages
        eased = ease_out(slot / self.slots)
        remain = self.slots - slot
        fade = self.effect == 'fade'
        if fade:
            progress = min(round(256 * eased), 256 - remain)
            if 1 < slot < self.slots and self.dirty == self.engine.ffi.NULL:
                # The first frame is already queued. Classify rows before
                # preparing the next page, off the first visible frame's path.
                self.dirty = self.engine.dirty_buffer
                self.engine.classify_rows(self.shadow, self.incoming, self.width, self.dirty)
        else:
            progress = min(2 * round(self.width * eased / 2), self.width - 2 * remain)
        self.engine.paint(page.pixels, self.shadow, self.incoming, self.width, fade,
                          progress, self.reverse, initial, self.dirty)
        if not remain:
            self.final_page = page
        self.filled_pages.add(page.fb_id)
        return page
