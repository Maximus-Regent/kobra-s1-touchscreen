"""Run the fake endpoint and the sampler in one helper process on the printer."""
import os
import signal
import traceback
from pathlib import Path
from threading import Thread
from time import sleep

import scenarios
from fakemoon import FakeMoonraker, ThreadingHTTPServer


class Shutdown(BaseException):
    pass


def stop(*args):
    raise Shutdown


def serve(job):
    request = job / "sampler.request"
    while True:
        if not request.exists():
            sleep(.15)
            continue
        run, slot, arm, instrument, cache, uptime, *args = (
            os.fsdecode(value) for value in request.read_bytes().split(b"\0")[:-1]
        )
        request.unlink()
        directory = Path(run)
        if directory.parent != job:
            raise ValueError("sampler request must refer to a local arm")
        try:
            os.chdir(directory)
            os.environ.update(KOBRA_BENCH_SLOT=slot, KOBRA_BENCH_ARM=arm,
                              KOBRA_PERF=instrument, KOBRA_BENCH_CACHE=cache)
            scenarios.main(["--uptime", uptime, *args], hosted=True)
            status = 0
        except (Exception, SystemExit):
            traceback.print_exc()
            status = 1
        finally:
            os.chdir(job)
        completed = directory / "sampler.next-status"
        completed.write_text(f"{status}\n")
        completed.replace(directory / "sampler.status")


def main():
    job = Path.cwd()
    signal.signal(signal.SIGTERM, stop)
    with ThreadingHTTPServer(("127.0.0.1", 7199), FakeMoonraker) as server:
        server.job_dir = job
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        (job / "host.ready").touch()
        try:
            serve(job)
        except Shutdown:
            pass
        finally:
            server.shutdown()
            thread.join()


if __name__ == "__main__":
    main()
