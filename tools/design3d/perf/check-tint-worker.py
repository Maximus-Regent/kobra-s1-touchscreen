"""Exercise rest-first order, resume, pruning, and app worker lifecycle offline."""
import json
from contextlib import ExitStack
from io import BytesIO
import os
import subprocess
import sys
import tempfile
import time
import zlib
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import patch


track = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(track))
sys.modules['lvgl'] = NS()
import hero3d
import hero_tint
from hero_tint import MIN_AVAILABLE_KIB, frame_order, generate


assert list(frame_order(8)) == [0, 1, 7, 2, 6, 3, 5, 4]
assert set(frame_order(72)) == set(range(72))
native = getattr(hero3d, 'NATIVE_TINT', None)
if native is not None:
    assert (MIN_AVAILABLE_KIB, hero3d.RUN_MIN_AVAILABLE_KIB, hero_tint.CHILD_MIN_AVAILABLE_KIB) == (69632, 67584, 64512)


def check_child_guard(pack, frames, root):
    meminfo = root / 'meminfo'
    binary = root / 'hero_tint_probe'
    source = track / 'hero_tint_worker.c'
    subprocess.run(['cc', '-std=c11', '-Wall', '-Wextra', '-Werror',
                    f'-DHERO_TINT_MEMINFO="{meminfo}"', str(source), '-lz', '-o', str(binary)], check=True)
    cache = root / 'native-cache'
    rows = []
    for row in frames:
        bases = [(str(pack / row[name]), (pack / row[name]).stat().st_size) for name in ('light_off', 'light_on')]
        mask = pack / row['filament']['light_on']['mask']['file']
        rows.append((bases, [(None, None), (None, (str(mask), 0, 0, 2, 2, mask.stat().st_size))]))
    assets = NS(count=len(rows), frames=rows, width=2, height=2, identity='f' * 64)
    cmd = hero_tint.worker_command(binary, assets, cache, '112233', os.getpid())

    def available(value):
        temp = meminfo.with_suffix('.tmp')
        temp.write_text(f'MemAvailable: {value} kB\n')
        temp.replace(meminfo)

    guard = hero_tint.CHILD_MIN_AVAILABLE_KIB
    available(guard - 1)
    check = subprocess.run(cmd, input=b'', capture_output=True)
    assert check.returncode and b'insufficient available memory' in check.stderr and not cache.exists()

    available(guard)
    first, full = BytesIO(), BytesIO()
    hero_tint.worker_plan(NS(**{**vars(assets), 'count': 1}), first)
    hero_tint.worker_plan(assets, full)
    saved = cache / '112233/light_off/f000.z'
    with subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE) as child:
        try:
            child.stdin.write(first.getvalue())
            child.stdin.flush()
            deadline = time.monotonic() + 5
            while not saved.is_file() and child.poll() is None and time.monotonic() < deadline:
                time.sleep(.01)
            assert saved.is_file(), 'worker did not admit work at 63 MiB'
            stamp = saved.stat().st_mtime_ns
            available(guard - 1)
            try:
                child.stdin.write(full.getvalue()[len(first.getvalue()):])
                child.stdin.flush()
            except BrokenPipeError:
                pass
        finally:
            try:
                child.stdin.close()
            except BrokenPipeError:
                pass
            child.stdin = None
        _, error = child.communicate(timeout=5)
        assert child.returncode and b'insufficient available memory' in error
    marker = cache / '112233/complete'
    assert not marker.exists()
    available(guard)
    subprocess.run(cmd, input=full.getvalue(), check=True)
    assert marker.is_file() and saved.stat().st_mtime_ns == stamp
    print('native child independently aborts below 63 MiB, preserving resumable output')


with tempfile.TemporaryDirectory(dir=track / 'perf') as temp:
    pack, cache = Path(temp) / 'pack', Path(temp) / 'cache'
    frames = []
    for folder in ('light_on', 'light_off', 'filament'):
        (pack / folder).mkdir(parents=True)
    for i in range(4):
        mask = dict(file=f'filament/m_f{i:03d}.a8.z', x=0, y=0, w=2, h=2)
        row = dict(index=i, light_on=f'light_on/f{i:03d}.z', light_off=f'light_off/f{i:03d}.z',
                   filament={'light_on': {'mask': mask}})
        for variant in ('light_on', 'light_off'):
            (pack / row[variant]).write_bytes(zlib.compress(bytes((12, 64, 240, 255)) * 4))
        (pack / mask['file']).write_bytes(zlib.compress(bytes((0, 1, 253, 255)), 9))
        frames.append(row)
    (pack / 'manifest.json').write_text(json.dumps(dict(format='xrgb8888-zlib', mask_format='a8-zlib',
                                                        frame_count=4, width=2, height=2, frames=frames)))
    generate(pack, cache, 'none')
    assert not cache.exists()
    python_min = getattr(hero_tint, 'PYTHON_MIN_AVAILABLE_KIB', MIN_AVAILABLE_KIB)
    with patch.object(hero_tint, 'available_kib', return_value=python_min - 1):
        try:
            generate(pack, cache, '112233')
        except InterruptedError:
            assert not cache.exists()
        else:
            raise AssertionError('worker started below the floor')
    generate(pack, cache, '112233')
    bucket = cache / '112233'
    untouched, missing = bucket / 'light_on/f000.z', bucket / 'light_off/f003.z'
    first_stamp, expected = untouched.stat().st_mtime_ns, missing.read_bytes()
    missing.unlink()
    generate(pack, cache, '112233')
    assert untouched.stat().st_mtime_ns == first_stamp and missing.read_bytes() == expected
    generate(pack, cache, '334455')
    assert not bucket.exists() and (cache / '334455' / 'complete').is_file()
    if native is not None:
        check_child_guard(pack, frames, Path(temp))


h = hero3d.Hero3D.__new__(hero3d.Hero3D)
h.ok = True
h.set_color = lambda color: None
h.cache_path = None
h._locate_cache = lambda: None
h.assets = NS(identity='test', compressed=True, root=Path('/unused'))
h.cache_dir = Path('/unused')
h.cache_sig, h.worker_sig = 'ffffff', None
h.cache_worker, h.worker_stopping, h.worker_retry = None, False, 0
state = NS(printing=True, available=MIN_AVAILABLE_KIB + 4 * 1024)
h.is_printing = lambda: state.printing
with ExitStack() as mocks:
    popen = mocks.enter_context(patch.object(hero3d.subprocess, 'Popen'))
    mocks.enter_context(patch.object(hero3d, 'available_kib', lambda: state.available))
    if native is not None:
        binary = NS(is_file=lambda: True)
        mocks.enter_context(patch.object(hero3d, 'NATIVE_TINT', binary))
        plan = mocks.enter_context(patch.object(hero3d, 'worker_plan'))
        h.assets.width = h.assets.height = h.assets.count = 2
    child = popen.return_value
    child.poll.return_value = None
    h.poll_tint(0xffffff)
    popen.assert_not_called()
    state.printing = False
    h.poll_tint(0xffffff)
    h.poll_tint(0xffffff)
    popen.assert_called_once()
    if native is not None:
        state.available = hero3d.RUN_MIN_AVAILABLE_KIB
        h.poll_tint(0xffffff)
        child.terminate.assert_not_called()
        state.available -= 1
        h.poll_tint(0xffffff)
        child.terminate.assert_called_once()
        child.poll.return_value = -15
        state.available = MIN_AVAILABLE_KIB - 1
        h.poll_tint(0xffffff)
        assert h.cache_worker is None
        popen.assert_called_once()
        child.poll.return_value = None
        child.terminate.reset_mock()
        state.available = MIN_AVAILABLE_KIB
        h.poll_tint(0xffffff)
    state.printing = True
    h.poll_tint(0xffffff)
    child.terminate.assert_called_once()
    child.poll.return_value = -15
    h.poll_tint(0xffffff)
    state.printing, state.available = False, MIN_AVAILABLE_KIB - 1
    h.poll_tint(0xffffff)
    assert popen.call_count == (2 if native else 1)
    state.available = MIN_AVAILABLE_KIB
    if native is not None:
        plan.side_effect = lambda *_: setattr(state, 'available', MIN_AVAILABLE_KIB - 1)
        h.poll_tint(0xffffff)
        assert popen.call_count == 2
        plan.side_effect = None
        state.available = MIN_AVAILABLE_KIB
    h.poll_tint(0xffffff)
    assert popen.call_count == (3 if native else 2)
reaped = ''
if 'reap' in hero3d.Hero3D._stop_worker.__code__.co_varnames:
    from unittest.mock import Mock

    # Teardown must collect the worker's exit status: wait briefly, then kill.
    for slow in (False, True):
        child = Mock()
        child.wait.side_effect = [subprocess.TimeoutExpired('hero_tint', .2), 0] if slow else [0]
        h.cache_worker, h.worker_stopping = child, False
        h._stop_worker(reap=True)
        child.terminate.assert_called_once()
        assert child.wait.call_args_list[0].kwargs == {'timeout': .2}
        assert child.kill.called == slow and child.wait.call_count == 1 + slow
        assert h.cache_worker is None
    reaped = ', and reaps on teardown'
print(f'worker resumes partial frames, prunes old signatures, stops for printing, '
      f'respects {MIN_AVAILABLE_KIB // 1024} MiB{reaped}')
