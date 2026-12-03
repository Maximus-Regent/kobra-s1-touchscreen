"""Replay the memory-track edits in a private copy of the current app."""
import argparse
from pathlib import Path
import shutil


ROOT = Path(__file__).resolve().parent


def replace(path, before, after):
    code = path.read_text(encoding='utf-8')
    if code.count(before) != 1:
        raise ValueError(f'Expected one match in {path}: {before!r}')
    path.write_text(code.replace(before, after), encoding='utf-8')


def map_files_thumbnails(thumbnails, class_name='FilesThumbnailCache'):
    code = thumbnails.read_text(encoding='utf-8')
    if 'import mmap\n' not in code:
        replace(thumbnails, 'import logging\n', 'import logging\nimport mmap\n')
    declaration = f'class {class_name}:'
    replace(thumbnails, declaration, '''def map_pixels(path):
    with open(path, 'rb') as cache:
        if os.fstat(cache.fileno()).st_size == PIXEL_BYTES:
            try:
                return mmap.mmap(cache.fileno(), PIXEL_BYTES, access=mmap.ACCESS_READ)
            except OSError:
                pixels = cache.read(PIXEL_BYTES)
                return pixels if len(pixels) == PIXEL_BYTES else None
    return None


''' + declaration)
    if class_name == 'FilesThumbnailCache':
        replace(thumbnails, 'Publish immutable byte buffers to LVGL',
                'Publish immutable pixel sources to LVGL')
    replace(thumbnails, """            with open(path, 'rb') as cache:
                pixels = cache.read(PIXEL_BYTES + 1)
            if len(pixels) == PIXEL_BYTES:""",
            """            pixels = map_pixels(path)
            if pixels is not None:""")
    replace(thumbnails, '            self._store(path, filename, pixels)',
            '            self._store(path, filename, pixels)\n'
            '            return map_pixels(path) or pixels')
    replace(thumbnails, "lv.ffi.from_buffer('uint8_t[]', pixels)",
            "lv.ffi.from_buffer('const uint8_t[]', pixels)")


def map_pipeline_thumbnails(thumbnails):
    code = thumbnails.read_text(encoding='utf-8')
    replace(thumbnails, 'import logging\n', 'import logging\nimport mmap\n')
    if 'import tempfile\n' not in code:
        replace(thumbnails, 'import os\n', 'import os\nimport tempfile\n')
    replace(thumbnails, '        self.byte_budget = byte_budget\n',
            '        self.byte_budget = byte_budget\n'
            "        self.pixel_directory = os.path.join(os.path.dirname(__file__), 'cache', 'thumbnail-pixels')\n")
    replace(thumbnails, '    def _pump(self, _):', '''    def _decode(self, key):
        decoded = self.decoder.decode(key)
        if decoded is None:
            return None
        backing = None
        if hasattr(os, 'posix_fallocate'):
            width, height = key[-2:]
            size = width * height * 4
            try:
                os.makedirs(self.pixel_directory, exist_ok=True)
                with tempfile.TemporaryFile(dir=self.pixel_directory) as output:
                    # Reserve the blocks before LVGL writes through the mapping.
                    os.posix_fallocate(output.fileno(), 0, size)
                    backing = mmap.mmap(output.fileno(), size, access=mmap.ACCESS_WRITE)
            except OSError:
                # Keep the existing bounded in-memory path on unsupported or full media.
                pass
        return decoded, backing

    def _pump(self, _):''')
    replace(thumbnails, '                        self._publish(key, decoded)',
            '                        self._publish(key, *decoded)')
    if 'self.submit(self.decoder.decode, key)' in code:
        replace(thumbnails, 'self.submit(self.decoder.decode, key)', 'self.submit(self._decode, key)')
        replace(thumbnails, '    def _reserve(self, size, *, evict=True):', '''    def decode_active(self):
        files = getattr(self, 'files', None)
        pending = files._pending if files is not None else None
        return self.pending is not None or (pending is not None and not pending.done())

    def _reserve(self, size, *, evict=True):''')
        replace(thumbnails, '''            self.pending = None
            if key in self.waiting:
                try:
                    decoded = future.result()
                    if decoded is not None and available_kib() >= MIN_AVAILABLE_KIB:
                        self._publish(key, *decoded)
                    del decoded
                except (OSError, RuntimeError, ValueError, MemoryError) as error:
                    log.warning('Cannot cache thumbnail %s: %s', key[0], error)
                    self.waiting.pop(key, None)
                    self.failed[key] = None
                    if len(self.failed) > 32:
                        self.failed.popitem(last=False)''', '''            decoded = None
            try:
                if key in self.waiting:
                    decoded = future.result()
                    if decoded is not None and available_kib() >= MIN_AVAILABLE_KIB:
                        self._publish(key, *decoded)
            except (OSError, RuntimeError, ValueError, MemoryError) as error:
                log.warning('Cannot cache thumbnail %s: %s', key[0], error)
                self.waiting.pop(key, None)
                self.failed[key] = None
                if len(self.failed) > 32:
                    self.failed.popitem(last=False)
            finally:
                # A finished Pipeline decode can still own its 4 MiB scratch.
                del decoded, future
                self.pending = None''')
        replace(thumbnails, '''            try:
                if available_kib() < MIN_AVAILABLE_KIB:
                    delay = min(delay, 1.0)''', '''            pending = self.cache.pending
            if pending is not None and pending[1].done():
                delay = min(delay, .05)
                break
            try:
                if available_kib() < MIN_AVAILABLE_KIB:
                    delay = min(delay, 1.0)''')
    else:
        replace(thumbnails, 'self.worker.submit(self.decoder.decode, key)',
                'self.worker.submit(self._decode, key)')
    replace(thumbnails, '    def _publish(self, key, decoded):', '    def _publish(self, key, decoded, backing=None):')
    replace(thumbnails, "        pixels = ffi.new('uint32_t[]', width * height)",
            "        pixels = (ffi.from_buffer('uint32_t[]', backing) if backing is not None\n"
            "                  else ffi.new('uint32_t[]', width * height))")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('app', type=Path)
    parser.add_argument('--release-status-views', action='store_true')
    parser.add_argument('--files-only', action='store_true')
    args = parser.parse_args()
    app = args.app
    thumbnails = app / 'thumb_cache.py'
    thumb_code = thumbnails.read_text(encoding='utf-8') if thumbnails.exists() else ''
    shared = 'class FilesThumbnailWindow:' in thumb_code
    if 'class FilesThumbnailCache:' in thumb_code:
        map_files_thumbnails(thumbnails)
    elif 'class ThumbnailCache:' in thumb_code:
        map_pipeline_thumbnails(thumbnails)
        if shared:
            map_files_thumbnails(thumbnails, 'FilesThumbnailWindow')
    if args.files_only:
        return
    shutil.copyfile(ROOT / 'heap_trim.py', app / 'heap_trim.py')
    path = app / 'main.py'
    moon_import = next(line for line in path.read_text(encoding='utf-8').splitlines()
                       if line.startswith('from moon import Moon,'))
    replace(path, moon_import, moon_import + '\nfrom heap_trim import HeapTrim  # noqa: E402')
    moon_init = '        self.moon = Moon(notify=self.ui_wake.notify)' if shared else '        self.moon = Moon()'
    replace(path, moon_init, '        self.heap_trim = HeapTrim()\n' + moon_init)
    trim_start = '        self.heap_trim.start(lv, self, busy=_thumb_cache.decode_active)' if shared else (
        '        self.heap_trim.start(lv, self)')
    replace(path, '        self.show_bright_frame()\n\n    def create_display_pipeline',
            '        self.show_bright_frame()\n' + trim_start + '\n\n'
            '    def create_display_pipeline')
    replace(path, '        self.render_pending = False\n        self.show_view(view)',
            '        self.render_pending = False\n'
            "        if self.view is not None and self.view != view and self.view[1] in ('files', 'start'):\n"
            '            self.heap_trim.request()\n'
            '        self.show_view(view)')
    if args.release_status_views:
        replace(path, '        if previous is not None and previous is not screen and previous not in self.screens.values():\n'
                      '            delete_widgets(previous.root)',
                '        if previous is not None and previous is not screen:\n'
                "            if (previous.key[0] in ('done', 'error', 'offline') and\n"
                '                    self.screens.get(previous.key) is previous):\n'
                '                self.screens.pop(previous.key, None)\n'
                '            if previous not in self.screens.values():\n'
                '                delete_widgets(previous.root)')
    moon = app / 'moon.py'
    replace(moon, '\nclass Moon:', '''\nMETA_CACHE_LIMIT = 128


def remember_metadata(cache, path, value):
    # Only the metadata worker writes. Refresh the insertion order when a
    # file is reread, then release the oldest completed entry at the cap.
    cache.pop(path, None)
    cache[path] = value
    if len(cache) > META_CACHE_LIMIT:
        del cache[next(iter(cache))]


class Moon:''')
    replace(moon, '                self._meta[path] = m',
            '                remember_metadata(self._meta, path, m)')
    replace(moon, '\n                self._meta_fail[path] = time.time()',
            '\n                remember_metadata(self._meta_fail, path, time.time())')
    if shared:
        replace(moon, '\n                    self._meta_fail[path] = time.time()',
                '\n                    remember_metadata(self._meta_fail, path, time.time())')


if __name__ == '__main__':
    main()
