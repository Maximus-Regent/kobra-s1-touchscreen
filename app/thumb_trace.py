"""Opt-in Files thumbnail timestamps written when the UI exits."""
import atexit
from collections import deque
import json
import time


class ThumbnailTrace:
    """Bounded, opt-in timestamps. Write only after the UI exits."""
    def __init__(self, path):
        self.events = deque(maxlen=4096)
        self.unflushed = deque(maxlen=32)
        self.flips = {}
        self.scanout = None
        self.path = path
        atexit.register(self.dump)

    def dump(self):
        with open(self.path, 'w', encoding='utf-8') as output:
            output.writelines(json.dumps(event) + '\n' for event in self.events.copy())

    def note(self, stage, key, start=None, *, route=None):
        ns = time.monotonic_ns()
        self.events.append(dict(ns=ns, stage=stage, key=key, start=start, route=route))

    def publish(self, key, start):
        self.note('publication', key, start)
        self.unflushed.append(key)

    def flush(self, scanout):
        if self.scanout is not scanout:
            self.flips.clear()
            self.scanout = scanout
        if not self.unflushed:
            return
        if scanout is None:
            for key in self.unflushed:
                self.note('framebuffer', key)
        else:
            page = scanout._prepared or scanout._pending
            if page is None:
                return
            self.flips.setdefault(page, []).extend(self.unflushed)
            for key in self.unflushed:
                self.note('flush', key)
        self.unflushed.clear()

    def complete(self, page, timestamp):
        for key in self.flips.pop(page, ()):
            self.events.append(dict(ns=timestamp, stage='scanout', key=key))
