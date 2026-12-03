"""Apply the hotpath edits to a private app copy, then export with make-patch.sh."""
from pathlib import Path
import sys


path = Path(sys.argv[1]) / 'main.py'
source = path.read_text(encoding='utf-8')


def replace(old, new):
    global source
    if source.count(old) != 1:
        raise ValueError(f'expected one match in {path}: {old!r}')
    source = source.replace(old, new)


replace('import logging\n', 'from functools import lru_cache\nimport gc\nimport logging\n')
source = source.replace('lv.color_hex(', 'lv_color(')
replace('def rgb(h):\n', '''# The binding returns lv_color_t by value and LVGL copies it into the style.
lv_color = lru_cache(maxsize=128)(lv.color_hex) if HOTPATH_TUNING else lv.color_hex


def rgb(h):
''')
replace("if w != 'i' and any(ord(ch) > 0x2E7F for ch in s):",
        "if w != 'i' and (not HOTPATH_TUNING or not s.isascii()) and any(ord(ch) > 0x2E7F for ch in s):")
replace('def file_material(path, m):', '''if HOTPATH_TUNING:
    short_name = lru_cache(maxsize=128)(short_name)


def file_material(path, m):''')
replace("EMPTY = {}  # read-only fallback for missing status objects\n", '''EMPTY = {}  # read-only fallback for missing status objects
HOTPATH_TUNING = os.environ.get('KOBRA_HOTPATH_TUNING') == '1'
GC_YOUNG_THRESHOLD = 1800
GC_IDLE_THRESHOLD = 700
GC_STARTUP_IDLE_S = 3
''')
replace('        self.prebuild_views = list(BROWSE_TABS)\n', '''        self.prebuild_views = list(BROWSE_TABS)
        if HOTPATH_TUNING:
            self.gc_startup_pending = True
            gc.set_threshold(GC_YOUNG_THRESHOLD, 20, 20)
''')
replace('        lv.init()\n', '''        if HOTPATH_TUNING:
            # Collect imports before the input device starts accepting touches.
            gc.collect()
        lv.init()
''')
replace('                self.refresh_hidden(now)\n', '''                self.refresh_hidden(now)
                if HOTPATH_TUNING:
                    self.collect_idle_garbage(now)
''')
replace('    # ---------------------------------------------------------------- toast (results of commands)\n', '''    def collect_idle_garbage(self, now):
        if now - self.last_touch < GC_STARTUP_IDLE_S:
            return
        if self.gc_startup_pending and not self.prebuild_views:
            # Clean the startup objects without revisiting the oldest generation
            # while input is active. Later allocations still get automatic GC.
            gc.collect(1)
            gc.freeze()
            self.gc_startup_pending = False
        elif gc.get_count()[0] >= GC_IDLE_THRESHOLD:
            gc.collect(0)

    # ---------------------------------------------------------------- toast (results of commands)
''')
replace('''def dur(sec):
    sec = max(0, int(num(sec)))
    h, m = sec // 3600, (sec % 3600) // 60
    return '%dh %02dm' % (h, m) if h else '%dm' % max(m, 0 if sec < 60 else 1)
''', '''def duration_minutes(sec):
    return max(0, int(num(sec))) // 60


def format_minutes(minutes):
    h, m = divmod(minutes, 60)
    return '%dh %02dm' % (h, m) if h else '%dm' % m


if HOTPATH_TUNING:
    format_minutes = lru_cache(maxsize=128)(format_minutes)


def dur(sec):
    sec = max(0, int(num(sec)))
    if HOTPATH_TUNING:
        return format_minutes(sec // 60)
    h, m = sec // 3600, (sec % 3600) // 60
    return '%dh %02dm' % (h, m) if h else '%dm' % m
''')
replace("                self.setx('h_p', progress_label, '%d%% · %s left' % (self.progress() * 100, dur(self.time_left())))\n",
        """                if not HOTPATH_TUNING:
                    self.setx('h_p', progress_label, '%d%% · %s left' % (self.progress() * 100, dur(self.time_left())))
                    return
                progress = int(self.progress() * 100)
                minutes = duration_minutes(self.time_left())
                value = self.cache.get('h_p')
                if value is None or value[0] != progress or value[1] != minutes:
                    progress_label.set_text('%d%% · %s left' % (progress, format_minutes(minutes)))
                    self.cache['h_p'] = progress, minutes
""")

path.write_text(source, encoding='utf-8', newline='\n')
