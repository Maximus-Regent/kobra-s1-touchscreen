"""Queue Files flash work on Pipeline's existing thumbnail executor."""
from pathlib import Path

filename = Path(__file__).resolve().parent / 'app/thumb_cache.py'
source = filename.read_text()
source = source.replace('import threading\n', '')
source = source.replace(
    '''                if self.worker is None:
                    self.worker = ThreadPoolExecutor(max_workers=1, initializer=lower_worker_priority)
                self.pending = key, self.worker.submit(self.decoder.decode, key)
''',
    '''                self.pending = key, self.executor().submit(self.decoder.decode, key)
''',
)
anchor = '    def _reserve(self, size, *, evict=True):'
source = source.replace(anchor, '''    def executor(self):
        if self.worker is None:
            self.worker = ThreadPoolExecutor(max_workers=1, thread_name_prefix='thumbs',
                                             initializer=lower_worker_priority)
        return self.worker

    def enable_files(self, directory, idle):
        self.files = FilesThumbnailWindow(directory, idle, self)

''' + anchor)
a = source.index('class FilesThumbnailCache:')
b = source.index('    def _load(self, key, source):', a)
window = '''class FilesThumbnailWindow:
    """Flash-backed page window served by the shared thumbnail executor."""

    def __init__(self, directory, idle, cache):
        self.directory = directory
        self.idle = idle
        self.cache = cache
        self.ready = {}
        self._window = (), 0
        self._disk = None
        self._attempts = {}
        self._retry_at = float('inf')
        self._pending = None

    def request(self, sources, visible):
        window = tuple(sources.items()), visible
        if window != self._window:
            self._window = window
            self._retry_at = 0.0
        self.pump()

    def pump(self):
        if self._pending is not None:
            if not self._pending.done():
                return
            error = self._pending.exception()
            if error is not None:
                files_log.warning('Files thumbnail worker: %s', error)
                self._retry_at = float('inf')
            self._pending = None
        if time.monotonic() >= self._retry_at:
            self._pending = self.cache.executor().submit(self._run)

    def _run(self):
        window = self._window
        entries, visible = window
        wanted = dict(entries)
        if self.ready.keys() - wanted.keys():
            self.ready = {key: pixels for key, pixels in self.ready.items() if key in wanted}
        self._attempts = {key: attempt for key, attempt in self._attempts.items() if key in wanted}
        delay = float('inf')
        for index, (key, source) in enumerate(entries):
            if self._window is not window:
                return
            if key in self.ready:
                continue
            attempted_source, retry = self._attempts.get(key, (None, 0.0))
            now = time.monotonic()
            if attempted_source == source and now < retry:
                delay = min(delay, retry - now)
                continue
            if index >= visible and (not self.idle() or self.cache.pending is not None):
                delay = min(delay, .15)
                break
            try:
                if available_kib() < MIN_AVAILABLE_KIB:
                    delay = min(delay, .5)
                    break
                pixels = self._load(key, source)
            except (OSError, ValueError, RuntimeError, MemoryError, ImportError) as error:
                files_log.warning('Thumbnail %s: %s', key[0], error)
                pixels = None
            if pixels is None:
                wait = 30 if source else float('inf')
                self._attempts[key] = source, time.monotonic() + wait
                delay = min(delay, wait)
            elif key in dict(self._window[0]):
                self.ready = self.ready | {key: pixels}
        if self._window is window:
            self._retry_at = time.monotonic() + delay

'''
source = source[:a] + window + source[b:]
source = source.replace('self.decoder is None:\n            return None\n        pixels = convert(*self.decoder.decode_path(source))',
                        'self.cache.decoder is None:\n            return None\n        pixels = convert(*self.cache.decoder.decode_path(source))')
source = source.replace("                    if entry.name.endswith('.xrgb') and entry.is_file(follow_symlinks=False):",
                        "                    if entry.name.startswith('.files-write-') and entry.is_file(follow_symlinks=False):\n"
                        "                        os.unlink(entry.path)\n"
                        "                    if entry.name.endswith('.xrgb') and entry.is_file(follow_symlinks=False):")
source = source.replace('tempfile.NamedTemporaryFile(dir=self.directory, delete=False)',
                        "tempfile.NamedTemporaryFile(dir=self.directory, prefix='.files-write-', delete=False)")
filename.write_text(source)
