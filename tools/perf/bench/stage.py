"""Prepare a throwaway source copy, keeping deployed pid and log paths out of it."""
import hashlib
import re
import sys
from pathlib import Path

directory, runtime, native = sys.argv[1:]
source = Path(directory)
hashes = []
for path in sorted(source.glob("*.py")):
    content = path.read_bytes()
    hashes.append(f"{hashlib.sha256(content).hexdigest()}  {path.name}")
    if path.name == "perfmon.py":
        continue
    content = re.sub(rb"/tmp/kobra-ui(?:-app)?\.pid", (runtime + "/app.pid").encode(), content)
    content = content.replace(b"/tmp/kobra-ui.log", (runtime + "/app.log").encode())
    if path.name == "main.py" and native == "native":
        marker = b"if __name__ == '__main__':"
        if content.count(marker) != 1:
            raise ValueError("native hook check requires the patched baseline entry point")
        content = content.replace(marker, marker + b"\n    from bench_app import prepare\n    prepare(App)")
    path.write_bytes(content)
(source / "source.sha256").write_text("\n".join(hashes) + "\n")
