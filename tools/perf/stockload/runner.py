"""Sequential locked windows. Control of the printer remains with the deployed app on exit."""
import contextlib
import errno
import fcntl
import json
import os
import shutil
import signal
import socket
import stat as stat_module
import struct
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

from proxy import server
from sample import memory, read, sample, stat

ROOT = Path('/tmp/stockload')
FLASH = Path('/useremain/tmp/stockload')
DEPLOYED = '/useremain/home/rinkhals/apps/90-kobra-ui'
PANEL = Path('/tmp/panel.lock')
REAL = 'http://127.0.0.1:7125'
FAKE = 'http://127.0.0.1:7199'
IDLE_STATES = {'standby', 'complete', 'cancelled'}
CHILDREN = []
app_touched = False
hand_off = False
skip_periodic_idle = False
last_idle_check = 0
lock_line = ''
started = 0.0
original_stock_pid = None
original_stock_start = None
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def log(message):
    print(message, file=sys.stderr, flush=True)


def http(url, timeout=2):
    with opener.open(url, timeout=timeout) as response:
        return json.load(response)


def idle_state():
    state = http(REAL + '/printer/objects/query?print_stats=state')['result']['status']['print_stats']['state']
    if state not in IDLE_STATES:
        raise RuntimeError('Expected idle printer, got ' + state)
    return state


def available():
    return next(int(row.split()[1]) for row in read('/proc/meminfo').splitlines() if row.startswith('MemAvailable:'))


def named(name):
    result = []
    for path in Path('/proc').glob('[0-9]*/comm'):
        if read(path).strip() == name:
            current = stat(path.with_name('stat'))
            if current and current['state'] != 'Z':
                result.append(int(path.parent.name))
    return result


def command_pids(fragment):
    return [int(path.parent.name) for path in Path('/proc').glob('[0-9]*/cmdline')
            if any(arg.endswith('/' + fragment) or arg == fragment for arg in read(path).split('\0'))]


def normal_pids():
    deployed, other = [], []
    for pid in command_pids('main.py'):
        try:
            cwd = os.readlink('/proc/%d/cwd' % pid)
        except OSError:
            continue
        (deployed if cwd == DEPLOYED else other).append(pid)
    return deployed, other


def stock_pid():
    pids = [original_stock_pid] if original_stock_pid else named('K3SysUi')
    current = stat('/proc/%d/stat' % pids[0]) if len(pids) == 1 else None
    if (not current or current['state'] != 'T' or current['name'] != 'K3SysUi'
            or (original_stock_start and current['start'] != original_stock_start)):
        raise RuntimeError('Stock UI must be present and paused; notify lead')
    return pids[0]


def guard():
    global last_idle_check
    if read(PANEL / 'owner') != lock_line:
        raise RuntimeError('Panel lock ownership changed')
    capture_limit = 1035 if hand_off else 445
    if time.monotonic() - started >= capture_limit:
        raise RuntimeError('Reserving time to restore the deployed app within the panel limit')
    if available() < 60 * 1024:
        raise RuntimeError('MemAvailable fell below 60 MiB; restoring')
    if not hand_off:
        stock_pid()
    now = time.monotonic()
    if not skip_periodic_idle and now - last_idle_check >= 10:
        idle_state()
        last_idle_check = now


def use_claim(timestamp):
    global lock_line, started, original_stock_pid, original_stock_start
    lock_line = 'stockload %d\n' % timestamp
    if read(PANEL / 'owner') != lock_line:
        raise RuntimeError('Runner has no matching shell claim')
    started = time.monotonic() - (time.time() - timestamp)
    idle_state()
    original_stock_pid = stock_pid()
    original_stock_start = stat('/proc/%d/stat' % original_stock_pid)['start']
    deployed, other = normal_pids()
    if len(deployed) != 1 or other or not touch_grabbed():
        raise RuntimeError('Expected one active deployed app with the touch grab')
    guard()


def until(check, seconds):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if check():
            return True
        time.sleep(.3)
    return False


def touch_grabbed():
    with open('/dev/input/event0', 'rb', buffering=0) as device:
        try:
            fcntl.ioctl(device, 0x40044590, 1)  # EVIOCGRAB on the printer's 32-bit Linux ABI
        except OSError as error:
            if error.errno == errno.EBUSY:
                return True
            raise
        fcntl.ioctl(device, 0x40044590, 0)
    return False


def start(command, **kwargs):
    child = subprocess.Popen(command, stdin=subprocess.DEVNULL, **kwargs)
    CHILDREN.append(child)
    return child


def terminate(child):
    if child.poll() is None:
        child.terminate()
        try:
            child.wait(timeout=3)
        except subprocess.TimeoutExpired:
            child.kill()
            child.wait()


@contextlib.contextmanager
def copy(arm, dim_after=180, priority=10):
    guard()
    work = ROOT / arm
    work.mkdir(exist_ok=True)
    FLASH.mkdir(parents=True, exist_ok=True)
    (FLASH / 'cache').mkdir(exist_ok=True)
    if not (work / 'cache').is_symlink():
        (work / 'cache').symlink_to(FLASH / 'cache')
    if not (work / 'fonts').is_symlink():
        (work / 'fonts').symlink_to(DEPLOYED + '/fonts')
    src = (ROOT / 'main.py').read_text().replace('/tmp/kobra-ui-app.pid', str(ROOT / 'app.pid'))
    src = src.replace('/tmp/kobra-ui.log', str(ROOT / 'app.log'))
    (work / 'main.py').write_text(src)
    shutil.copyfile(ROOT / ('moon.py' if arm == 'candidate' else 'baseline-moon.py'), work / 'moon.py')
    (ROOT / 'app.pid').unlink(missing_ok=True)
    env = dict(os.environ, KOBRA_MOONRAKER=FAKE, KOBRA_DIM_AFTER=str(dim_after), TZ='EST5EDT,M3.2.0,M11.1.0')
    with open(ROOT / 'app.out', 'wb') as output:
        child = start(['nice', '-n', str(priority), 'python', 'main.py'],
                      cwd=work, env=env, stdout=output, stderr=subprocess.STDOUT)
        try:
            if not until(lambda: read(ROOT / 'app.pid').strip() == str(child.pid) or child.poll() is not None, 20):
                raise RuntimeError('Test app did not report its pid')
            if child.poll() is not None:
                raise RuntimeError('Test app exited on startup')
            if os.getpriority(os.PRIO_PROCESS, child.pid) != priority:
                raise RuntimeError('Test app inherited an unexpected nice value')
            time.sleep(4)
            if not touch_grabbed():
                raise RuntimeError('Test app did not grab the touch device')
            guard()
            yield child
        finally:
            terminate(child)
            (ROOT / 'app.pid').unlink(missing_ok=True)


def moon_log_start():
    pids = command_pids('moonraker.py')
    if len(pids) == 1:
        path = '/proc/%d/fd/1' % pids[0]
        state = os.stat(path)
        if stat_module.S_ISREG(state.st_mode):
            return path, state.st_ino, state.st_size
    return None


def measured(label, use_proxy=False, seconds=63):
    if hand_off:
        label = 'stockless-' + label
    log(label)
    info = http(REAL + '/server/info')['result']
    log(label + ' initial Moonraker websocket_count=%s' % info.get('websocket_count'))
    before = http(FAKE + '/stockload-counts') if use_proxy else {}
    moon_log = moon_log_start()
    sample(label, guard, seconds=seconds)
    if moon_log:
        path, inode, offset = moon_log
        with open(path, 'rb') as output:
            if os.fstat(output.fileno()).st_ino == inode:
                output.seek(offset)
                delta = output.read(128 * 1024)
                log('%s Moonraker log delta bytes=%s converted_state=%s' % (
                    label, len(delta), delta.count(b'Converted Kobra state')))
    if use_proxy:
        after = http(FAKE + '/stockload-counts')
        log(label + ' GET deltas ' + json.dumps({key: value - before.get(key, 0) for key, value in after.items()}))


def profile(after_stock_retired=False):
    if not after_stock_retired:
        measured('deployed')
    using_fake(profile_copies)


def using_fake(workload):
    global app_touched
    idle_state()
    app_touched = True
    subprocess.run(['sh', 'app.sh', 'stop'], cwd=DEPLOYED, check=True, stdout=sys.stderr)
    if normal_pids() != ([], []):
        raise RuntimeError('App stop left a UI process')
    (ROOT / 'proxy-mode').write_text('forward')
    with server() as proxy:
        worker = threading.Thread(target=proxy.serve_forever, daemon=True)
        worker.start()
        log('Proxy thread TID=%d' % worker.native_id)
        try:
            workload()
        finally:
            proxy.shutdown()
            worker.join()


def profile_copies():
    global skip_periodic_idle
    try:
        http(FAKE + '/stockload-counts')
        # One idle read before the matched arms. Subsequent guard checks avoid adding Moonraker requests.
        idle_state()
        skip_periodic_idle = True
        with copy('baseline'):
            measured('A-forward', True)
        with copy('candidate'):
            measured('B-forward', True)
        with copy('baseline'):
            measured('A2-forward', True)
            (ROOT / 'proxy-mode').write_text('cached')
            time.sleep(3)
            measured('A-cached', True)
        (ROOT / 'proxy-mode').write_text('forward')
        with copy('baseline', dim_after=2):
            if read('/sys/class/backlight/backlight/brightness').strip() != '70':
                raise RuntimeError('Baseline app failed to dim')
            measured('baseline-dimmed', True)
        interactive(10)
        if all_gklib_threads_above_zero() and (not hand_off or time.monotonic() - started < 950):
            interactive(0)
    finally:
        skip_periodic_idle = False


def all_gklib_threads_above_zero():
    pids = named('gklib')
    if len(pids) != 1:
        return False
    return all(task['nice'] < 0 for path in Path('/proc/%d/task' % pids[0]).glob('*/stat') if (task := stat(path)))


def interactive(priority):
    with copy('baseline', priority=priority) as child:
        # One circuit including Files warms the cache before sampling.
        with open(ROOT / 'touch.out', 'w') as count:
            touch = start(['python', 'touch.py', str(child.pid), '72'], stdout=count, stderr=sys.stderr)
            try:
                time.sleep(5)
                measured('baseline-interactive-nice-%d' % priority, True)
                if touch.poll() is not None:
                    raise RuntimeError('Input injector exited before the end of the window')
                log('Navigation touches written including warm-up: %d' % len(read(ROOT / 'touch.out').splitlines()))
            finally:
                terminate(touch)


def schedule_resume(pid, start_time, seconds):
    marker = ROOT / ('resume-%d-%d' % (pid, start_time))
    marker.touch()
    command = '''
sleep "$4"
[ -f "$3" ] || exit 0
identity=$(sed 's/.*) //' "/proc/$1/stat" 2>/dev/null | awk '{print $20}')
if [ "$identity" = "$2" ] && [ "$(cat "/proc/$1/comm" 2>/dev/null)" != K3SysUi ]; then
    kill -CONT "$1" 2>/dev/null || :
fi
rm -f -- "$3"
'''
    subprocess.Popen(['sh', '-c', command, 'sh', str(pid), str(start_time), str(marker), str(seconds)],
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                     start_new_session=True)
    return marker


@contextlib.contextmanager
def paused(pids, resume_after=None):
    idle_state()
    guard()
    if not pids:
        raise RuntimeError('Expected at least one process for pause')
    active = []
    try:
        for pid in pids:
            identity = stat('/proc/%d/stat' % pid)
            if not identity or identity['name'] == 'K3SysUi' or identity['state'] in ('T', 'Z'):
                raise RuntimeError('Process is absent or already paused: %d' % pid)
            marker = schedule_resume(pid, identity['start'], resume_after) if resume_after else None
            active.append((pid, identity['start'], marker))
            os.kill(pid, signal.SIGSTOP)
        yield
    finally:
        missing = []
        for pid, start_time, marker in active:
            current = stat('/proc/%d/stat' % pid)
            if not current or current['start'] != start_time:
                missing.append(pid)
            else:
                os.kill(pid, signal.SIGCONT)
            if marker:
                marker.unlink(missing_ok=True)
        if missing:
            raise RuntimeError('Paused process disappeared: %s' % missing)


def camera_responds(port=8080):
    try:
        with opener.open('http://127.0.0.1:%d/?action=snapshot' % port, timeout=2) as response:
            return response.read(2) == b'\xff\xd8'
    except OSError:
        return False


def mdns_responds():
    addr = '224.0.0.251'
    query_name = b''.join(bytes([len(label)]) + label for label in (socket.gethostname().lower().encode(), b'local'))
    group = socket.inet_aton(addr) + bytes(4)
    query = struct.pack('!6H', 0, 0, 1, 0, 0, 0) + query_name + b'\x00\x00\x01\x00\x01'
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind(('', 5353))
        sock.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, group)
        sock.sendto(query, (addr, 5353))
        deadline = time.monotonic() + .8
        while time.monotonic() < deadline:
            sock.settimeout(max(.01, deadline - time.monotonic()))
            try:
                reply = sock.recv(1500)
            except TimeoutError:
                return False
            if len(reply) >= 12 and reply[2] & 0x80 and query_name in reply:
                return True
    return False


@contextlib.contextmanager
def camera_off():
    pids = named('mjpg_streamer')
    monitors = command_pids('mjpg_monitor.sh')
    if len(pids) != 1 or len(monitors) != 1 or not camera_responds() or named('gkcam'):
        raise RuntimeError('Camera is not in the expected single-streamer state')
    pid = pids[0]
    base = Path('/proc') / str(pid)
    argv = (base / 'cmdline').read_bytes().rstrip(b'\0').split(b'\0')
    env = dict(row.split(b'=', 1) for row in (base / 'environ').read_bytes().split(b'\0') if b'=' in row)
    exe, cwd = os.readlink(base / 'exe'), os.readlink(base / 'cwd')
    original_stat = stat(base / 'stat')
    if original_stat['policy'] != 0:
        raise RuntimeError('Camera restore supports SCHED_OTHER only')
    # Hold the original camera log open over the restart, with the same append behavior.
    if not os.path.isfile(base / 'fd/1'):
        raise RuntimeError('Unexpected camera output destination')
    with open(base / 'fd/1', 'ab') as output, paused(monitors):
        os.kill(pid, signal.SIGTERM)
        try:
            if not until(lambda: not named('mjpg_streamer'), 8):
                raise RuntimeError('Camera did not exit on SIGTERM')
            if camera_responds():
                raise RuntimeError('A camera still serves the original port')
            yield
        finally:
            if not named('mjpg_streamer'):
                def priority():
                    os.setpriority(os.PRIO_PROCESS, 0, original_stat['nice'])

                subprocess.Popen(argv, executable=exe, env=env, cwd=cwd, stdin=subprocess.DEVNULL,
                                 stdout=output, stderr=output, preexec_fn=priority, start_new_session=True)
            if not until(camera_responds, 12):
                raise RuntimeError('Camera restore failed; lead intervention required')
            log('Camera restored and JPEG verified')


def dashboard(port):
    try:
        with opener.open('http://127.0.0.1:%d/' % port, timeout=.6) as response:
            return response.status
    except OSError:
        return None


def lighttpd_pid(name):
    pid = int(read('/tmp/rinkhals/%s.pid' % name))
    if read('/proc/%d/comm' % pid).strip() != 'lighttpd':
        raise RuntimeError('Unexpected web server pid for ' + name)
    return pid


def camera_trial():
    measured('services-A')
    with camera_off():
        measured('camera-off')
    measured('services-A2')


def services():
    camera_trial()
    small_services()


def small_services():
    for label, pids, port in (
            ('rinkhals-web', lambda: named('rinkhals-web'), 8090),
            ('fluidd', lambda: [lighttpd_pid('fluidd')], 4408),
            ('mainsail', lambda: [lighttpd_pid('mainsail')], 4409),
            ('mdns', lambda: command_pids('mdns_responder.py'), None),
            ('gkapi', lambda: named('gkapi'), None)):
        initial = dashboard(port) if port else None
        before_mdns = mdns_responds() if label == 'mdns' else None
        measured('service-' + label + '-A', seconds=21)
        try:
            with paused(pids(), resume_after=35):
                if port:
                    log('%s dashboard initial=%s paused=%s' % (label, initial, dashboard(port)))
                if label == 'mdns':
                    log('mDNS initial=%s paused=%s' % (before_mdns, mdns_responds()))
                measured('service-' + label + '-B', seconds=21)
        finally:
            if port and initial and not until(lambda: dashboard(port) == initial, 4):
                raise RuntimeError(label + ' dashboard restore failed')
            if before_mdns and not mdns_responds():
                raise RuntimeError('mDNS restore failed')
            log(label + ' resumed')
            idle_state()


def tail():
    small_services()
    using_fake(interaction_comparison)


def interaction_comparison():
    http(FAKE + '/stockload-counts')
    interactive(10)
    if all_gklib_threads_above_zero():
        interactive(0)


def health():
    status = http(REAL + '/printer/objects/query?print_stats=state&mmu=gate_status,num_gates&webhooks=state')
    data = status['result']['status']
    sock = http(REAL + '/server/info')['result']
    # WPA and IPv4 only; never store the SSID, address or device names in output.
    wlan = subprocess.run(['ifconfig', 'wlan0'], capture_output=True, text=True, timeout=2).stdout
    inet = next((word.removeprefix('addr:') for word in wlan.split() if word.startswith('addr:')), None)
    wireless = subprocess.run(['iw', 'dev', 'wlan0', 'link'], capture_output=True, text=True, timeout=2).stdout
    daemons = {name: named(name) for name in ('wpa_supplicant', 'udhcpc', 'gklib', 'gkapi', 'mjpg_streamer')}
    if data['print_stats']['state'] not in IDLE_STATES or not sock['klippy_connected']:
        raise RuntimeError('Idle Moonraker health check failed')
    public = {'wlan_ipv4': bool(inet), 'associated': wireless.startswith('Connected to '), 'pids': daemons,
              'wlan_dhcp_live': any('wlan0' in read('/proc/%d/cmdline' % pid).split('\0')
                                    for pid in daemons['udhcpc']),
              'moonraker': sock['klippy_state'], 'firmware': data.get('webhooks', {}).get('state'),
              'ace_slots': len(data.get('mmu', {}).get('gate_status', [])), 'apps': normal_pids(),
              'mdns_pid': command_pids('mdns_responder.py'), 'mdns_answer': mdns_responds(), 'camera_jpeg': camera_responds(),
              'available_kib': available()}
    return inet, public


def retire_k3():
    global hand_off
    # Read K3 allocation and MemAvailable immediately before the authorized exit.
    # A long stock-on sample can cross the memory floor before releasing any RAM.
    guard()
    idle_state()
    pid = stock_pid()
    command = read('/proc/%d/cmdline' % pid).split('\0', 1)[0]
    if Path(command).name != 'K3SysUi':
        raise RuntimeError('Stock UI command did not match its process name')
    old_ip, before = health()
    if (not before['associated'] or not old_ip or not all(before['pids'].values())
            or not before['wlan_dhcp_live'] or not before['mdns_answer'] or not before['camera_jpeg']
            or not touch_grabbed() or before['ace_slots'] < 1):
        raise RuntimeError('Initial network, camera, ACE or panel health check failed')
    log('K3 baseline health ' + json.dumps(before))
    log('K3 allocation ' + json.dumps(memory('/proc/%d/smaps_rollup' % pid)))
    guard()
    idle_state()
    stock_pid()
    log('K3 MemAvailable immediately before exit KiB=%d' % available())
    # The lead explicitly owns reboot recovery for this final experiment.
    (PANEL / 'stockload-await-lead').write_text('Stock UI experiment. Lead owns reboot recovery.\n')
    hand_off = True
    os.kill(pid, signal.SIGKILL)
    experiment_start = time.monotonic()
    if not until(lambda: not named('K3SysUi'), 5):
        raise RuntimeError('Stock UI remained present after SIGKILL')
    first = True
    while True:
        ip, after = health()
        after['wlan_ip_unchanged'] = ip == old_ip
        after['elapsed_s'] = round(time.monotonic() - experiment_start, 1)
        log('K3 post-exit health ' + json.dumps(after))
        if (ip != old_ip or not after['associated'] or not after['camera_jpeg']
                or not after['wlan_dhcp_live']
                or after['pids'] != before['pids'] or after['apps'] != before['apps']
                or after['ace_slots'] != before['ace_slots'] or after['mdns_pid'] != before['mdns_pid']
                or (before['mdns_answer'] and not after['mdns_answer'])):
            raise RuntimeError('Post-exit health changed; notify lead')
        if after['elapsed_s'] >= 300:
            break
        if first:
            first = False
            measured('stock-ui-absent')
        else:
            for _ in range(10):
                guard()
                time.sleep(2)
    log('Stock UI removed and health checked for five minutes. Beginning the approved stockless camera comparison.')
    camera_trial()
    log('Camera restored. Beginning the approved stockless Moonraker comparison.')
    profile(after_stock_retired=True)


def clean_copies():
    for suffix in ('baseline', 'candidate', 'app.out', 'app.log', 'app.log.1', 'touch.out', 'proxy-mode'):
        path = ROOT / suffix
        if path.is_dir():
            shutil.rmtree(path)
        else:
            path.unlink(missing_ok=True)
    if (FLASH / 'cache').is_dir():
        shutil.rmtree(FLASH / 'cache')
        FLASH.rmdir()


def restore():
    for child in reversed(CHILDREN):
        terminate(child)
    clean_copies()
    if app_touched:
        if not hand_off:
            stock_pid()
        if normal_pids() == ([], []):
            subprocess.run(['sh', 'app.sh', 'start'], cwd=DEPLOYED, check=True, stdout=sys.stderr)
        if not until(lambda: len(normal_pids()[0]) == 1 and not normal_pids()[1] and touch_grabbed(),
                     155 if hand_off else 25):
            raise RuntimeError('Deployed app restore failed; lead intervention required')
    deployed, others = normal_pids()
    if len(deployed) != 1 or others or not touch_grabbed():
        raise RuntimeError('Unable to verify exactly one deployed app')
    log('Verified one deployed main.py pid=%d; MemAvailable=%d KiB' % (deployed[0], available()))
    if not hand_off and read(PANEL / 'owner') == lock_line:
        (PANEL / 'owner').unlink()
        PANEL.rmdir()


def interrupted(signum, frame):
    raise SystemExit(128 + signum)


def main(session, timestamp):
    for sig in (signal.SIGHUP, signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, interrupted)
    use_claim(timestamp)
    (ROOT / 'active').touch()
    log('Acquired panel: ' + lock_line.strip())
    try:
        {'profile': profile, 'services': services, 'small-services': small_services, 'tail': tail,
         'k3': retire_k3}[session]()
    finally:
        restore()
        if hand_off:
            log('Retaining panel lock for lead reboot recovery')
        (ROOT / 'active').unlink(missing_ok=True)
        if not hand_off:
            for filename in ('runner.py', 'sample.py', 'proxy.py', 'touch.py', 'main.py', 'moon.py', 'baseline-moon.py'):
                (ROOT / filename).unlink(missing_ok=True)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1], int(sys.argv[2])))
