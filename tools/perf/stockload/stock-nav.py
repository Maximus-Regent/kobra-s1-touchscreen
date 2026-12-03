"""Quantify only the manually reviewed navigation rectangles."""
import struct


def rectangle(rect):
    x, y, width, height = rect
    if not (0 <= x < x + width <= 800 and 0 <= y < y + height <= 480):
        raise ValueError('Invalid screenshot region')
    row_bytes = width * 4
    return tuple((((479 - y_row) * 800 + 800 - x - width) * 4,
                  ((479 - y_row) * 800 + 800 - x - width) * 4 + row_bytes)
                 for y_row in range(y, y + height))


def digest(fb, spans):
    return hashlib.blake2s(b''.join(fb[a:b] for a, b in spans)).hexdigest()


def sparse(rect, gap=4):
    return rectangle(rect)[::gap]


def event(kind, code, val):
    now = time.time_ns()
    return struct.pack('@llHHi', now // 1_000_000_000, now // 1000 % 1_000_000, kind, code, val)


def input_frame(device, x, y, tracking=None):
    sample = event(3, 0x2f, 0)
    if tracking is None:
        sample += event(3, 0x39, -1) + event(1, 0x14a, 0)
    else:
        sample += event(3, 0x39, tracking) + event(3, 0x35, 799-x) + event(3, 0x36, 479-y)
        sample += event(1, 0x14a, 1)
    device.write(sample + event(0, 0, 0))


def timing(fb, device, move, tracking):
    x, y = move['target']
    area = move['anchor']
    if not (area[0] <= x < area[0] + area[2] and area[1] <= y < area[1] + area[3]):
        raise RuntimeError('Tap is outside its checked navigation control')
    if digest(fb, rectangle(area)) not in move['signatures']:
        raise RuntimeError('Highlighted navigation control does not match the inspected page')
    press = sparse(area, gap=2)
    content = sparse(move['content'], gap=24)
    old_press = digest(fb, press)
    old_page = digest(fb, content)
    down = time.monotonic_ns()
    release = None
    first_press = first_page = last_page = None
    try:
        input_frame(device, x, y, tracking)
        while time.monotonic_ns() - down < 2_500_000_000:
            now = time.monotonic_ns()
            if release is None and now - down >= 120_000_000:
                release = now
                input_frame(device, x, y)
            if release is None and first_press is None and digest(fb, press) != old_press:
                first_press = now
            if release is not None:
                new = digest(fb, content)
                if new != old_page:
                    first_page = first_page or now
                    last_page = now
                    old_page = new
                if last_page is not None and now - last_page >= 250_000_000:
                    break
            time.sleep(.002)
    finally:
        if release is None:
            input_frame(device, x, y)
    ms = lambda point, origin: round((point - origin) / 1_000_000, 2)
    settled = last_page is not None and time.monotonic_ns() - last_page >= 250_000_000
    return {'press_ms': ms(first_press, down) if first_press else None,
            'release_to_first_ms': ms(first_page, release) if first_page else None,
            'release_to_settled_ms': ms(last_page, release) if settled else None}


def navigate():
    config = json.loads(os.environ['STOCK_NAV_PLAN'])
    pid, original = active_stock()
    device = config['event']
    stock_guard(pid, original['start'])
    standby()
    if device not in stock_input(pid):
        raise RuntimeError('Stock UI does not have the selected input node open')
    start = time.monotonic()
    tracking = int(time.monotonic_ns() % 45000)
    with open('/dev/fb0', 'rb') as fb_file, mmap.mmap(fb_file.fileno(), SIZE, prot=mmap.PROT_READ) as fb, \
            open(device, 'wb', buffering=0) as touch:
        for index, move in enumerate(config['moves']):
            stock_guard(pid, original['start'])
            result = timing(fb, touch, move, tracking + index)
            output(move=move['name'], **result)
            if result['release_to_settled_ms'] is None:
                break
            time.sleep(.35)
        screen(config['screen'], fb[:])
    output(stock_navigation=stock_usage(pid, original, start))


navigate()
