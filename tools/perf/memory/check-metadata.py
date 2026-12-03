"""Exercise both successful and failed metadata through the real worker loop."""
import json
import logging
import queue
import sys
import threading
import time
import tracemalloc

sys.path.insert(0, sys.argv[1])
import moon


def read(path, wait):
    if path.startswith('missing'):
        raise FileNotFoundError(path)
    return {'tools': [{'type': 'PLA', 'note': path * 5}]}


logging.disable(logging.CRITICAL)
moon._meta_moonraker = read
tracemalloc.start()
client = moon.Moon.__new__(moon.Moon)
client._want = queue.Queue()
client._meta_ready = threading.Event()
client._meta_ready.set()
client._meta, client._meta_fail, client._by_path = {}, {}, {}
client._queued = set()
client._files_meta_wanted = ()
client.notify = lambda: None
client.meta_ver = 0
threading.Thread(target=client._meta_loop, daemon=True).start()
for index in range(1200):
    for kind in ('job', 'missing'):
        client.meta(f'{kind}-{index}.gcode')
deadline = time.monotonic() + 10
while client.meta_ver < 2400 and time.monotonic() < deadline:
    time.sleep(.01)
assert client.meta_ver == 2400
assert 'job-1199.gcode' in client._meta
assert 'missing-1199.gcode' in client._meta_fail
if hasattr(moon, 'META_CACHE_LIMIT'):
    assert len(client._meta) == len(client._meta_fail) == moon.META_CACHE_LIMIT
    assert 'job-0.gcode' not in client._meta
print(json.dumps(dict(success=len(client._meta), failure=len(client._meta_fail),
                      current_bytes=tracemalloc.get_traced_memory()[0])))
