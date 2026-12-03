"""Run the locked-panel smoke probe or time one standalone animation."""
import argparse
from pathlib import Path
import re
import signal
import time

from kms_display import Display, HEIGHT, PLANE, WIDTH
from kms_motion import Pixels, Transition, read_fb


def inspect_scanout():
    for name in ('summary', 'state'):
        path = Path('/sys/kernel/debug/dri/0') / name
        if path.exists():
            print(path.read_text(), flush=True)


def capture(display, page, x, y, evidence):
    debug = Path('/sys/kernel/debug/dri/0')
    summary = (debug / 'summary').read_text()
    base = int(re.search(r'buf\[0\]: addr: (0x[0-9a-f]+)', summary)[1], 16)
    regs = (debug / 'regs').read_text()
    # RV1106 uses the RK3366-LIT Win1 register layout.
    address = int(re.search(r'^0x000000a0: ([0-9a-f]+)', regs, re.M)[1], 16)
    stride = (int(re.search(r'^0x00000090: \w+ \w+ ([0-9a-f]+)', regs, re.M)[1], 16) & 0xffff) * 4
    print(f'WIN1 register readback SRC_X={x} SRC_Y={y} addr_delta={address - base} stride={stride}', flush=True)
    assert stride == page.pitch and address - base == x * 4 + y * stride
    props = display.properties(display.primary['id'], PLANE)
    assert props['FB_ID']['value'] == page.fb and props['SRC_X']['value'] == x << 16
    assert props['SRC_Y']['value'] == y << 16
    if evidence is None:
        return
    width, height = (WIDTH, HEIGHT) if x == WIDTH // 2 else (24, 16)
    rgb = bytearray(width * height * 3)
    for i in range(height):
        start = address - base + i * stride
        row = page.pixels[start:start + width * 4]
        packed = bytearray(width * 3)
        packed[0::3], packed[1::3], packed[2::3] = row[2::4], row[1::4], row[0::4]
        rgb[i * width * 3:(i + 1) * width * 3] = packed
    (evidence / f'scanout-x{x}-y{y}.ppm').write_bytes(f'P6\n{width} {height}\n255\n'.encode() + rgb)


def smoke(display, renderer, evidence):
    normal = display.create_page()
    renderer.into(normal, read_fb())
    display.pan(normal, 0, test=True)
    display.pan(normal, 0)
    print('Same-image flip reported', display.wait_event(), flush=True)
    assert display.read_crtc(display.original.crtc_id).buffer_id == normal.fb
    display.restore()
    print('Same-image flip restored', display.sequence(), flush=True)
    wide = display.create_page(WIDTH * 2, HEIGHT + 1)
    positions = [(0, 0), (1, 0), (2, 0), (3, 0), (4, 0), (400, 0), (800, 0), (0, 1), (800, 1)]
    for x, y in positions:
        display.pan(wide, x, y, test=True)
        print(f'TEST_ONLY wide={wide.pitch} SRC_X={x} SRC_Y={y} accepted', flush=True)
    for x, name in [(0, 'home.raw'), (WIDTH, 'filament.raw')]:
        renderer.into(wide, bytearray(Path(name).read_bytes()), x)
    colors = (b'\x00\x00\xff\x00', b'\x00\xff\x00\x00', b'\xff\x00\x00\x00',
              b'\xff\xff\xff\x00', b'\x00\x00\x00\x00')
    for row in range(20):
        marker = b''.join(colors[(column + row // 4) % len(colors)] for column in range(32))
        wide.pixels[row * wide.pitch:row * wide.pitch + len(marker)] = marker
    wide.pixels[HEIGHT * wide.pitch:(HEIGHT + 1) * wide.pitch] = wide.pixels[:wide.pitch]
    renderer.flush_stores()
    for x, y in positions:
        display.pan(wide, x, y)
        print(f'Live offset x={x} y={y} presented', display.wait_event(), flush=True)
        capture(display, wide, x, y, evidence)
    inspect_scanout()
    display.restore()
    print('Wide scanout restored', display.sequence(), flush=True)
    display.atomic({'alpha': 32768}, test=True)
    print('TEST_ONLY alpha=32768 accepted; CRTC BACKGROUND left at original value', flush=True)


def animate(display, renderer, mode, reverse):
    scenes = ('filament.raw', 'home.raw') if reverse else ('home.raw', 'filament.raw')
    old, new = (bytearray(Path(name).read_bytes()) for name in scenes)
    transition = Transition(display, renderer, mode, not reverse)
    transition.hold(old)
    time.sleep(.09)
    start, cpu = time.monotonic_ns(), time.process_time_ns()
    transition.incoming(new)
    prep_wall, prep_cpu = time.monotonic_ns() - start, time.process_time_ns() - cpu
    cpu = time.process_time_ns()
    while not transition.step(wait=.02):
        if transition.inflight is None:
            time.sleep(.001)
    total_cpu = time.process_time_ns() - cpu
    transition.evidence(snapshot_ns=prep_wall, snapshot_cpu_ns=prep_cpu, process_cpu_ns=total_cpu)
    if mode == 'pan':
        page, x = transition.wide, transition.to_x
    else:
        page, x = transition.pages[transition.page_index], 0
    props = display.properties(display.primary['id'], PLANE)
    assert props['FB_ID']['value'] == page.fb and props['SRC_X']['value'] == x << 16
    for y in (9, 55, 180, 244, 381, 473):
        start = y * page.pitch + x * 4
        assert page.pixels[start:start + WIDTH * 4] == new[y * WIDTH * 4:(y + 1) * WIDTH * 4]
    print('Final vblank selected expected framebuffer and source, six rows match the incoming image', flush=True)
    time.sleep(.1)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('mode', choices=('smoke', 'pan', 'slide', 'fade'))
    parser.add_argument('--reverse', action='store_true')
    parser.add_argument('--capture-dir', type=Path)
    args = parser.parse_args()
    if Path('/tmp/panel.lock/owner').read_text().split()[0] != 'fx60-kms':
        raise RuntimeError('fx60-kms needs the panel lock')

    def stop(signum, frame):
        raise SystemExit(128 + signum)

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    display = Display()
    try:
        renderer = Pixels()
        if args.mode == 'smoke':
            smoke(display, renderer, args.capture_dir)
        else:
            animate(display, renderer, args.mode, args.reverse)
    finally:
        display.close()
        print('Original framebuffer, source and mode verified', flush=True)


if __name__ == '__main__':
    main()
