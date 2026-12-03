"""Panel-only compositor tests, with no input or printer API activity."""
import json
import os
from pathlib import Path
import sys
import time

from fx_scanout import Scanout
from fx_transition import BYTES, Compositor, H, RgaJobRejected, Transition, W, ffi


def emit(event, **fields):
    print(json.dumps(dict(event=event, **fields)), flush=True)


def load_raw(compositor, path, index):
    with compositor.pixels(index) as pixels, Path(path).open('rb', buffering=0) as raw:
        if raw.readinto(ffi.buffer(pixels, BYTES)) != BYTES or raw.read(1):
            raise RuntimeError('Unexpected raw screen size')


def probe(compositor, mode):
    colors = (bytes((44, 90, 188, 255)), bytes((200, 132, 32, 255)))
    for index, color in enumerate(colors):
        with compositor.pixels(index) as pixels:
            data = ffi.buffer(pixels, BYTES)
            for y in range(13):
                start = y * W * 4
                data[start:start + 16 * 4] = color * 16
    if mode == 'copy':
        elapsed = compositor.operation('blit', 1, 0, 0, 8, 0, 16, 13)
        expected = colors[1][:3]
        x = 8
    else:
        elapsed = compositor.operation('blend', 0, 0, 0, 16, 13, 128)
        expected = [round((a * 127 + b * 128) / 255) for a, b in zip(*colors)][:3]
        x = 0
    result = compositor.device.pages[0][1]
    for y in range(13):
        for xx in range(x, x + 16):
            loc = (y * W + xx) * 4
            actual = result[loc:loc + 3]
            if any(abs(a - b) > (0 if mode == 'copy' else 2) for a, b in zip(actual, expected)):
                raise RuntimeError(f'{mode} pixel {(xx, y)} was {tuple(actual)}, expected {tuple(expected)}')
    emit('probe', mode=mode, rga_ns=elapsed, rgb=list(expected), checked=16 * 13)


def probe_blend_rotation(compositor):
    w, h = 16, 13
    pattern = [[bytes((x * 13, y * 17, x * 6 + y * 8, 0)) for x in range(w)] for y in range(h)]

    def write(index, rows):
        with compositor.pixels(index) as pixels:
            data = ffi.buffer(pixels, BYTES)
            for y, row in enumerate(rows):
                start = y * W * 4
                data[start:start + w * 4] = b''.join(row)

    write(0, [[bytes((41, 72, 93, 0))] * w for _ in range(h)])
    write(1, pattern)
    combined = compositor.operation('blend_rotate', 0, 0, 0, w, h, 128)
    write(1, [row[::-1] for row in pattern[::-1]])
    pre_rotated = compositor.operation('blend', 1, 0, 0, w, h, 128)
    pages = [page[1] for page in compositor.device.pages]
    for y in range(h):
        start, end = y * W * 4, y * W * 4 + w * 4
        actual, reference = (page[start:end] for page in pages)
        if any(actual[lane::4] != reference[lane::4] for lane in range(3)):
            raise RuntimeError(f'Combined rotation and blend differed from the pre-rotated RGB at row {y}')
    emit('probe', mode='blend-rotate', rga_ns=combined, reference_rga_ns=pre_rotated, checked=w * h)


def probe_blend_variant(compositor, variant):
    old = (44, 90, 188, 255)
    new = (200, 132, 32, 255)
    for index, color in enumerate((old, new)):
        with compositor.pixels(index) as pixels:
            data = ffi.buffer(pixels, BYTES)
            for y in range(64):
                start = y * W * 4
                data[start:start + 256] = bytes(color) * 64
    page = compositor.device.pages[0][1]
    for y in range(64):
        start = y * W * 4
        page[start:start + 256] = b'\xa5' * 256
    try:
        elapsed = compositor.operation('blend_probe', variant, 0, 64, 64, 128)
    except RgaJobRejected as error:
        emit('blend_variant', variant=variant, outcome='rejected', detail=str(error))
        return

    expected = [round((a * 127 + b * 128) / 255) for a, b in zip(old, new)][:3]
    mismatch = 0
    example = None
    for y in range(64):
        for x in range(64):
            start = (y * W + x) * 4
            actual = list(page[start:start + 3])
            if any(abs(a - b) > 2 for a, b in zip(actual, expected)):
                mismatch += 1
                if example is None:
                    example = dict(x=x, y=y, bgr=actual)
    emit('blend_variant', variant=variant, outcome='wrong-pixels' if mismatch else 'pass',
         checked=4096, mismatched=mismatch, expected_bgr=expected, first_mismatch=example, rga_ns=elapsed)


def check_rgb(mapping, source, width=W):
    with Path(source).open('rb') as image:
        for row in range(H):
            expected = image.read(W * 4)[:width * 4]
            actual = mapping[row * W * 4:row * W * 4 + width * 4]
            if any(actual[lane::4] != expected[lane::4] for lane in range(3)):
                raise RuntimeError(f'Scanout differs from {source} at row {row}')


def bench_jobs(compositor, width):
    load_raw(compositor, 'scene-a-rotated.raw', 0)
    load_raw(compositor, 'scene-b.raw', 1)
    page = compositor.device.pages[0][1]

    def measure(name, *args):
        cpu, worker = time.thread_time_ns(), compositor.worker_cpu
        start = time.monotonic_ns()
        wall = compositor.operation(name, *args)
        emit('job', operation=name, width=width, wall_ns=wall, request_ns=time.monotonic_ns() - start,
             cpu_ns=time.thread_time_ns() - cpu + compositor.worker_cpu - worker)

    for _ in range(3):
        measure('blit', 0, 0, 0, 0, 0, width, H)
    check_rgb(page, 'scene-a-rotated.raw', width)
    if width == W:
        for _ in range(3):
            measure('rotate', 0)
        check_rgb(page, 'scene-b-rotated.raw')
    load_raw(compositor, 'scene-b-rotated.raw', 1)
    for index in range(3):
        measure('slide', 0, width, width // 2, 1, 0)
        if index == 0:
            check_midframe(page, width, 'slide')
        measure('blend', 0, 0, 0, width, H, 128)
        if index == 0:
            check_midframe(page, width, 'blend')


class PixelMismatch(RuntimeError):
    pass


def check_midframe(page, width, kind):
    old = Path('scene-a-rotated.raw').read_bytes()
    new = Path('scene-b-rotated.raw').read_bytes()
    shift = width // 2
    checked = 0
    for y in range(4, H, 11):
        row = y * W * 4
        for x in range(7, width, 13):
            addr = row + x * 4
            if kind == 'slide':
                source, sx = (new, x + width - shift) if x < shift else (old, x - shift)
                expected = source[row + sx * 4:row + sx * 4 + 3]
            else:
                expected = [round((a * 127 + b * 128) / 255)
                            for a, b in zip(old[addr:addr + 3], new[addr:addr + 3])]
            limit = 0 if kind == 'slide' else 2
            actual = page[addr:addr + 3]
            if any(abs(a - b) > limit for a, b in zip(actual, expected)):
                raise PixelMismatch(f'{kind} RGB mismatch at {(x, y)}: {list(actual)} vs {list(expected)}')
            checked += 1
    emit('pixels', operation=kind, width=width, checked=checked)


def validate_blend(compositor, variant, width):
    load_raw(compositor, 'scene-a-rotated.raw', 0)
    load_raw(compositor, 'scene-b-rotated.raw', 1)
    try:
        compositor.operation('blend_probe', variant, 0, width, H, 128)
        check_midframe(compositor.device.pages[0][1], width, 'blend')
    except (PixelMismatch, RgaJobRejected) as error:
        emit('full_blend_check', variant=variant, width=width, outcome='failed', detail=str(error))
    else:
        emit('full_blend_check', variant=variant, width=width, outcome='pass')


class NeonControl:
    def __init__(self):
        self.device = Scanout()
        self.worker_cpu = 0
        self.request_trace = []
        try:
            # This benchmark alone uses the NEON track's row primitives. Both
            # arms use the same KMS scheduler, snapshots, geometry and duration.
            ffi.cdef('void neon_compose(uint8_t *, uint8_t *, uint8_t *, unsigned, unsigned, unsigned, unsigned, unsigned);')
            folder = Path(__file__).parent
            self.lib = ffi.dlopen(str(folder / 'neon_control.so'))
        except BaseException:
            self.device.close()
            raise

    def reset(self, outgoing, incoming):
        self.old = Path(outgoing).read_bytes()
        self.new = Path(incoming).read_bytes()
        self.device.pages[0][1][:BYTES] = self.old

    def compose(self, page, kind, width, progress, direction, rail=False):
        if self.device.pending is not None or page == self.device.front:
            raise RuntimeError('NEON attempted to write a visible or pending page')
        with ffi.from_buffer('uint8_t[]', self.device.pages[page][1]) as out:
            start = time.monotonic_ns()
            fade = kind == 'fade'
            value = round(progress * 256) if fade else 2 * round(width * progress / 2)
            with ffi.from_buffer('uint8_t[]', self.old) as old, ffi.from_buffer('uint8_t[]', self.new) as new:
                self.lib.neon_compose(out, old, new, width, int(fade), value, int(direction < 0), int(rail))
            return [time.monotonic_ns() - start], 0

    def close(self):
        self.device.close()


def run_demo(compositor, kind, width, direction, reverse, engine='rga', run=None, phase=None):
    start = time.monotonic_ns()
    outgoing = 'scene-b-rotated.raw' if reverse else 'scene-a-rotated.raw'
    incoming = 'scene-a-rotated.raw' if reverse else 'scene-b-rotated.raw'
    if engine == 'neon':
        compositor.reset(outgoing, incoming)
        rotate = []
    else:
        load_raw(compositor, outgoing, 0)
        if phase is None:
            load_raw(compositor, 'scene-a.raw' if reverse else 'scene-b.raw', 1)
            rotate = compositor.orient_incoming(0)
        else:
            load_raw(compositor, incoming, 1)
            rotate = []
        compositor.operation('blit', 0, 0, 0, 0, 0, W, H)
    compositor.device.queue_page(0)
    seed = compositor.device.event(.15)
    if seed is None:
        raise RuntimeError('Could not present the initial screenshot')
    ready_ns = time.monotonic_ns()
    transition = Transition(compositor, kind, width, direction,
                            anchor=None if phase is None else seed[1:],
                            anchor_wake=compositor.device.last_event_wake_ns)
    cpu = time.process_time_ns()
    while not transition.step():
        transition.wait(.15)
    end_cpu = time.process_time_ns() - cpu + compositor.worker_cpu - transition.worker_cpu_start
    selected = compositor.device.selected()
    page = compositor.device.pages[compositor.device.front][1]
    check_rgb(page, incoming)
    emit('transition', engine=engine, phase=phase, nice=os.getpriority(os.PRIO_PROCESS, 0), run=run,
         mode=kind, width=width, direction=direction, reason='completed',
         period_ns=transition.device.period, planned=transition.count, cpu_ns=end_cpu,
         framebuffer=selected, final_rgb_rows=H, preparation_ns=ready_ns - start, rotate_ns=rotate,
         request_ns=ready_ns if phase is not None else start, first_presented_ns=transition.frames[0]['presented_ns'],
         anchor_ns=transition.anchor_ns, anchor_sequence=transition.anchor_seq, frames=transition.frames,
         missed_vblanks=transition.missed_vblanks())
    compositor.device.reset()


def main(args):
    if Path('/tmp/panel.lock/owner').read_text().split()[0] != 'fx60-rga':
        raise RuntimeError('Track must hold the panel lock')
    engine = args.pop(0) if args[0] in ('rga', 'neon') else 'rga'
    priority = os.getpriority(os.PRIO_PROCESS, 0)
    emit('setup', engine=engine, phase='start', case=args[0], nice=priority)
    compositor = NeonControl() if engine == 'neon' else Compositor()
    try:
        worker_nice = os.getpriority(os.PRIO_PROCESS, compositor.worker.pid) if engine == 'rga' else None
        if engine == 'rga' and priority != worker_nice:
            raise RuntimeError('RGA worker did not inherit the requested priority')
        emit('setup', engine=engine, phase='ready', case=args[0], nice=priority, worker_nice=worker_nice)
        if args[0] in ('copy', 'blend'):
            probe(compositor, args[0])
        elif args[0] == 'blend-rotate':
            probe_blend_rotation(compositor)
        elif args[0] == 'blend-variant':
            probe_blend_variant(compositor, int(args[1]))
        elif args[0] == 'validate-blend':
            validate_blend(compositor, int(args[1]), int(args[2]))
        elif args[0] == 'batch':
            kind, width, first, count, variant = args[1], *map(int, args[2:6])
            phase = args[6] if len(args) > 6 else None
            if engine == 'rga' and variant >= 0:
                compositor.blend_trial_variant = variant
            for run in range(first, first + count):
                reverse = run % 2 == 0
                run_demo(compositor, kind, width, -1 if reverse else 1, reverse, engine, run, phase)
        elif args[0] == 'jobs':
            bench_jobs(compositor, int(args[1]))
        else:
            run_demo(compositor, args[0], int(args[1]), int(args[2]), args[3] == 'reverse', engine,
                     int(args[4]) if len(args) > 4 else None)
    finally:
        compositor.close()


if __name__ == '__main__':
    main(sys.argv[1:])
