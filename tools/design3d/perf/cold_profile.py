"""Split a cold Home constructor and attachment into file, decode and UI costs."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
from time import perf_counter_ns
from types import SimpleNamespace


def ms_since(start):
    return (perf_counter_ns() - start) / 1e6


def evict_rest_data(root):
    manifest = root / 'manifest.json'
    rest = next(row for row in json.loads(manifest.read_text())['frames'] if row['index'] == 0)
    files = [root / rest[variant] for variant in ('light_on', 'light_off')]
    files.extend(root / layer['file'] for layers in rest.get('filament', {}).values() for layer in layers.values())
    files.append(manifest)
    for path in files:
        with path.open('rb') as source:
            os.fsync(source.fileno())
            os.posix_fadvise(source.fileno(), 0, 0, os.POSIX_FADV_DONTNEED)
    return files


class ColdProfile:
    def __init__(self, runtime):
        self.runtime = runtime
        self.samples = {}

    @contextmanager
    def measure(self, phase):
        runtime = self.runtime
        asset_cls, inflate_cls, hero_cls = runtime._Assets, runtime._Inflater, runtime.Hero3D
        buffer_cls = runtime._Buffer
        assets_init, decode, read_base = asset_cls.__init__, inflate_cls.decode, hero_cls._read_base
        inflater_init, buffer_init = inflate_cls.__init__, buffer_cls.__init__
        read_into, json, path = runtime._read_into, runtime.json, runtime.Path
        sample = dict(manifest_read_ms=0., manifest_parse_ms=0., assets_ms=0.,
                      inflater_setup_ms=0., buffer_setup_ms=0., rest={}, file_reads=[])
        active = None

        class MeasuredPath(type(Path())):
            def read_text(self, *args, **kwargs):
                start = perf_counter_ns()
                result = super().read_text(*args, **kwargs)
                if self.name == 'manifest.json':
                    sample['manifest_read_ms'] += ms_since(start)
                return result

        def parse(*args, **kwargs):
            start = perf_counter_ns()
            result = json.loads(*args, **kwargs)
            sample['manifest_parse_ms'] += ms_since(start)
            return result

        def assets(*args, **kwargs):
            start = perf_counter_ns()
            try:
                return assets_init(*args, **kwargs)
            finally:
                sample['assets_ms'] += ms_since(start)

        def measure_setup(original, key):
            def timed(*args, **kwargs):
                start = perf_counter_ns()
                try:
                    return original(*args, **kwargs)
                finally:
                    sample[key] += ms_since(start)
            return timed

        def read(path, buffer, size):
            start = perf_counter_ns()
            try:
                return read_into(path, buffer, size)
            finally:
                if active is not None:
                    active['read_and_length_check_ms'] += ms_since(start)
                    active['bytes'] += size
                sample['file_reads'].append(dict(path=str(path), bytes=size))

        def decompress(*args, **kwargs):
            start = perf_counter_ns()
            try:
                return decode(*args, **kwargs)
            finally:
                if active is not None:
                    active['inflate_and_validation_ms'] += ms_since(start)

        def base(hero, frame, light, bank):
            nonlocal active
            if frame != 0:
                return read_base(hero, frame, light, bank)
            name = 'light_on' if light else 'light_off'
            active = dict(read_and_length_check_ms=0., inflate_and_validation_ms=0., bytes=0)
            start = perf_counter_ns()
            try:
                return read_base(hero, frame, light, bank)
            finally:
                active['total_ms'] = ms_since(start)
                sample['rest'].setdefault(name, []).append(active)
                active = None

        runtime.Path, runtime.json = MeasuredPath, SimpleNamespace(loads=parse)
        asset_cls.__init__, inflate_cls.decode, hero_cls._read_base = assets, decompress, base
        inflate_cls.__init__ = measure_setup(inflater_init, 'inflater_setup_ms')
        buffer_cls.__init__ = measure_setup(buffer_init, 'buffer_setup_ms')
        runtime._read_into = read
        start = perf_counter_ns()
        try:
            yield
        finally:
            sample['total_ms'] = ms_since(start)
            runtime.Path, runtime.json = path, json
            asset_cls.__init__, inflate_cls.decode, hero_cls._read_base = assets_init, decode, read_base
            inflate_cls.__init__, buffer_cls.__init__ = inflater_init, buffer_init
            runtime._read_into = read_into
            sample['asset_index_ms'] = sample['assets_ms'] - sample['manifest_read_ms'] - sample['manifest_parse_ms']
            rest = sum(read['total_ms'] for variant in sample['rest'].values() for read in variant)
            sample['other_ms'] = sample['total_ms'] - sample['assets_ms'] - rest
            self.samples[phase] = sample
