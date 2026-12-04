"""Prove all visible ACE colours retain their native tint packs together."""
import json
from pathlib import Path
import sys
import tempfile
import time
from types import SimpleNamespace


app, worker = map(lambda value: Path(value).resolve(), sys.argv[1:])
sys.path.insert(0, str(app))
import hero3d
import rich_tints as r


r.WORKER = worker
assets = hero3d._Assets(app / 'hero' / 'kobra_printer')
wanted = r.loaded_colours(dict(gate_color=['e53935', '#f2c200', '2e7d3200', '0d47a1'], gate_status=[1, 2, 1, 1]))
with tempfile.TemporaryDirectory() as output:
    cache = Path(output)
    hero = SimpleNamespace(ok=True, assets=assets, cache_dir=cache, cache_worker=None, worker_sig=None,
                           worker_stopping=False, _locate_cache=lambda: None)
    hero.stop_tint = lambda: hero.cache_worker.terminate()
    controller = r.RichTints(hero, can_grow=lambda _: True)
    started = time.monotonic()
    while time.monotonic() - started < 120:
        controller.service(time.monotonic(), wanted)
        if controller.ready():
            break
        time.sleep(.05)
    assert controller.complete == set(wanted) and hero.cache_worker is None
    outputs = {}
    for signature in wanted:
        pack = r.rich_source(cache, signature)
        files = list(pack.glob(f'light_*/f*.{assets.codec}'))
        assert len(files) == 2 * assets.count
        outputs[signature] = dict(frames=len(files), stored_bytes=sum(file.stat().st_size for file in files))
    controller.service(time.monotonic(), wanted)
    assert hero.cache_worker is None
    print(json.dumps(dict(colours=outputs, elapsed_s=round(time.monotonic() - started, 2)), indent=2))
