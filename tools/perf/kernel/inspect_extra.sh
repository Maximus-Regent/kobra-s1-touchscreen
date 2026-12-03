#!/usr/bin/env bash
set -euo pipefail
ssh -o BatchMode=yes -o ConnectTimeout=8 kobra 'python -u -' <<'PY'
import glob, os, subprocess

def rd(p):
    try:
        with open(p) as f: return f.read().strip()
    except Exception: return ""

print("=== PREEMPT SYMS ===")
print(subprocess.check_output("grep -i preempt /proc/kallsyms | grep -E ' (T|t) ' | head -n 30", shell=True).decode())

print("=== ALL OOM SCORES (top 15) ===")
rows = []
for pd in glob.glob("/proc/[0-9]*"):
    try:
        pid = int(os.path.basename(pd))
        sc = int(rd(f"{pd}/oom_score") or 0)
        adj = rd(f"{pd}/oom_score_adj")
        st = rd(f"{pd}/statm").split()
        rss_kb = int(st[1]) * 4 if len(st) > 1 else 0
        comm = rd(f"{pd}/comm")
        cmd = rd(f"{pd}/cmdline").replace("\x00", " ").strip()[:45]
        if rss_kb > 0 or sc > 0:
            rows.append((sc, rss_kb, pid, adj, comm, cmd))
    except Exception:
        pass
for sc, rss_kb, pid, adj, comm, cmd in sorted(rows, reverse=True)[:15]:
    print(f"  score={sc:4d} adj={adj:4s} rss={rss_kb:6d}K pid={pid:5d} comm={comm:16s} {cmd}")

print("=== WORKQUEUE SYSFS ===")
print(sorted(os.listdir("/sys/devices/virtual/workqueue")) if os.path.isdir("/sys/devices/virtual/workqueue") else "NONE")
for d in glob.glob("/sys/devices/virtual/workqueue/*"):
    bn = os.path.basename(d)
    if any(k in bn for k in ("uvc", "events", "writeback", "mmc")):
        vals = {f: rd(f"{d}/{f}") for f in sorted(os.listdir(d)) if os.path.isfile(f"{d}/{f}")}
        print(f"  {bn}: {vals}")

print("=== WRITABLE MODULE PARAMS (drm, uvcvideo, block) ===")
for p in ("/sys/module/drm/parameters/vblankoffdelay",
          "/sys/module/uvcvideo/parameters/nodrop",
          "/sys/module/uvcvideo/parameters/quirks",
          "/sys/block/mmcblk0/queue/scheduler",
          "/sys/block/mmcblk0/queue/read_ahead_kb",
          "/sys/block/mmcblk0/queue/iostats",
          "/sys/kernel/debug/fault_around_bytes"):
    if os.path.exists(p):
        st = os.stat(p)
        print(f"  {oct(st.st_mode)} {p} = {rd(p)}")

print("=== LOCK & QUEUE ===")
print("LOCK:", rd("/tmp/panel.lock/owner") or "FREE")
print("QUEUE:\n" + (rd("/tmp/panel.next") or "EMPTY"))
PY
