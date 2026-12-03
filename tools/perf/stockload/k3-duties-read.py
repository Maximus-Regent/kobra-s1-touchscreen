"""Inspect only the stock process's FD links and its matching socket rows."""
import ipaddress
from pathlib import Path
import re
import subprocess
import sys


def identity(proc):
    fields = (proc / 'stat').read_text().rsplit(') ', 1)[1].split()
    return (proc / 'comm').read_text().strip(), fields[0], fields[19]


def endpoint(address):
    host, port = address.split(':')
    raw = bytes.fromhex(host)
    ip = ipaddress.ip_address(b''.join(raw[i:i + 4][::-1] for i in range(0, len(raw), 4)))
    return '%s:%d' % (str(ip) if ip.is_loopback or ip.is_unspecified else 'non-loopback', int(port, 16))


def sockets(proc, wanted):
    entries = {}
    for line in (proc / 'net/unix').read_text().splitlines()[1:]:
        cols = line.split(maxsplit=7)
        if cols[6] in wanted:
            entries[cols[6]] = 'unix type=%s state=%s %s' % (
                cols[4], cols[5], cols[7] if len(cols) == 8 else '(unnamed)')
    for proto in ('tcp', 'tcp6', 'udp', 'udp6'):
        table = proc / 'net' / proto
        if not table.exists():
            continue
        for line in table.read_text().splitlines()[1:]:
            cols = line.split()
            if cols[9] in wanted:
                entries[cols[9]] = '%s %s -> %s state=%s' % (
                    proto, endpoint(cols[1]), endpoint(cols[2]), cols[3])
    for name, columns in (('netlink', 'protocol=%s port=%s'), ('packet', 'refcount=%s type=%s')):
        table = proc / 'net' / name
        if table.exists():
            for line in table.read_text().splitlines()[1:]:
                cols = line.split()
                if cols[-1] in wanted:
                    entries[cols[-1]] = name + ' ' + (columns % (cols[1], cols[2]))
    return entries


def run(pid):
    proc = Path('/proc') / str(pid)
    before = identity(proc)
    if before[0] != 'K3SysUi':
        raise SystemExit('PID is no longer K3SysUi')
    fds = {}
    for link in (proc / 'fd').iterdir():
        try:
            mode = link.lstat().st_mode
            target = str(link.readlink())
        except OSError:
            continue
        fds[int(link.name)] = (('r' if mode & 0o400 else '-') + ('w' if mode & 0o200 else '-'), target)
    fd_sockets = {fd: match[1] for fd, (_, target) in fds.items()
                  if (match := re.fullmatch(r'socket:\[(\d+)\]', target))}
    mapped = sockets(proc, set(fd_sockets.values()))
    try:
        children = (proc / 'task' / str(pid) / 'children').read_text().split()
    except OSError:
        ps = subprocess.run(['ps', '-o', 'pid,ppid,comm'], capture_output=True, text=True)
        children = [line.split(maxsplit=2)[::2] for line in ps.stdout.splitlines()[1:]
                    if len(line.split()) >= 3 and line.split()[1] == str(pid)] if ps.returncode == 0 else None
    if identity(proc) != before:
        raise SystemExit('K3SysUi identity or state changed during the snapshot')
    print('K3SysUi pid=%d state=%s starttime=%s current_children=%s' % (pid, *before[1:], children))
    for fd, (mode, target) in sorted(fds.items()):
        if fd in fd_sockets:
            target += ' ' + mapped.get(fd_sockets[fd], '(no match in UNIX/TCP/UDP tables)')
        print('%d %s %s' % (fd, mode, target))


if __name__ == '__main__':
    run(int(sys.argv[1]))
