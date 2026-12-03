"""Guard a staged app, then run its normal class or the native profiler entry point."""
import errno
import os
import runpy
import socket
import sys
from functools import wraps
from pathlib import Path

FAKE = ("127.0.0.1", 7199)
FAKE_URL = "http://127.0.0.1:7199"


def install_guards(runtime, flash):
    """Guard Python socket and filesystem operations, including direct client calls."""
    def reject(message):
        print(f"BENCH GUARD: {message}", file=sys.stderr, flush=True)
        raise PermissionError(errno.EPERM, message)

    def destination(address):
        if address != FAKE:
            reject(f"socket destination refused: {address!r}")

    def check_address(connect):
        @wraps(connect)
        def checked(sock, address):
            destination(address)
            return connect(sock, address)
        return checked

    def writable(path, dir_fd=-1, *, allow_devnull=False):
        if path is None or isinstance(path, int):
            return
        path = Path(os.fsdecode(path))
        if dir_fd >= 0 and not path.is_absolute():
            path = Path(f"/proc/self/fd/{dir_fd}").readlink() / path
        path = path.resolve()
        if allow_devnull and path == Path("/dev/null"):
            return
        if not path.is_relative_to(runtime) and not path.is_relative_to(flash):
            reject(f"write outside bench directories refused: {path}")

    def audit(event, args):
        if event == "socket.connect":
            destination(args[1])
        elif event in {"socket.bind", "socket.sendto", "socket.sendmsg"}:
            reject(f"{event} refused")
        elif event == "socket.__new__":
            _, family, kind, protocol = args
            if family not in (socket.AF_INET, socket.AF_UNIX) or kind & 0xF != socket.SOCK_STREAM:
                reject(f"socket family/type refused: {family}/{kind}/{protocol}")
        elif event == "socket.getaddrinfo" and args[:2] != FAKE:
            reject(f"socket lookup refused: {args[:2]!r}")
        elif event in {"socket.gethostbyname", "socket.gethostbyaddr", "socket.getnameinfo"}:
            reject(f"{event} refused")
        elif event == "open":
            path, _, flags = args
            if flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND):
                writable(path, allow_devnull=True)
        elif event in {"os.remove", "os.rmdir", "os.mkdir", "os.chmod", "os.chown", "os.utime",
                       "os.truncate"}:
            dir_fd = args[-1] if event in {"os.remove", "os.rmdir", "os.mkdir", "os.chmod",
                                           "os.chown", "os.utime"} else -1
            writable(args[0], dir_fd)
        elif event in {"os.rename", "os.link"}:
            writable(args[0], args[2])
            writable(args[1], args[3])
        elif event == "os.symlink":
            writable(args[1], args[2])
        elif event == "subprocess.Popen":
            executable, command, *_ = args
            if executable == "file" and command[:2] == ["file", "-b"] and len(command) == 3:
                if Path(command[2]).resolve() == Path(sys.executable).resolve():
                    return  # The stock LVGL binding calls platform.architecture().
            if (executable, command) not in (("ifconfig", ["ifconfig", "wlan0"]),
                                             ("iw", ["iw", "dev", "wlan0", "link"])):
                reject(f"subprocess refused: {executable!r}")
        elif event in {"os.system", "os.exec", "os.posix_spawn", "os.fork", "os.forkpty",
                       "os.kill", "os.killpg"}:
            reject(f"{event} refused")

    sys.addaudithook(audit)
    # Check Python connect calls before C-level parsing can resolve a hostname.
    socket.socket.connect = check_address(socket.socket.connect)
    socket.socket.connect_ex = check_address(socket.socket.connect_ex)


def prepare(app_class):
    """Keep app startup from writing to the live input device before ownership is checked."""
    def blocked(*args, **kwargs):
        raise RuntimeError("printer restart disabled during the panel benchmark")

    app_class.reboot = app_class.to_stock = blocked
    app_class.keep_stock_paused = lambda self: None
    app_class.reset_touch_axes = staticmethod(lambda: None)
    app_class.backlight = lambda self, value: None
    original = app_class.render
    home_pending = True

    def render_until_home(app, *args, **kwargs):
        nonlocal home_pending
        result = original(app, *args, **kwargs)
        view = getattr(app, "view", None)
        if home_pending and view and view[1] == "home":
            home_pending = False
            (Path(os.environ["KOBRA_BENCH_RUN"]) / "app.ready").touch()
            # The native hook can wrap this method after prepare() returns.
            if app_class.render is render_until_home:
                app_class.render = original
        return result

    app_class.render = render_until_home


def main():
    if os.environ.get("KOBRA_MOONRAKER") != FAKE_URL:
        raise SystemExit("bench_app requires fake Moonraker on 127.0.0.1:7199")
    runtime = Path(os.environ["KOBRA_APP_PID_PATH"]).parent
    flash = Path(os.environ["KOBRA_BENCH_RUN"]).parent
    install_guards(runtime, flash)

    sys.path.insert(0, str(Path.cwd()))
    if len(sys.argv) > 1 and sys.argv[1] == "--native-hook":
        sys.modules["bench_app"] = sys.modules[__name__]
        runpy.run_path("main.py", run_name="__main__")
        return

    import main

    if os.environ.get("KOBRA_PERF") == "1":
        try:
            import perfmon

            perfmon.install(main.lv, main.App)
        except Exception:
            import logging

            logging.getLogger("bench_app").exception("perf hook disabled")
    prepare(main.App)
    (runtime / "app.pid").write_text(str(os.getpid()))
    main.App().run()


if __name__ == "__main__":
    main()
