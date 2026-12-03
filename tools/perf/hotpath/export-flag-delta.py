"""Gate only the existing hotpath tuning on a frozen integration stack tip."""
from difflib import unified_diff
from pathlib import Path
import sys


base = Path(sys.argv[1]) / 'main.py'
target = Path(sys.argv[2]) / 'main.py'
original = source = base.read_text(encoding='utf-8')


def replace(old, new):
    global source
    if source.count(old) != 1:
        raise ValueError(f'expected one match in {base}: {old!r}')
    source = source.replace(old, new)


replace('GC_YOUNG_THRESHOLD = 1800', "HOTPATH_TUNING = os.environ.get('KOBRA_HOTPATH_TUNING') == '1'\nGC_YOUNG_THRESHOLD = 1800")
replace('''@lru_cache(maxsize=128)
def lv_color(value):
    # LVGL copies lv_color_t into the style. The binding's return value is reusable.
    return lv.color_hex(value)
''', '''# LVGL copies the binding's by-value color into the style.
lv_color = lru_cache(maxsize=128)(lv.color_hex) if HOTPATH_TUNING else lv.color_hex
''')
replace('@lru_cache(maxsize=128)\ndef format_minutes', 'def format_minutes')
replace('''def dur(sec):
    return format_minutes(duration_minutes(sec))
''', '''if HOTPATH_TUNING:
    format_minutes = lru_cache(maxsize=128)(format_minutes)


def dur(sec):
    sec = max(0, int(num(sec)))
    if HOTPATH_TUNING:
        return format_minutes(sec // 60)
    h, m = sec // 3600, (sec % 3600) // 60
    return '%dh %02dm' % (h, m) if h else '%dm' % m
''')
replace('@lru_cache(maxsize=128)\ndef short_name', 'def short_name')
replace('def file_material(path, m):', '''if HOTPATH_TUNING:
    short_name = lru_cache(maxsize=128)(short_name)


def file_material(path, m):''')
replace("if w != 'i' and not s.isascii() and any(ord(ch) > 0x2E7F for ch in s):",
        "if w != 'i' and (not HOTPATH_TUNING or not s.isascii()) and any(ord(ch) > 0x2E7F for ch in s):")
replace('''        # Collect imports before the input device starts accepting touches.
        gc.collect()
''', '''        if HOTPATH_TUNING:
            # Collect imports before the input device starts accepting touches.
            gc.collect()
''')
replace('''        self.gc_startup_pending = True
        gc.set_threshold(GC_YOUNG_THRESHOLD, 20, 20)
''', '''        if HOTPATH_TUNING:
            self.gc_startup_pending = True
            gc.set_threshold(GC_YOUNG_THRESHOLD, 20, 20)
''')
replace('                self.collect_idle_garbage(now)\n', '''                if HOTPATH_TUNING:
                    self.collect_idle_garbage(now)
''')
replace('''            if progress_label is not None:
                progress = int(self.progress() * 100)
''', '''            if progress_label is not None:
                if not HOTPATH_TUNING:
                    self.setx('h_p', progress_label, '%d%% · %s left' % (self.progress() * 100, dur(self.time_left())))
                    return
                progress = int(self.progress() * 100)
''')

target.write_text(source, encoding='utf-8', newline='\n')
sys.stdout.writelines(unified_diff(original.splitlines(keepends=True), source.splitlines(keepends=True),
                                   fromfile='a/main.py', tofile='b/main.py'))
