"""Stream four procfs snapshots over a 63-second window without writing to the printer."""
import json
import os
import sys
import time


def read(path):
    try:
        with open(path) as stream:
            return stream.read()
    except OSError:
        return ''


def status(path):
    wanted = {'VmRSS', 'RssAnon', 'RssFile', 'voluntary_ctxt_switches', 'nonvoluntary_ctxt_switches'}
    return {key: int(value.split()[0]) for line in read(path).splitlines()
            for key, _, value in (line.partition(':'),) if key in wanted}


def stat(path):
    line = read(path)
    if not line:
        return None
    i = line.rfind(')')
    fields = line[i + 2:].split()
    return {'name': line[line.find('(') + 1:i], 'state': fields[0], 'ppid': int(fields[1]),
            'ticks': int(fields[11]) + int(fields[12]), 'nice': int(fields[16]),
            'child_ticks': int(fields[13]) + int(fields[14]),
            'start': int(fields[19]), 'policy': int(fields[38])}


def memory(path):
    wanted = {'Rss', 'Pss', 'Private_Clean', 'Private_Dirty', 'Private_Hugetlb', 'SwapPss'}
    return {key: int(value.split()[0]) for line in read(path).splitlines()
            for key, _, value in (line.partition(':'),) if key in wanted}


def proc_snapshot():
    data = {name: read('/proc/' + name) for name in ('stat', 'interrupts', 'softirqs', 'meminfo')}
    data['time'] = time.monotonic()
    data['hz'] = os.sysconf('SC_CLK_TCK')
    data['brightness'] = read('/sys/class/backlight/backlight/brightness').strip()
    data['lock'] = read('/tmp/panel.lock/owner').split()[:1]
    data['listeners'] = []
    for name in ('tcp', 'tcp6'):
        for line in read('/proc/net/' + name).splitlines()[1:]:
            fields = line.split()
            if fields[3] == '01' and fields[1].endswith(':1BD5'):
                data['listeners'].append('local' if fields[2].startswith('0100007F:') or fields[2].startswith(
                    '0000000000000000FFFF00000100007F:') else 'remote')
    processes = data['processes'] = {}
    for pid in os.listdir('/proc'):
        if not pid.isdigit():
            continue
        root = '/proc/' + pid
        entry = stat(root + '/stat')
        if not entry:
            continue
        entry.update(status(root + '/status'))
        if entry['name'] in ('python', 'python3', 'sh', 'exe', 'busybox'):
            command = read(root + '/cmdline').split('\0')
            names = {'main.py', 'moonraker.py', 'proxy.py', 'fakemoon.py', 'kobra-ui.sh', 'mjpg_monitor.sh',
                     'sample.py', 'runner.py', 'mdns_responder.py', 'dhcp_watchdog.sh', 'touch.py'}
            entry['role'] = '/'.join(os.path.basename(arg) for arg in command if os.path.basename(arg) in names)
            if entry['role'] == 'main.py':
                try:
                    entry['role'] += ' (deployed)' if os.readlink(root + '/cwd').endswith('/90-kobra-ui') else ' (test)'
                except OSError:
                    pass
        if entry['ppid'] == 2:
            entry['wchan'] = read(root + '/wchan').strip()
        if entry.get('VmRSS', 0) and (entry['name'] in {'K3SysUi', 'gkapi', 'gklib', 'rinkhals-web',
                                                      'mjpg_streamer', 'lighttpd', 'socat'} or entry.get('role')):
            entry.update(memory(root + '/smaps_rollup'))
        try:
            tids = os.listdir(root + '/task')
        except OSError:
            continue
        entry['threads'] = {}
        for tid in tids:
            path = root + '/task/' + tid
            task = stat(path + '/stat')
            if task:
                task.update(status(path + '/status'))
                entry['threads'][tid] = task
        processes[pid] = entry
    return data


def sample(label, guard=lambda: None, seconds=63):
    start = time.monotonic()
    for offset in range(0, seconds + 1, 21):
        while time.monotonic() < start + offset:
            guard()
            time.sleep(min(2, max(0, start + offset - time.monotonic())))
        guard()
        snapshot = proc_snapshot()
        snapshot['label'] = label
        print(json.dumps(snapshot, separators=(',', ':')), flush=True)


if __name__ == '__main__':
    sample(sys.argv[1] if len(sys.argv) > 1 else 'deployed')
