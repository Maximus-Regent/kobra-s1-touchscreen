"""Compare loader stages on host LVGL with the manifest and frame-zero data evicted."""
import argparse
import ctypes as c
import importlib.util
import json
import mmap
import os
from pathlib import Path
from statistics import median
import sys
import tempfile

import lvgl as lv

import hero3d


home = Path(__file__).resolve().parent
track = home.parents[1]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('pack', nargs='?', type=Path, default=track.parents[1] / 'project/model3d/device/kobra_printer')
parser.add_argument('out_dir', nargs='?', type=Path, default=home / 'checks')
args = parser.parse_args()
pack = args.pack.resolve()
sys.path.insert(0, str(track / 'perf'))
from cold_profile import ColdProfile, evict_rest_data


def resident_pages(path):
    with path.open('rb') as source, mmap.mmap(source.fileno(), 0, access=mmap.ACCESS_COPY) as mapping:
        result = (c.c_ubyte * ((len(mapping) + mmap.PAGESIZE - 1) // mmap.PAGESIZE))()
        addr = c.addressof(c.c_char.from_buffer(mapping))
        if mincore(addr, len(mapping), result) != 0:
            raise OSError(c.get_errno(), f'mincore: {path.name}')
        return sum(bool(flags & 1) for flags in result)


def one(runtime, light, cache, colour=None):
    files = evict_rest_data(pack)
    pages = sum(resident_pages(path) for path in files)
    assert pages == 0, f'{pages} pages resident after targeted eviction'
    root = lv.obj(None)
    kwargs = {}
    if runtime is hero3d:
        kwargs.update(widget_event=event, delete_widgets=delete)
    profile = ColdProfile(runtime)
    with profile.measure('init'):
        hero = runtime.Hero3D(pack, display, None, lambda: light, lambda: False, lambda: False,
                             cache_dir=cache, **kwargs)
    hero.intro_pending = None
    if colour is not None:
        hero.set_color(colour)
    with profile.measure('attach'):
        assert hero.attach(root, 104, 52)
    assert hero.frame == 0 and hero.variant == light and hero.color == colour and not hero.from_cache
    for phase in profile.samples.values():
        for read in phase['file_reads']:
            read['path'] = Path(read['path']).relative_to(pack).as_posix()
    if runtime is design:
        hero.detach()
    delete(root)
    return profile.samples


def report(trials):
    output = {}
    for phase in ('init', 'attach'):
        parts = [trial[phase] for trial in trials]
        output[phase] = {k: round(median(p[k] for p in parts), 3)
                         for k in parts[0] if k not in ('rest', 'file_reads')}
        output[phase]['rest'] = {}
        for variant in parts[0]['rest']:
            frames = [p['rest'][variant][0] for p in parts]
            output[phase]['rest'][variant] = {k: round(median(f[k] for f in frames), 3) for k in frames[0]}
    totals = [trial['init']['total_ms'] + trial['attach']['total_ms'] for trial in trials]
    output['init_attach_ms'] = dict(median=round(median(totals), 3),
                                    min=round(min(totals), 3), max=round(max(totals), 3))
    return output


libc = c.CDLL(None, use_errno=True)
mincore = libc.mincore
mincore.argtypes = [c.c_void_p, c.c_size_t, c.c_void_p]
mincore.restype = c.c_int
spec = importlib.util.spec_from_file_location('measured_design_hero', str(track / 'hero3d.py'))
design = importlib.util.module_from_spec(spec)
spec.loader.exec_module(design)
os.environ['KOBRA_HERO_DIR'] = str(pack)
os.environ.pop('KOBRA_HERO_INTRO', None)
lv.init()
display = lv.display_create(800, 480)


def event(obj, fn, code):
    if '_callbacks' not in vars(obj):
        obj._callbacks = {}
    return obj.add_event_cb(fn, code, None)


def delete(obj):
    obj.delete()


samples = {}
first_attach = {}
args.out_dir.mkdir(parents=True, exist_ok=True)
with tempfile.TemporaryDirectory(dir=args.out_dir) as cache:
    for light in (False, True):
        lamp = 'light_on' if light else 'light_off'
        pairs = {'design': [], 'integ': []}
        for pair in range(11):
            arms = (('design', design), ('integ', hero3d))
            for name, runtime in arms if pair % 2 == 0 else reversed(arms):
                result = one(runtime, light, cache)
                if pair:
                    pairs[name].append(result)
        samples[lamp] = pairs
        fresh_load = one(hero3d, light, cache, 0xF2F2EE)
        first_attach[lamp] = {}
        for name, trial in (('bare', pairs['integ'][0]), ('F2F2EE', fresh_load)):
            reads = trial['attach']['file_reads']
            first_attach[lamp][name] = dict(file_reads=reads, bytes=sum(read['bytes'] for read in reads))

summary = {lamp: {name: report(rows) for name, rows in pairs.items()} for lamp, pairs in samples.items()}
manifest = pack / 'manifest.json'
evidence = dict(pack_id=json.loads(manifest.read_text())['pack_id'],
                pack_bytes=sum(path.stat().st_size for path in pack.rglob('*') if path.is_file()),
                manifest_bytes=manifest.stat().st_size, first_attach=first_attach,
                page_residency_after_eviction=0, pairs_per_light=10, summary=summary, samples=samples)
output = args.out_dir / 'cold-profile.json'
output.write_text(json.dumps(evidence, indent=2) + '\n')
print(json.dumps(summary, indent=2))
