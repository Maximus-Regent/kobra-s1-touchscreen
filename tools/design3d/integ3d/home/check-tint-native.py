"""Measure a full tint job and compare the native cache to the Python reference."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory, TemporaryFile
import time
import zlib

import hero3d
from hero_tint import (CHILD_MIN_AVAILABLE_KIB, MIN_AVAILABLE_KIB, RUN_MIN_AVAILABLE_KIB,
                       available_kib, worker_command, worker_plan)


def run(command, stdin):
    start = time.monotonic()
    hwm, rss, samples = 0, 0, 0
    available = available_kib()
    with subprocess.Popen(command, stdin=stdin, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as child:
        status = Path('/proc') / str(child.pid) / 'status'
        smaps = status.with_name('smaps_rollup')
        while child.poll() is None:
            try:
                for line in status.read_text().splitlines():
                    if line.startswith('VmHWM:'):
                        samples += 1
                        hwm = max(hwm, int(line.split()[1]))
                        break
                # Small processes can be below the kernel's RSS accounting granularity.
                for line in smaps.read_text().splitlines():
                    if line.startswith('Rss:'):
                        rss = max(rss, int(line.split()[1]))
                        break
            except (FileNotFoundError, ProcessLookupError):
                pass
            available = min(available, available_kib())
            time.sleep(.01)
        stdout, stderr = child.communicate()
    elapsed = time.monotonic() - start
    if child.returncode:
        raise subprocess.CalledProcessError(child.returncode, command, stdout, stderr)
    assert samples, 'no live VmHWM sample'
    return dict(wall_s=round(elapsed, 4), peak_vmhwm_kib=hwm, max_sampled_smaps_rss_kib=rss,
                vmhwm_samples=samples, min_host_available_kib=available)


def native_run(binary, assets, cache, signature, prefix=()):
    with TemporaryFile(dir=cache.parent) as plan:
        worker_plan(assets, plan)
        cmd = worker_command(binary, assets, cache, signature, os.getpid())
        return run([*cmd[:3], *prefix, *cmd[3:]], plan)


def verify(assets, cache, reference, result):
    files = sorted(cache.glob('light_*/f*.z'))
    assert len(files) == assets.count * 2 and len(files) == len(list(reference.glob('light_*/f*.z')))
    assert (cache / 'source').read_text().strip() == (cache / 'complete').read_text().strip() == assets.identity
    for file in files:
        other = reference / file.relative_to(cache)
        assert zlib.decompress(file.read_bytes()) == zlib.decompress(other.read_bytes()), file
    result['frames'] = len(files)
    result['frames_per_second'] = round(len(files) / result['wall_s'], 2)
    result['cache_bytes'] = sum(file.stat().st_size for file in files)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('pack', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--host', required=True, type=Path)
    parser.add_argument('--arm', type=Path)
    args = parser.parse_args()
    pack = args.pack.resolve()
    args.output.mkdir(parents=True, exist_ok=True)
    assets = hero3d._Assets(pack)
    report = dict(pack_id=assets.identity, results={}, start_gate_kib=MIN_AVAILABLE_KIB,
                  parent_cancel_kib=RUN_MIN_AVAILABLE_KIB, child_cancel_kib=CHILD_MIN_AVAILABLE_KIB,
                  host_binary_sha256=hashlib.sha256(args.host.read_bytes()).hexdigest())
    if args.arm:
        report['arm_binary_sha256'] = hashlib.sha256(args.arm.read_bytes()).hexdigest()
    with TemporaryDirectory(dir=args.output) as tmp:
        root = Path(tmp)
        for colour in ('ffffff', 'e53935'):
            baseline = root / 'reference'
            python = Path(__file__).with_name('hero_tint.py')
            source = run(['nice', '-n', '19', sys.executable, '-B', str(python), str(pack), str(baseline), colour],
                         subprocess.DEVNULL)
            source['frames'] = assets.count * 2
            source['frames_per_second'] = round(source['frames'] / source['wall_s'], 2)
            source['cache_bytes'] = sum(p.stat().st_size for p in (baseline / colour).glob('light_*/f*.z'))
            output = dict(python_reference=source)
            jobs = [('host', args.host.resolve(), ())]
            if args.arm:
                jobs.append(('arm_emulated', args.arm.resolve(), ('qemu-arm', '-cpu', 'cortex-a7')))
            for platform, binary, prefix in jobs:
                cache = root / platform
                result = native_run(binary, assets, cache, colour, prefix)
                output[platform] = verify(assets, cache / colour, baseline / colour, result)
                if colour == 'e53935':
                    assert not (cache / 'ffffff').exists(), 'old signature was not pruned'
            report['results'][colour] = output

        cache = root / 'host'
        bucket = cache / colour
        existing, missing = bucket / 'light_on/f000.z', bucket / 'light_off/f000.z'
        stamp, original = existing.stat().st_mtime_ns, missing.read_bytes()
        missing.unlink()
        (bucket / 'complete').unlink()
        with TemporaryFile(dir=root) as plan:
            worker_plan(assets, plan)
            cmd = worker_command(args.host.resolve(), assets, cache, colour, 1)
            check = subprocess.run(cmd, stdin=plan, capture_output=True)
            assert check.returncode and b'parent app exited' in check.stderr and not missing.exists()
            plan.seek(0)
            cmd[-1] = str(os.getpid())
            subprocess.run(cmd, stdin=plan, check=True)
        assert missing.read_bytes() == original and existing.stat().st_mtime_ns == stamp
        assert (bucket / 'complete').is_file()
        report['checks'] = ['native decoded pixels match Python reference', 'old signature pruned',
                            'parent exit guard', 'resume retains completed frames']
    (args.output / 'tint-native.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
