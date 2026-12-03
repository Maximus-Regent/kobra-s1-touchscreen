"""Add the Files window to the frozen Idle cache and publication paths."""
from pathlib import Path

track = Path(__file__).resolve().parent
base = track / 'base'
app = track / 'app'
previous = (app / 'thumb_cache.py').read_text()
cache = (base / 'thumb_cache.py').read_text()
cache = cache.replace('import logging\n', 'import hashlib\nimport logging\n')
cache = cache.replace('import os\n', 'import os\nimport tempfile\nimport time\n')
cache = cache.replace('from kms_display import available_kib\n',
                      'from files_thumb_pixels import HEIGHT, WIDTH, convert\nfrom kms_display import available_kib\n')
cache = cache[:cache.index('class PngDecoder:')] + previous[
    previous.index('class PngDecoder:'):previous.index('class ThumbnailCache:')
] + cache[cache.index('class ThumbnailCache:'):]
a, b = cache.index('    def _descriptor('), cache.index('    def _render(')
cache = cache[:a] + previous[previous.index('    def _publish('):previous.index('    def _render(')] + cache[b:]
cache = cache.replace('''                if self.worker is None:
                    self.worker = ThreadPoolExecutor(max_workers=1, initializer=lower_worker_priority)
                future = self.worker.submit(self.decoder.decode, key)
''', '''                future = self.submit(self.decoder.decode, key)
''')
cache = cache.replace('                    future.add_done_callback(lambda _: self.notify())\n', '')
anchor = '    def _reserve(self, size, *, evict=True):'
cache = cache.replace(anchor, '''    def submit(self, fn, *args):
        if self.worker is None:
            self.worker = ThreadPoolExecutor(max_workers=1, thread_name_prefix='thumbs',
                                             initializer=lower_worker_priority)
        future = self.worker.submit(fn, *args)
        if self.notify is not None:
            future.add_done_callback(lambda _: self.notify())
        return future

    def enable_files(self, directory, idle):
        self.files = FilesThumbnailWindow(directory, idle, self)

''' + anchor)
window = previous[previous.index('FILES_PAGE_SIZE ='):]
window = window.replace('        self._pending = None\n\n    def request', '        self._pending = None\n'
                        '        self._paused = False\n\n    def request')
window = window.replace('    def pump(self):\n',
                        '''    def retry_deadline(self):
        return self._retry_at if self._pending is None else float('inf')

    def pump(self):
        self._paused = self.cache.touching()
        if self._paused:
            return
''')
window = window.replace('self.cache.executor().submit(self._run)', 'self.cache.submit(self._run)')
window = window.replace('            if self._window is not window:\n                return\n',
                        '            if self._window is not window:\n                return\n'
                        '            if self._paused:\n                delay = .15\n                break\n')
window = window.replace('delay = min(delay, .5)', 'delay = min(delay, 1.0)')
window = window.replace('                self.ready = self.ready | {key: pixels}\n',
                        '                self.ready = self.ready | {key: pixels}\n'
                        '                if self.cache.notify is not None and index < visible:\n'
                        '                    self.cache.notify()\n')
(app / 'thumb_cache.py').write_text(cache + '\n\n' + window)

previous = (app / 'moon.py').read_text()
moon = (base / 'moon.py').read_text()
for first, last in (
    ('def _meta_3mf(', 'class Moon:'),
    ('    def refresh_files(', '    # ---------- commands'),
):
    moon = moon[:moon.index(first)] + previous[previous.index(first):previous.index(last)] + moon[moon.index(last):]
moon = moon.replace('import json\n', 'import hashlib\nimport json\n', 1)
moon = moon.replace('        self._by_path = {}\n',
                    '        self.cache_dir = CACHE\n        self._by_path = {}\n'
                    '        self._files_lock = threading.Lock()\n', 1)
moon = moon.replace('        self._want = queue.Queue()\n',
                    '        self._want = queue.Queue()\n        self._files_meta_wanted = ()\n', 1)
for token in ('files_ver', 'meta_ver'):
    import re
    moon = re.sub(rf'(?m)^( +)self\.{token} \+= 1$', rf'\g<0>\n\1self.notify()', moon)
moon = moon.replace('    return out\n\n\ndef _when',
                    '''    variants = [(out[k], out[k + '_w'], out[k + '_h']) for k in ('thumb', 'thumb_small') if k in out]
    if variants:
        out['thumbnail_variants'] = variants
    return out


def _when''')
(app / 'moon.py').write_text(moon)
