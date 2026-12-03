"""Verify the panel's process identities and exclusive evdev grab."""
import argparse
import errno
import fcntl
import os
from pathlib import Path

PROC = Path("/proc")
DEPLOYED = Path("/useremain/home/rinkhals/apps/90-kobra-ui")
DEVICE = "/dev/input/event0"
EVIOCGRAB = 0x40044590
STOCK = "K3SysUi"


def stat(pid):
    return (PROC / str(pid) / "stat").read_text().rsplit(") ", 1)[1].split()


def process(pid):
    fields = stat(pid)
    if fields[0] in {"X", "Z"}:
        raise ProcessLookupError(pid)
    return fields


def processes():
    for entry in PROC.iterdir():
        if not entry.name.isdecimal():
            continue
        try:
            argv = (entry / "cmdline").read_bytes().rstrip(b"\0").split(b"\0")
            fields = process(entry.name)
            cwd = (entry / "cwd").readlink()
            yield int(entry.name), argv, fields[0], cwd
        except (FileNotFoundError, ProcessLookupError):
            continue


def deployed_processes():
    app, supervisor = [], []
    for pid, argv, _, cwd in processes():
        if cwd != DEPLOYED:
            continue
        if Path(os.fsdecode(argv[0])).name.startswith("python"):
            app.append(pid)
        if any(Path(os.fsdecode(arg)).name == "kobra-ui.sh" for arg in argv[:2]):
            supervisor.append(pid)
    return app, supervisor


def pid_file(path):
    try:
        return int(Path(path).read_text())
    except (FileNotFoundError, ValueError):
        return None


def normal(stock=None):
    apps, supervisors = deployed_processes()
    pid = pid_file("/tmp/kobra-ui-app.pid")
    supervisor = pid_file("/tmp/kobra-ui.pid")
    if pid is None or supervisor is None or apps != [pid] or supervisors != [supervisor]:
        raise RuntimeError(f"expected one deployed app and supervisor, found app={apps}, supervisor={supervisors}")
    argv = (PROC / str(pid) / "cmdline").read_bytes().rstrip(b"\0").split(b"\0")
    if argv[1:] != [b"main.py"] or int(process(pid)[1]) != supervisor:
        raise RuntimeError(f"deployed PID {pid} is not the supervised python main.py")
    if stock is not None:
        check_openers(stock, pid)
    return pid


def stock_paused(pid):
    name = (PROC / str(pid) / "comm").read_text().strip()
    if name != STOCK or process(pid)[0] != "T":
        raise RuntimeError(f"expected paused {STOCK}, PID {pid}")


def touch_fds(pid):
    result = []
    try:
        entries = list((PROC / str(pid) / "fd").iterdir())
    except FileNotFoundError:
        return result
    for entry in entries:
        try:
            if str(entry.readlink()) == DEVICE:
                result.append(entry)
        except FileNotFoundError:
            continue
    return result


def check_grab(required):
    with open(DEVICE, "rb", buffering=0) as probe:
        try:
            fcntl.ioctl(probe, EVIOCGRAB, 1)
        except OSError as error:
            if error.errno != errno.EBUSY or not required:
                raise
        else:
            fcntl.ioctl(probe, EVIOCGRAB, 0)
            if required:
                raise RuntimeError("touchscreen is open but has no exclusive grab")


def check_openers(stock, app=None, observer=None):
    stock_paused(stock)
    openers = {pid: fds for pid, _, _, _ in processes() if (fds := touch_fds(pid))}
    unexpected = openers.keys() - {stock, app, observer}
    if unexpected or (app is not None and app not in openers):
        raise RuntimeError(f"unexpected touchscreen ownership: openers={sorted(openers)}, expected app={app}")
    check_grab(app is not None)
    return openers


def stopped(stock):
    apps, supervisors = deployed_processes()
    if apps or supervisors:
        raise RuntimeError(f"deployed processes survived stop: app={apps}, supervisor={supervisors}")
    return check_openers(stock)


class BenchApp:
    def __init__(self):
        cwd = Path.cwd()
        job = cwd.parent
        track_dir = job.parent
        if track_dir.parent != Path("/useremain/tmp") or not job.name.startswith("bench-"):
            raise RuntimeError("touch requires a bench run directory")
        runtime = Path("/tmp") / track_dir.name / job.name
        owner = (Path("/tmp/panel.lock") / "owner").read_text().strip()
        if not owner or owner.split()[0] != track_dir.name:
            raise RuntimeError("touch requires the track's panel lock")
        self.pid = int((runtime / "app.pid").read_text())
        self.stock = int((job / "stock.pid").read_text())
        if not (cwd / "app.ready").is_file():
            raise RuntimeError("bench app did not signal Home readiness")
        proc = PROC / str(self.pid)
        if (proc / "cwd").readlink() != runtime / (cwd / "source").read_text().strip():
            raise RuntimeError("app PID is not running its staged bench source")
        env = (proc / "environ").read_bytes().split(b"\0")
        required = {
            "KOBRA_MOONRAKER": "http://127.0.0.1:7199",
            "KOBRA_BENCH_OWNER": owner,
            "KOBRA_APP_PID_PATH": str(runtime / "app.pid"),
            "KOBRA_BENCH_RUN": str(cwd),
        }
        if not all(os.fsencode(f"{key}={val}") in env for key, val in required.items()):
            raise RuntimeError("app PID is not the guarded app for this run")
        self.start_time = process(self.pid)[19]
        self.fd = None
        self.openers = self.check_phase()

    def check_phase(self):
        self.check_alive()
        for log in ("app.out", "app.log"):
            path = Path(log)
            if path.exists() and b"EVIOCGRAB" in path.read_bytes():
                raise RuntimeError(f"LVGL reported a touchscreen grab failure in {log}")
        openers = check_openers(self.stock, self.pid, observer=os.getpid())
        self.fd = openers[self.pid][0]
        return sorted(openers)

    def check_alive(self):
        os.kill(self.pid, 0)
        if process(self.pid)[19] != self.start_time:
            raise RuntimeError("bench app PID was reused")
        if self.fd is not None and str(self.fd.readlink()) != DEVICE:
            raise RuntimeError("bench app lost its touchscreen fd")

    def check_injection(self):
        self.check_alive()
        stock_paused(self.stock)
        check_grab(True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("state", choices=("normal", "stopped", "bench"))
    parser.add_argument("stock", nargs="?", type=int)
    args = parser.parse_args()
    try:
        if args.state == "normal":
            print(f"deployed PID {normal(args.stock)}", flush=True)
        elif args.state == "stopped":
            print(f"after stop, touchscreen openers: {sorted(stopped(args.stock))}", flush=True)
        else:
            app = BenchApp()
            print(f"bench PID {app.pid} holds touchscreen, openers: {app.openers}", flush=True)
    except (OSError, RuntimeError, ValueError) as error:
        parser.exit(1, f"{args.state}: {error}\n")


if __name__ == "__main__":
    main()
