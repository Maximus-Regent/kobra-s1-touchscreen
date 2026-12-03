"""Measure synthetic release to reference pixels on rp.py's scanned-out page."""
import ctypes as ct
import fcntl
from hashlib import sha256
import json
import mmap
import os
from pathlib import Path
from statistics import median
import struct
import sys
import time

import rp


NAMES = ('home', 'filament', 'files', 'controls', 'settings')
TAP_Y = (46, 126, 206, 286, 430)
LENGTH = 800 * 480 * 4
POINTS = [(x, y) for y in range(14, 480, 37) for x in range(112, 800, 31)]
POINTS.extend((x, y) for y in range(24, 38, 5) for x in range(205, 440, 6))
PIXELS = tuple((((479 - y) * 800) + (799 - x)) * 4 for x, y in POINTS)
RAIL = tuple((((479 - y) * 800) + (799 - 18)) * 4 for y in TAP_Y)


def selected_rail(signature, tab):
    tail = signature[-len(RAIL) * 3:]
    markers = [tail[i:i + 3] for i in range(0, len(tail), 3)]
    chosen = markers[tab]
    return len(set(markers)) == 2 and markers.count(chosen) == 1


class Probe(rp.Drm):
    def _map(self, fb):
        try:
            return super()._map(fb)
        except (OSError, ValueError):
            selected, who, _ = rp.fbid()
            if selected == fb and who == 'fbcon':
                with open('/dev/fb0', 'rb', buffering=0) as console:
                    self.maps[fb] = mmap.mmap(console.fileno(), LENGTH, prot=mmap.PROT_READ)
                return self.maps[fb]
            command = rp.FbCmd(fb_id=fb)
            fcntl.ioctl(self.fd, 0xC01C64AD, command)
            flags = ct.c_int()
            self.lib.drmPrimeHandleToFD.argtypes = (ct.c_int, ct.c_uint32, ct.c_uint32, ct.POINTER(ct.c_int))
            if self.lib.drmPrimeHandleToFD(self.fd, command.handle, os.O_CLOEXEC, ct.byref(flags)):
                raise RuntimeError('Cannot map selected CMA framebuffer')
            try:
                self.maps[fb] = mmap.mmap(flags.value, LENGTH, prot=mmap.PROT_READ)
            finally:
                os.close(flags.value)
                fcntl.ioctl(self.fd, 0x40086409, struct.pack('=II', command.handle, 0))
            return self.maps[fb]

    def sample(self):
        fb = self.current()
        pixels = self._map(fb)
        signature = b''.join(pixels[i:i+3] for i in PIXELS + RAIL)
        return fb, signature

    def digest(self):
        fb = self.current()
        raw = self._map(fb)[:LENGTH]
        return sha256(raw[0::4] + raw[1::4] + raw[2::4]).hexdigest()


def release(touch, tab, track):
    rp.touch(touch, 49, TAP_Y[tab], True, track)
    time.sleep(.093)
    when = time.monotonic_ns()
    rp.touch(touch, 49, TAP_Y[tab], False, 0)
    return when


def stat(pid):
    fields = Path(f'/proc/{pid}/stat').read_text().rsplit(')', 1)[1].split()
    status = Path(f'/proc/{pid}/status').read_text().splitlines()
    memory = Path('/proc/meminfo').read_text().splitlines()
    rollup_path = Path(f'/proc/{pid}/smaps_rollup')
    rollup = rollup_path.read_text().splitlines() if rollup_path.exists() else []
    return (int(fields[11]) + int(fields[12]), *(line for line in status if line.startswith(('VmRSS:', 'VmHWM:'))),
            *(line for line in rollup if line.startswith(('Pss:', 'Pss_Anon:', 'Pss_File:', 'Private_Dirty:'))),
            *(line for line in memory if line.startswith(('CmaFree:', 'CmaReleased:', 'MemAvailable:'))))


def visible_stale(probe, touch, old, trace, runtime):
    temperature = runtime / 'temperature'
    temperature.write_text('179')
    time.sleep(1.2)
    released = release(touch, 3, 1300)
    observed = []
    while time.monotonic_ns() - released < 500_000_000:
        fb, sig = probe.sample()
        if not observed or (fb, sig) != observed[-1][0:2]:
            observed.append((fb, sig, time.monotonic_ns()))
        time.sleep(.001)
    corrected = probe.sample()[1]
    if corrected[-len(RAIL)*3:] != old[-len(RAIL)*3:] or corrected == old:
        print('STALE_MS unmeasured: Controls or the changed temperature did not arrive', flush=True)
        return
    events = [json.loads(line) for line in trace if line.startswith('[')]

    def visible_at(signature):
        for fb, sig, seen in observed:
            if sig == signature:
                events_for_fb = [t for t, ident in events if ident == fb and released <= t <= seen + 14_000_000]
                return min(events_for_fb, default=seen)
        return None

    first, final = visible_at(old), visible_at(corrected)
    print('STALE_MS', 'unobserved' if first is None or final is None else (final - first) / 1e6,
          'changes', len(observed), 'corrected hash', probe.digest(), flush=True)


def main():
    arm, pid, trace_path, count = sys.argv[1:]
    training = arm == 'A1'
    fx = arm.startswith('FX')
    plan = (1, 2, 3, 4, 0)
    probe = Probe()
    refs_path = Path('reference.json')
    refs = {} if training else json.loads(refs_path.read_text())
    with open('/dev/input/event0', 'wb', buffering=0) as touch, open(trace_path) as trace:
        cold = stat(pid)
        time.sleep(4)
        start = time.monotonic()
        before = stat(pid)
        time.sleep(5)
        print('warmup', cold, before, flush=True)
        print('idle', time.monotonic() - start, before, stat(pid), flush=True)
        if training:
            for k in plan:
                release(touch, k, 1000 + k)
                time.sleep(.65)
                sig = probe.sample()[1]
                assert selected_rail(sig, k), (NAMES[k], sig[-len(RAIL) * 3:].hex())
                refs[NAMES[k]] = (sig.hex(), probe.digest())
            assert len({signature for signature, _ in refs.values()}) == len(plan)
            refs_path.write_text(json.dumps(refs))
        values, first_values = [], []
        for sample in range(int(count)):
            k = plan[sample % len(plan)]
            tab = NAMES[k]
            target = bytes.fromhex(refs[tab][0])
            _, prior = probe.sample()
            released = release(touch, k, 1100 + sample)
            first = end = None
            limit = time.monotonic() + 1.2
            while time.monotonic() < limit:
                fb, sig = probe.sample()
                if first is None and sig[:-len(RAIL)*3] != prior[:-len(RAIL)*3]:
                    first = fb, time.monotonic_ns()
                if sig == target:
                    end = fb, time.monotonic_ns()
                    break
                time.sleep(.001)
            time.sleep(.29)
            trace_events = [json.loads(line) for line in trace if line.startswith('[')]

            def ms(frame):
                if frame is None:
                    return None
                frame_id, observed = frame
                actual = [ts for ts, fid in trace_events if fid == frame_id and released <= ts <= observed + 15_000_000]
                return (min(actual, key=lambda ts: abs(ts - observed), default=observed) - released) / 1e6

            # Polling is the pixel predicate. Event time refines its completion
            # only if this framebuffer has a flip in the same observation window.
            done_ms, first_ms = ms(end), ms(first)
            print(json.dumps(dict(arm=arm, sample=sample, tab=tab, release_ns=released,
                                  first=first_ms, done=done_ms)), flush=True)
            if done_ms is not None:
                values.append(done_ms)
            if first_ms is not None:
                first_values.append(first_ms)
        for k in plan:
            release(touch, k, 1200 + k)
            time.sleep(.55)
            digest = probe.digest()
            print('HASH', NAMES[k], digest, 'equal', digest == refs[NAMES[k]][1], flush=True)
        if arm == 'B2':
            visible_stale(probe, touch, bytes.fromhex(refs['controls'][0]), trace, Path('/tmp/instant-nav'))
        if fx:
            print('transition samples', len(first_values), first_values, flush=True)
        if values:
            print('SUMMARY', arm, len(values), 'median', round(median(values), 2),
                  'p95', sorted(values)[(len(values) * 95 + 99) // 100 - 1], flush=True)


if __name__ == '__main__':
    main()
