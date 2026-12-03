"""Observe and restore the authorized cold-stock session."""
import sys


def owned():
    if not re.fullmatch(r'stockload \d+', read(LOCK / 'owner')):
        raise RuntimeError('Stockload lock is required')


def active_stock():
    stock = [int(path.parent.name) for path in PROC.glob('[0-9]*/comm') if read(path) == 'K3SysUi']
    if len(stock) != 1:
        return None
    candidate = identity(stock[0])
    if candidate and candidate['state'] in ('R', 'S'):
        return stock[0], candidate
    return None


def stock_guard(pid, start):
    owned()
    if installed_pids() or (APP / '.skip-once').exists() or available() <= 60 * 1024:
        raise RuntimeError('Expected a stock-only panel and more than 60 MiB available')
    current = identity(pid)
    if not current or current['start'] != start or current['state'] not in ('R', 'S', 'D'):
        raise RuntimeError('Stock screen identity or state changed')


def stock_input(pid):
    inputs = set()
    for fd in (PROC / str(pid) / 'fd').iterdir():
        try:
            path = os.readlink(fd)
        except OSError:
            continue
        if re.fullmatch('/dev/input/event[0-9]+', path):
            inputs.add(path)
    return sorted(inputs)


def stock_usage(pid, first, start):
    after = identity(pid)
    elapsed = time.monotonic() - start
    if not after or first['start'] != after['start']:
        raise RuntimeError('Stock process changed during measurement')
    rss = re.search(r'^VmRSS:\s+(\d+)', read(PROC / str(pid) / 'status'), re.M)
    return {'cpu_pct': 100 * (after['cpu_ticks'] - first['cpu_ticks']) / (os.sysconf('SC_CLK_TCK') * elapsed),
            'rss_kib': int(rss[1]), 'mem_kib': available(), 'seconds': elapsed}


def observe():
    owned()
    started = time.monotonic()
    while time.monotonic() - started < 85:
        active = active_stock()
        if active and not (APP / '.skip-once').exists() and not installed_pids():
            try:
                standby()
                break
            except (OSError, RuntimeError):
                pass
        time.sleep(2)
    else:
        raise RuntimeError('Stock screen and Moonraker did not become ready')
    pid, first = active
    stock_guard(pid, first['start'])
    output(boot_uptime_s=float(read(PROC / 'uptime').split()[0]), stock_pid=pid, stock_start=first['start'],
           stock_process_started_s=first['start'] / os.sysconf('SC_CLK_TCK'), input_paths=stock_input(pid),
           touch_exclusive=touch_grabbed(), mem_kib=available())
    screen('stock-cold-home', frame())
    start = time.monotonic()
    first = identity(pid)
    for _ in range(15):
        time.sleep(2)
        stock_guard(pid, first['start'])
    output(stock_idle=stock_usage(pid, first, start))


def restore_normal():
    owned()
    active = active_stock()
    if active is None or installed_pids():
        raise RuntimeError('Unexpected process state before restore. Lock retained.')
    pid, first = active
    # The exact authorized boot consumed the marker during the stock observation.
    if (APP / '.skip-once').exists():
        raise RuntimeError('.skip-once was not consumed. Lock retained.')
    app_command('start')

    def ready():
        pids = installed_pids()
        stock = identity(pid)
        return (len(pids) == 1 and pids[0][1] == APP and touch_grabbed() and stock and
                stock['start'] == first['start'] and stock['state'] == 'T')

    if not until(ready, 50):
        raise RuntimeError('Normal app restore failed. Lock retained.')
    output(restored=True, deployed_pid=installed_pids()[0][0], stock_pid=pid, mem_kib=available())


if sys.argv[1] in ('observe', 'restore'):
    {'observe': observe, 'restore': restore_normal}[sys.argv[1]]()
