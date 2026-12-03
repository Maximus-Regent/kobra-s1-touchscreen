"""Produce native-cadence navigation frames for the KMS page-flip loop."""
from pathlib import Path

from ui_motion import ease_out


WIDTH, HEIGHT, CONTENT_WIDTH = 800, 480, 696
STRIDE = WIDTH * 4
PERIOD_NS = 13_120_000
# Leave a vblank for repairing the destination before a rail slide.
MAX_SLOTS = 17  # Matches the native transition state.
STEPS = {'slide': 7, 'fade': 17}


class Neon:
    def __init__(self):
        from cffi import FFI
        path = Path(__file__).with_name('artifacts') / 'ui_transition.so'
        self.ffi = FFI()
        self.ffi.cdef("""
            unsigned fx_dirty_rows(const uint8_t *, const uint8_t *, unsigned, uint8_t *);
            void fx_paint(uint8_t *, const uint8_t *, const uint8_t *, unsigned,
                          unsigned, unsigned, unsigned, unsigned, const uint8_t *);
            struct fx_transition_frame {
                uint64_t confirmed_ns, seen_ns, queued_ns, returned_ns;
                uint64_t poll_begin_ns, poll_return_ns, cpu_ns, run_delay_ns;
                uint32_t sequence, fb, slot;
                unsigned schedstat_ok;
            };
            struct fx_transition_paint {
                uint64_t begin_ns, end_ns, cpu_ns;
                unsigned slot;
            };
            struct fx_transition_state {
                uint8_t *pixels[3];
                uint32_t fb[4];
                int front, pending, prepared;
                unsigned pending_slot, prepared_slot, next_slot, filled;
                uint64_t queued_ns, returned_ns, deadline_ns;
                uint64_t first_deadline_ns, first_frame_ns;
                uint32_t period_ns;
                uint8_t *dirty;
                unsigned slots, fade, classified;
                struct fx_transition_frame frames[17];
                unsigned count;
                int schedstat_fd;
                unsigned first_timed_out, trace_paint, paint_count;
                struct fx_transition_paint paints[17];
            };
            int fx_transition(int, uint32_t, int, int, struct fx_transition_state *,
                              const uint8_t *, const uint8_t *, unsigned, unsigned, const unsigned *);
        """)
        self.lib = self.ffi.dlopen(str(path))
        self.dirty_buffer = self.new_rows()
        self.classify_rows = self.lib.fx_dirty_rows
        self.paint = self.lib.fx_paint
        self.transition = getattr(self.lib, 'fx_transition', None)

    def new_rows(self):
        return self.ffi.new('uint8_t[]', HEIGHT)


class FrameProducer:
    """Render a slot into an exclusively borrowed, packed XRGB8888 page."""

    period_ns = PERIOD_NS
    stage_shadow_on_offer = False

    def __init__(self, engine, acquire, shadow, incoming, width, effect, reverse, *, endpoint=None):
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
        self.endpoint = endpoint
        self.native_progress = None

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
        remain = self.slots - slot
        fade = self.effect == 'fade'
        if fade:
            progress = self.fade_alpha(slot)
            if 1 < slot < self.slots and self.dirty == self.engine.ffi.NULL:
                # The first frame is already queued. Classify rows before
                # preparing the next page, off the first visible frame's path.
                self.dirty = self.engine.dirty_buffer
                self.engine.classify_rows(self.shadow, self.incoming, self.width, self.dirty)
        else:
            progress = self.slide_shift(slot)
        self.engine.paint(page.pixels, self.shadow, self.incoming, self.width, fade,
                          progress, self.reverse, initial, self.dirty)
        if not remain:
            self.final_page = page
        self.filled_pages.add(page.fb_id)
        return page

    def slide_shift(self, slot):
        eased = ease_out(slot / self.slots)
        return min(2 * round(self.width * eased / 2), self.width - 2 * (self.slots - slot))

    def fade_alpha(self, slot):
        eased = ease_out(slot / self.slots)
        return min(round(256 * eased), 256 - (self.slots - slot))
