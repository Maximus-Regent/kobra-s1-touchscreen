"""Use the shared panel FIFO and serialize bench queue updates."""
import fcntl
import os
import sys
import time
from pathlib import Path

QUEUE = Path("/tmp/panel.next")
LOCK = Path("/tmp/panel.lock")


def main(action, track):
    # Lock the directory inode without introducing another shared pathname.
    fd = os.open("/tmp", os.O_RDONLY | os.O_DIRECTORY)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        lines = QUEUE.read_text().splitlines(keepends=True) if QUEUE.exists() else []
        names = [line.split()[0] if line.split() else "" for line in lines]
        owner = f"{track} {int(time.time())}"
        if action == "enqueue":
            if track not in names:
                with QUEUE.open("a") as output:
                    output.write(owner + "\n")
            return 0
        if names and names[0] != track:
            print(f"Panel queue is headed by {names[0] or '(blank line)'}", file=sys.stderr)
            return 75
        if action == "peek":
            return 75 if LOCK.is_dir() else 0
        try:
            LOCK.mkdir()
        except FileExistsError:
            print("Panel is locked", file=sys.stderr)
            return 75
        (LOCK / "owner").write_text(owner + "\n")
        try:
            if names:
                # Keep the inode for peers using shell append. They should also flock /tmp.
                with QUEUE.open("r+") as queue:
                    queue.readline()
                    rest = queue.read()
                    queue.seek(0)
                    queue.write(rest)
                    queue.truncate()
                if not rest and QUEUE.stat().st_size == 0:
                    QUEUE.unlink()
        except Exception:
            (LOCK / "owner").unlink()
            LOCK.rmdir()
            raise
        print(owner)
        return 0
    finally:
        os.close(fd)


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
