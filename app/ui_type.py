"""Bounded tiny_ttf caches and deferred rasterization for the panel type scale."""

from time import monotonic, perf_counter

import lvgl as lv


DIGITS = '0123456789'
# Default stock caches hold thousands of glyphs per face. Large readouts
# only need their digits and units, while small text also sees file names.
CACHE_GLYPHS = {
    (120, 'x'): 20, (56, 'x'): 48, (32, 'x'): 48, (24, 'b'): 96,
    (20, 's'): 128, (20, 'm'): 128, (18, 's'): 96, (18, 'm'): 96,
}
WARM_TEXT = {
    (120, 'x'): DIGITS + '°',
    (56, 'x'): DIGITS + '°hm→Starting',
    (32, 'x'): DIGITS + '°−+OffPrinter Offline',
    (24, 'b'): 'Home Files Controls Settings Filament Print Start Ready',
    (20, 's'): DIGITS + '°%−+Light Menu Back Print Pause Resume Stop Tune Off',
    (20, 'm'): DIGITS + ': APM°%/·−+<→…Layer Heating Ready Cooling Holding time left done Retry',
    (18, 's'): 'Home Files Filament Controls Settings PRINTING HEATING STARTING PAUSED OFFLINE…',
    (18, 'm'): DIGITS + '°%·−+<→…Heating nozzle bed Cooling Holding Speed left Loading filament',
}


def create_font(path, size, weight):
    limit = CACHE_GLYPHS.get((size, weight))
    if limit is None:
        return lv.tiny_ttf_create_file(path, size)
    return lv.tiny_ttf_create_file_ex(path, size, lv.FONT_KERNING.NORMAL, limit)


def warm_glyph(face, descriptor, char):
    lib = lv._lvgl
    if lib.lv_font_get_glyph_dsc(face._pointer, descriptor, ord(char), 0) and descriptor.box_w > 1:
        lib.lv_font_get_glyph_bitmap(descriptor, lv.ffi.NULL)
        lib.lv_font_glyph_release_draw_data(descriptor)


class GlyphWarmup:
    """Warm up to four glyphs per idle wake, checking a 1 ms budget between glyphs."""

    def __init__(self, fonts, get_font):
        self.fonts = fonts
        self.get_font = get_font
        self.jobs = self._jobs()
        self.next_at = 0.0
        self.shed_for_pressure = False

    @staticmethod
    def _jobs():
        return ((key, char) for key, text in WARM_TEXT.items() for char in dict.fromkeys(text))

    def recover(self):
        if not self.shed_for_pressure:
            return False
        self.shed_for_pressure = False
        self.jobs = self._jobs()
        self.next_at = 0.0
        return True

    def step(self):
        if self.jobs is None:
            return
        end = perf_counter() + .001
        dsc = lv.ffi.new('lv_font_glyph_dsc_t *')
        for _ in range(4):
            if perf_counter() >= end:
                break
            job = next(self.jobs, None)
            if job is None:
                self.jobs = None
                break
            key, char = job
            warm_glyph(self.get_font(*key), dsc, char)
        self.next_at = monotonic() + .040

    def shed(self):
        if self.shed_for_pressure:
            return False
        self.shed_for_pressure = True
        self.jobs = None
        for key, face in self.fonts.items():
            if key in CACHE_GLYPHS:
                # tiny_ttf resets both LRUs without changing the label's font pointer or metrics.
                lv.tiny_ttf_set_size(face, key[0])
        return True
