"""Guarded, 100%-reversible runtime kernel A/B experiments on the Kobra S1."""
import ctypes
import fcntl
import glob
import json
import mmap
import os
import random
import shutil
import signal
import statistics
import struct
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

REAL_MOON = "http://127.0.0.1:7125"
CAM_SNAP = "http://127.0.0.1:8080/?action=snapshot"
IDLE_STATES = {"standby", "complete", "cancelled"}
CLK_TCK = os.sysconf("SC_CLK_TCK")
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))

TUNABLES = [
    "/proc/sys/vm/compaction_proactiveness",
    "/proc/sys/vm/watermark_scale_factor",
    "/proc/sys/vm/vfs_cache_pressure",
    "/proc/sys/vm/dirty_background_ratio",
    "/proc/sys/vm/dirty_ratio",
    "/proc/sys/vm/dirty_background_bytes",
    "/proc/sys/vm/dirty_bytes",
    "/proc/sys/vm/dirty_writeback_centisecs",
    "/sys/block/mmcblk0/queue/scheduler",
    "/sys/block/mmcblk0/queue/read_ahead_kb",
    "/sys/block/mmcblk0/queue/iostats",
    "/sys/kernel/debug/fault_around_bytes",
    "/sys/module/drm/parameters/vblankoffdelay",
]


def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def rd(path, default=""):
    try:
        return Path(path).read_text().strip()
    except Exception:
        return default


def wr(path, val):
    Path(path).write_text(f"{val}\n")


def active_scheduler(raw):
    # "[mq-deadline] none" -> "mq-deadline"
    for tok in raw.split():
        if tok.startswith("[") and tok.endswith("]"):
            return tok[1:-1]
    return raw.strip()


def snapshot_tunables():
    snap = {}
    for p in TUNABLES:
        if os.path.exists(p):
            v = rd(p)
            snap[p] = active_scheduler(v) if p.endswith("/scheduler") else v
    return snap


def restore_tunables(snap):
    # Restore dirty_* carefully: zero *_bytes before setting *_ratio if *_bytes was 0
    order = [p for p in TUNABLES if p in snap and "dirty_" not in p]
    if snap.get("/proc/sys/vm/dirty_background_bytes") == "0":
        order += ["/proc/sys/vm/dirty_background_bytes", "/proc/sys/vm/dirty_background_ratio"]
    else:
        order += ["/proc/sys/vm/dirty_background_ratio", "/proc/sys/vm/dirty_background_bytes"]
    if snap.get("/proc/sys/vm/dirty_bytes") == "0":
        order += ["/proc/sys/vm/dirty_bytes", "/proc/sys/vm/dirty_ratio"]
    else:
        order += ["/proc/sys/vm/dirty_ratio", "/proc/sys/vm/dirty_bytes"]
    if "/proc/sys/vm/dirty_writeback_centisecs" in snap:
        order.append("/proc/sys/vm/dirty_writeback_centisecs")
    for p in order:
        try:
            cur = rd(p)
            if p.endswith("/scheduler"):
                cur = active_scheduler(cur)
            if cur != snap[p]:
                wr(p, snap[p])
        except Exception as e:
            log(f"WARN restore {p} -> {snap[p]}: {e}")


def verify_tunables(snap):
    mismatches = {}
    for p, want in snap.items():
        cur = rd(p)
        if p.endswith("/scheduler"):
            cur = active_scheduler(cur)
        if cur != want:
            mismatches[p] = {"want": want, "got": cur}
    return mismatches


def http_json(url, timeout=3):
    with OPENER.open(url, timeout=timeout) as r:
        return json.load(r)


def check_printer_idle():
    data = http_json(REAL_MOON + "/printer/objects/query?mcu&print_stats=state&webhooks=state")
    st = data["result"]["status"]
    pstate = st["print_stats"]["state"]
    wstate = st["webhooks"]["state"]
    if pstate not in IDLE_STATES:
        raise RuntimeError(f"Printer left idle state: {pstate}")
    if wstate != "ready":
        raise RuntimeError(f"Printer webhooks not ready: {wstate}")
    return st.get("mcu", {}).get("last_stats", {})


def find_pid_by_comm(name):
    out = []
    for pd in glob.glob("/proc/[0-9]*"):
        if rd(f"{pd}/comm") == name:
            out.append(int(os.path.basename(pd)))
    return sorted(out)


def find_uvc_kworkers():
    out = []
    for pd in glob.glob("/proc/[0-9]*"):
        c = rd(f"{pd}/comm")
        if "uvcvideo" in c:
            out.append((int(os.path.basename(pd)), c))
    return sorted(out)


def set_process_nice(pid, nice_val, include_threads=True):
    tids = [pid]
    if include_threads:
        tids = [int(os.path.basename(t)) for t in glob.glob(f"/proc/{pid}/task/[0-9]*")]
    for tid in tids:
        try:
            os.setpriority(os.PRIO_PROCESS, tid, nice_val)
        except OSError:
            pass


def set_process_timerslack(pid, ns_val):
    for t in glob.glob(f"/proc/{pid}/task/[0-9]*"):
        try:
            wr(f"{t}/timerslack_ns", ns_val)
        except Exception:
            pass


def parse_stat_ticks_nice(path):
    txt = rd(path)
    if not txt:
        return None
    rp = txt.rfind(")")
    if rp < 0:
        return None
    f = txt[rp + 2 :].split()
    return int(f[11]) + int(f[12]), int(f[16])


def parse_ctxt_switches(status_path):
    vol = nonvol = 0
    for line in rd(status_path).splitlines():
        if line.startswith("voluntary_ctxt_switches:"):
            vol = int(line.split(":")[1].strip())
        elif line.startswith("nonvoluntary_ctxt_switches:"):
            nonvol = int(line.split(":")[1].strip())
    return vol, nonvol


def snap_telemetry(gklib_pid):
    t = time.monotonic()
    # System CPU & ctxt & intr
    cpu = []
    ctxt = intr = 0
    for line in rd("/proc/stat").splitlines():
        p = line.split()
        if not p:
            continue
        if p[0] == "cpu":
            cpu = [int(x) for x in p[1:9]]
        elif p[0] == "ctxt":
            ctxt = int(p[1])
        elif p[0] == "intr":
            intr = int(p[1])
    # Meminfo
    mem = {}
    for line in rd("/proc/meminfo").splitlines():
        p = line.split()
        if p[0].rstrip(":") in ("MemAvailable", "MemFree", "Cached", "Dirty", "Active(file)", "Inactive(file)"):
            mem[p[0].rstrip(":")] = int(p[1])
    # Zoneinfo Normal watermarks
    zone = {}
    in_norm = False
    for line in rd("/proc/zoneinfo").splitlines():
        if "zone   Normal" in line:
            in_norm = True
        elif "zone  Movable" in line:
            in_norm = False
        elif in_norm:
            p = line.split()
            if len(p) == 2 and p[0] in ("min", "low", "high"):
                zone[p[0]] = int(p[1])
    # vmstat
    vm = {}
    for line in rd("/proc/vmstat").splitlines():
        p = line.split()
        if len(p) == 2 and p[0] in (
            "pgsteal_kswapd", "pgsteal_direct", "allocstall_normal", "compact_stall",
            "workingset_refault_file", "workingset_activate_file", "pgfault", "pgmajfault",
        ):
            vm[p[0]] = int(p[1])
    # IRQs
    irqs = {}
    for line in rd("/proc/interrupts").splitlines():
        if ":" not in line:
            continue
        k, rest = line.split(":", 1)
        k = k.strip()
        if k in ("17", "33", "34", "37", "47", "48", "57", "58"):
            parts = rest.split()
            if parts and parts[0].isdigit():
                irqs[k] = int(parts[0])
    # gklib all threads
    gk_ticks = gk_vol = gk_nonvol = 0
    gk_nices = set()
    for td in glob.glob(f"/proc/{gklib_pid}/task/[0-9]*"):
        tn = parse_stat_ticks_nice(f"{td}/stat")
        if tn:
            gk_ticks += tn[0]
            gk_nices.add(tn[1])
        v, nv = parse_ctxt_switches(f"{td}/status")
        gk_vol += v
        gk_nonvol += nv
    # ksoftirqd/0, kcompactd0, kswapd0, uvcvideo kworkers
    special = {}
    for name, pids in [
        ("ksoftirqd", [7]),
        ("kcompactd", find_pid_by_comm("kcompactd0")),
        ("kswapd", find_pid_by_comm("kswapd0")),
        ("uvcvideo", [p for p, _ in find_uvc_kworkers()]),
    ]:
        tk = v = nv = 0
        ns = []
        for p in pids:
            tn = parse_stat_ticks_nice(f"/proc/{p}/stat")
            if tn:
                tk += tn[0]
                ns.append(tn[1])
            sv, snv = parse_ctxt_switches(f"/proc/{p}/status")
            v += sv
            nv += snv
        special[name] = {"ticks": tk, "vol": v, "nonvol": nv, "nices": ns}
    mcu = check_printer_idle()
    return {
        "t": t, "cpu": cpu, "ctxt": ctxt, "intr": intr, "mem": mem, "zone": zone,
        "vm": vm, "irqs": irqs,
        "gklib": {"ticks": gk_ticks, "vol": gk_vol, "nonvol": gk_nonvol, "nices": sorted(gk_nices)},
        "special": special, "mcu": mcu,
    }


def diff_telemetry(s0, s1):
    dt = max(1e-6, s1["t"] - s0["t"])
    cd = [b - a for a, b in zip(s0["cpu"], s1["cpu"])]
    ctot = sum(cd) or 1
    cpu_pct = {k: round(100.0 * d / ctot, 2) for k, d in zip(["user", "nice", "sys", "idle", "iowait", "irq", "softirq", "steal"], cd)}
    gk_cpu = round(100.0 * (s1["gklib"]["ticks"] - s0["gklib"]["ticks"]) / (CLK_TCK * dt), 2)
    gk_vol = round((s1["gklib"]["vol"] - s0["gklib"]["vol"]) / dt, 1)
    gk_nonvol = round((s1["gklib"]["nonvol"] - s0["gklib"]["nonvol"]) / dt, 1)
    spec_diff = {}
    for k in s1["special"]:
        a, b = s0["special"][k], s1["special"][k]
        spec_diff[k] = {
            "cpu_pct": round(100.0 * (b["ticks"] - a["ticks"]) / (CLK_TCK * dt), 2),
            "vol_s": round((b["vol"] - a["vol"]) / dt, 1),
            "nonvol_s": round((b["nonvol"] - a["nonvol"]) / dt, 1),
            "nices": b["nices"],
        }
    vm_diff = {k: s1["vm"].get(k, 0) - s0["vm"].get(k, 0) for k in s1["vm"]}
    irq_rate = {k: round((s1["irqs"].get(k, 0) - s0["irqs"].get(k, 0)) / dt, 1) for k in s1["irqs"]}
    m0, m1 = s0["mcu"], s1["mcu"]
    mcu_delta = {
        "retransmit_delta": m1.get("bytes_retransmit", 0) - m0.get("bytes_retransmit", 0),
        "invalid_delta": m1.get("bytes_invalid", 0) - m0.get("bytes_invalid", 0),
        "stalled_bytes": m1.get("stalled_bytes", 0),
        "srtt": m1.get("srtt"),
        "rttvar": m1.get("rttvar"),
        "rto": m1.get("rto"),
        "send_seq_delta": m1.get("send_seq", 0) - m0.get("send_seq", 0),
    }
    return {
        "dt": round(dt, 2),
        "cpu_pct": cpu_pct,
        "ctxt_s": round((s1["ctxt"] - s0["ctxt"]) / dt, 1),
        "intr_s": round((s1["intr"] - s0["intr"]) / dt, 1),
        "mem_end": s1["mem"],
        "zone_end": s1["zone"],
        "gklib": {"cpu_pct": gk_cpu, "vol_s": gk_vol, "nonvol_s": gk_nonvol, "nices": s1["gklib"]["nices"]},
        "special": spec_diff,
        "vm_delta": vm_diff,
        "irq_rate": irq_rate,
        "mcu": mcu_delta,
    }


def check_camera_snapshot():
    try:
        t0 = time.monotonic()
        with OPENER.open(CAM_SNAP, timeout=3) as r:
            data = r.read()
        dt_ms = (time.monotonic() - t0) * 1000.0
        ok = r.status == 200 and len(data) > 5000 and data[:2] == b"\xff\xd8"
        return {"ok": ok, "bytes": len(data), "ms": round(dt_ms, 1)}
    except Exception as e:
        return {"ok": False, "error": str(e)}


def reset_overlay_standby(job):
    f = job / "fake.json"
    if f.exists():
        f.unlink()
    time.sleep(2.2)


def fadvise_dontneed(fd, length):
    if hasattr(os, "posix_fadvise"):
        os.posix_fadvise(fd, 0, length, os.POSIX_FADV_DONTNEED)
        return "os.posix_fadvise"
    libc = ctypes.CDLL(None, use_errno=True)
    # ARM EABI SYS_arm_fadvise64_64 = 270: syscall(270, fd, advice=4, off_lo, off_hi, len_lo, len_hi)
    rc = libc.syscall(270, ctypes.c_int(fd), ctypes.c_int(4),
                      ctypes.c_uint32(0), ctypes.c_uint32(0),
                      ctypes.c_uint32(length & 0xFFFFFFFF), ctypes.c_uint32(length >> 32))
    if rc != 0:
        raise OSError(ctypes.get_errno(), "arm_fadvise64_64 failed")
    return "syscall_270"


def run_sampler_arm(job, runtime, slot, arm, cache_dir, args, host_pid, app_pid):
    live = job / "live"
    for f in ("sampler.status", "external.json"):
        p = live / f
        if p.exists():
            p.unlink()
    uptime = str(int(float(rd("/proc/uptime").split()[0])))
    (live / "provenance.txt").write_text(f"slot: {slot}\narm: {arm}\nuptime: {rd('/proc/uptime')}\n")
    payload = "\0".join([str(live), slot, arm, "1", str(cache_dir), uptime, *args]) + "\0"
    (job / "sampler.next").write_bytes(payload.encode())
    os.replace(job / "sampler.next", job / "sampler.request")
    status_file = live / "sampler.status"
    while not status_file.exists():
        os.kill(host_pid, 0)
        os.kill(app_pid, 0)
        time.sleep(0.5)
    rc = int(status_file.read_text().strip())
    if rc != 0:
        raise RuntimeError(f"Sampler failed for arm {arm} (rc={rc})")
    dest = job / arm
    dest.mkdir(exist_ok=True)
    for fn in ("external.json", "provenance.txt", "sampler.status"):
        src = live / fn
        if src.exists():
            shutil.copy2(src, dest / fn)
    return dest


def run_sleep_jitter_micro(nice_val, slack_ns, n=120):
    os.setpriority(os.PRIO_PROCESS, 0, nice_val)
    wr("/proc/self/timerslack_ns", slack_ns)
    target_ns = 10_000_000  # 10 ms
    overshoots_us = []
    for _ in range(n):
        t0 = time.monotonic_ns()
        time.sleep(0.010)
        dt = time.monotonic_ns() - t0
        overshoots_us.append((dt - target_ns) / 1000.0)
    overshoots_us.sort()
    p95 = overshoots_us[int(len(overshoots_us) * 0.95)]
    return {
        "slack_ns": slack_ns,
        "n": n,
        "median_us": round(statistics.median(overshoots_us), 1),
        "p95_us": round(p95, 1),
        "max_us": round(overshoots_us[-1], 1),
        "min_us": round(overshoots_us[0], 1),
    }


def run_io_bench(flash_dir, gklib_pid, orig_snap):
    test_file = flash_dir / "iotest.bin"
    size = 8 * 1024 * 1024  # 8 MiB on /useremain flash
    log("Exp 5: creating 8 MiB flash test file on /useremain...")
    chunk = os.urandom(65536)
    with open(test_file, "wb") as f:
        for _ in range(size // len(chunk)):
            f.write(chunk)
        f.flush()
        os.fsync(f.fileno())

    configs = [
        ("stock_mq_128", "mq-deadline", "128", "1", "65536"),
        ("none_128", "none", "128", "0", "65536"),
        ("none_32", "none", "32", "0", "16384"),
        ("none_256", "none", "256", "0", "262144"),
    ]
    # Interleaved 2 passes: forward then reverse
    plan = configs + list(reversed(configs))
    results = []
    rng = random.Random(42)
    rand_offsets = [rng.randrange(0, (size - 16384) // 4096) * 4096 for _ in range(32)]
    try:
        for idx, (label, sched, ra, iost, fab) in enumerate(plan):
            wr("/sys/block/mmcblk0/queue/scheduler", sched)
            wr("/sys/block/mmcblk0/queue/read_ahead_kb", ra)
            wr("/sys/block/mmcblk0/queue/iostats", iost)
            wr("/sys/kernel/debug/fault_around_bytes", fab)

            s0 = snap_telemetry(gklib_pid)
            fd = os.open(str(test_file), os.O_RDONLY)
            try:
                # 1) Cold sequential 16 x 512 KiB reads (turntable frame size)
                fadv_method = fadvise_dontneed(fd, size)
                seq_ms = []
                t_seq0 = time.monotonic()
                os.lseek(fd, 0, os.SEEK_SET)
                for _ in range(16):
                    t0 = time.monotonic_ns()
                    buf = os.read(fd, 524288)
                    seq_ms.append((time.monotonic_ns() - t0) / 1e6)
                    if len(buf) != 524288:
                        raise RuntimeError("short read")
                seq_mb_s = 8.0 / max(1e-6, time.monotonic() - t_seq0)

                # 2) Cold random 32 x 16 KiB reads (thumbnail / font)
                fadvise_dontneed(fd, size)
                rnd_ms = []
                for off in rand_offsets:
                    t0 = time.monotonic_ns()
                    buf = os.pread(fd, 16384, off)
                    rnd_ms.append((time.monotonic_ns() - t0) / 1e6)

                # 3) Cold mmap page-fault sweep across 8 x 512 KiB frames (4 MiB)
                fadvise_dontneed(fd, size)
                mm_ms = []
                acc = 0
                with mmap.mmap(fd, 4 * 1024 * 1024, access=mmap.ACCESS_READ) as mm:
                    for fi in range(8):
                        t0 = time.monotonic_ns()
                        base = fi * 524288
                        for off in range(base, base + 524288, 4096):
                            acc += mm[off]
                        mm_ms.append((time.monotonic_ns() - t0) / 1e6)
                fadvise_dontneed(fd, size)
            finally:
                os.close(fd)
            s1 = snap_telemetry(gklib_pid)
            seq_ms.sort()
            rnd_ms.sort()
            mm_ms.sort()
            results.append({
                "pass": idx, "label": label,
                "cfg": {"scheduler": sched, "read_ahead_kb": ra, "iostats": iost, "fault_around_bytes": fab},
                "seq_512k_med_ms": round(statistics.median(seq_ms), 2),
                "seq_512k_p95_ms": round(seq_ms[int(len(seq_ms) * 0.95)], 2),
                "seq_mb_s": round(seq_mb_s, 1),
                "rnd_16k_med_ms": round(statistics.median(rnd_ms), 2),
                "rnd_16k_p95_ms": round(rnd_ms[int(len(rnd_ms) * 0.95)], 2),
                "mmap_512k_med_ms": round(statistics.median(mm_ms), 2),
                "mmap_512k_p95_ms": round(mm_ms[-1], 2),
                "telemetry": diff_telemetry(s0, s1),
            })
    finally:
        restore_tunables(orig_snap)
        if test_file.exists():
            test_file.unlink()
    return results


def trigger_vblank_once():
    DRM_IOCTL_WAIT_VBLANK = 0xC010643A
    FBIO_WAITFORVSYNC = 0x40044620
    try:
        fd = os.open("/dev/dri/card0", os.O_RDWR)
        try:
            buf = bytearray(struct.pack("IIii", 1, 1, 0, 0))
            fcntl.ioctl(fd, DRM_IOCTL_WAIT_VBLANK, buf, True)
            return "drm_wait_vblank"
        finally:
            os.close(fd)
    except Exception as e_drm:
        fd = os.open("/dev/fb0", os.O_RDWR)
        try:
            buf = bytearray(struct.pack("I", 0))
            fcntl.ioctl(fd, FBIO_WAITFORVSYNC, buf, True)
            return f"fbio_vsync (drm err: {e_drm})"
        finally:
            os.close(fd)


def run_drm_vblank_exp(gklib_pid, orig_snap):
    results = []
    plan = [("vb_5000_1", "5000"), ("vb_100_1", "100"), ("vb_100_2", "100"), ("vb_5000_2", "5000")]
    try:
        for label, delay_ms in plan:
            wr("/sys/module/drm/parameters/vblankoffdelay", delay_ms)
            # Wait briefly so any previous vblank timer expires before trigger
            time.sleep(0.3)
            s0 = snap_telemetry(gklib_pid)
            method = trigger_vblank_once()
            time.sleep(5.5)
            s1 = snap_telemetry(gklib_pid)
            vop_irqs = s1["irqs"].get("37", 0) - s0["irqs"].get("37", 0)
            results.append({
                "label": label, "vblankoffdelay_ms": int(delay_ms), "method": method,
                "window_s": round(s1["t"] - s0["t"], 2),
                "vop_irq37_count": vop_irqs,
                "vop_irq37_rate": round(vop_irqs / max(1e-6, s1["t"] - s0["t"]), 1),
                "telemetry": diff_telemetry(s0, s1),
            })
    finally:
        restore_tunables(orig_snap)
    return results


def main():
    runtime = Path(sys.argv[1])
    job = Path(sys.argv[2])
    slot = sys.argv[3]
    host_pid = int(sys.argv[4])
    app_pid = int(sys.argv[5])
    deadline_uptime = float(sys.argv[6])

    gk_pids = find_pid_by_comm("gklib")
    if len(gk_pids) != 1:
        raise RuntimeError(f"Expected 1 gklib, found {gk_pids}")
    gklib_pid = gk_pids[0]

    orig_snap = snapshot_tunables()
    (job / "orig_tunables.json").write_text(json.dumps(orig_snap, indent=2) + "\n")
    cache_dir = job / "cache-shared"
    cache_dir.mkdir(exist_ok=True)
    report = {
        "slot": slot, "gklib_pid": gklib_pid, "app_pid": app_pid,
        "orig_tunables": orig_snap, "experiments": {},
    }

    def time_left():
        return deadline_uptime - float(rd("/proc/uptime").split()[0])

    try:
        # Warmup once so every arm starts with identical warm Files cache (ends on Home standby)
        log("Warming Files thumbnail cache once...")
        run_sampler_arm(job, runtime, slot, "warmup", cache_dir,
                        ["--only", "files", "--rounds", "1", "--warm-cache", "--navigation-seconds", "1.5"],
                        host_pid, app_pid)

        # ---------------- EXP 1a: CFS PRIORITY on Navigation (tabs, standby) ----------------
        log(f"Exp 1a (CFS nice on tabs): time_left={time_left():.0f}s")
        exp1_nav = []
        plan1_nav = [("n10_nav_1", 10), ("n0_nav_1", 0), ("nm3_nav_1", -3),
                     ("nm3_nav_2", -3), ("n0_nav_2", 0), ("n10_nav_2", 10)]
        try:
            for arm, nice_val in plan1_nav:
                if time_left() < 110:
                    log(f"Skipping {arm}: low time budget ({time_left():.0f}s)")
                    break
                set_process_nice(app_pid, nice_val, include_threads=True)
                actual_nice = parse_stat_ticks_nice(f"/proc/{app_pid}/stat")[1]
                s0 = snap_telemetry(gklib_pid)
                run_sampler_arm(job, runtime, slot, arm, cache_dir,
                                ["--only", "tabs", "--rounds", "1", "--navigation-seconds", "2.0"],
                                host_pid, app_pid)
                s1 = snap_telemetry(gklib_pid)
                exp1_nav.append({"arm": arm, "nice": nice_val, "actual_nice": actual_nice, "telemetry": diff_telemetry(s0, s1)})
        finally:
            set_process_nice(app_pid, 10, include_threads=True)
        report["experiments"]["exp1a_nice_tabs"] = exp1_nav

        # ---------------- EXP 3: VM & MEMORY RECLAIM + OOM_SCORE_ADJ (standby) ----------------
        if time_left() >= 110:
            log(f"Exp 3 (VM tuning & oom_score_adj): time_left={time_left():.0f}s")
            oom_before = {"adj": rd(f"/proc/{app_pid}/oom_score_adj"), "score": rd(f"/proc/{app_pid}/oom_score")}
            wr(f"/proc/{app_pid}/oom_score_adj", "300")
            oom_after = {"adj": rd(f"/proc/{app_pid}/oom_score_adj"), "score": rd(f"/proc/{app_pid}/oom_score")}
            wr(f"/proc/{app_pid}/oom_score_adj", "0")
            k3_pids = find_pid_by_comm("K3SysUi")
            oom_check = {
                "app_before": oom_before, "app_after_300": oom_after,
                "k3_score": rd(f"/proc/{k3_pids[0]}/oom_score") if k3_pids else None,
                "gklib_score": rd(f"/proc/{gklib_pid}/oom_score"),
            }

            exp3 = []
            try:
                set_process_nice(app_pid, -3, include_threads=True)
                for arm, tuned in [("vm_stock_1", False), ("vm_tuned_1", True), ("vm_tuned_2", True), ("vm_stock_2", False)]:
                    if time_left() < 95:
                        break
                    if tuned:
                        wr("/proc/sys/vm/compaction_proactiveness", "0")
                        wr("/proc/sys/vm/watermark_scale_factor", "100")
                        wr("/proc/sys/vm/vfs_cache_pressure", "50")
                        wr("/proc/sys/vm/dirty_background_bytes", "2097152")
                        wr("/proc/sys/vm/dirty_bytes", "8388608")
                    else:
                        restore_tunables(orig_snap)
                    s0 = snap_telemetry(gklib_pid)
                    run_sampler_arm(job, runtime, slot, arm, cache_dir,
                                    ["--only", "tabs", "files", "--rounds", "1", "--navigation-seconds", "2.0"],
                                    host_pid, app_pid)
                    s1 = snap_telemetry(gklib_pid)
                    exp3.append({"arm": arm, "tuned": tuned, "telemetry": diff_telemetry(s0, s1)})
            finally:
                restore_tunables(orig_snap)
                set_process_nice(app_pid, 10, include_threads=True)
            report["experiments"]["exp3_vm"] = {"oom_check": oom_check, "arms": exp3}

        # ---------------- EXP 1b: CFS PRIORITY on Motion/Touch (hold+swipe, stays in printing overlay) ----------------
        if time_left() >= 95:
            log(f"Exp 1b (CFS nice on hold+swipe): time_left={time_left():.0f}s")
            exp1_mot = []
            plan1_mot = [("n10_mot_1", 10), ("n0_mot_1", 0), ("nm3_mot_1", -3),
                         ("nm3_mot_2", -3), ("n0_mot_2", 0), ("n10_mot_2", 10)]
            try:
                for arm, nice_val in plan1_mot:
                    if time_left() < 75:
                        break
                    set_process_nice(app_pid, nice_val, include_threads=True)
                    actual_nice = parse_stat_ticks_nice(f"/proc/{app_pid}/stat")[1]
                    s0 = snap_telemetry(gklib_pid)
                    run_sampler_arm(job, runtime, slot, arm, cache_dir,
                                    ["--only", "hold", "swipe", "--rounds", "1"],
                                    host_pid, app_pid)
                    s1 = snap_telemetry(gklib_pid)
                    exp1_mot.append({"arm": arm, "nice": nice_val, "actual_nice": actual_nice, "telemetry": diff_telemetry(s0, s1)})
            finally:
                set_process_nice(app_pid, 10, include_threads=True)
            report["experiments"]["exp1b_nice_motion"] = exp1_mot

        # ---------------- EXP 2: TIMER SLACK (50000 ns vs 1000 ns, stays in printing overlay) ----------------
        if time_left() >= 90:
            log(f"Exp 2 (timerslack_ns): time_left={time_left():.0f}s")
            exp2_micro = []
            try:
                for sl in (50000, 1000, 1000, 50000):
                    exp2_micro.append(run_sleep_jitter_micro(-3, sl, n=120))
            finally:
                os.setpriority(os.PRIO_PROCESS, 0, 0)
                wr("/proc/self/timerslack_ns", "50000")

            exp2_panel = []
            try:
                set_process_nice(app_pid, -3, include_threads=True)
                for arm, sl in [("ts50k_1", 50000), ("ts1k_1", 1000), ("ts1k_2", 1000), ("ts50k_2", 50000)]:
                    if time_left() < 70:
                        break
                    set_process_timerslack(app_pid, sl)
                    actual_sl = rd(f"/proc/{app_pid}/timerslack_ns")
                    s0 = snap_telemetry(gklib_pid)
                    run_sampler_arm(job, runtime, slot, arm, cache_dir,
                                    ["--only", "hold", "swipe", "--rounds", "1"],
                                    host_pid, app_pid)
                    s1 = snap_telemetry(gklib_pid)
                    exp2_panel.append({"arm": arm, "slack_ns": sl, "actual_slack_ns": actual_sl, "telemetry": diff_telemetry(s0, s1)})
            finally:
                set_process_timerslack(app_pid, 50000)
                set_process_nice(app_pid, 10, include_threads=True)
            report["experiments"]["exp2_timerslack"] = {"micro": exp2_micro, "panel": exp2_panel}

        # ---------------- EXP 4: uvcvideo kworker nice -20 vs 0 (stays in printing overlay) ----------------
        if time_left() >= 80:
            log(f"Exp 4 (uvcvideo kworker nice -20 vs 0): time_left={time_left():.0f}s")
            exp4 = []
            uvc_orig = find_uvc_kworkers()
            cam_pre = check_camera_snapshot()
            try:
                set_process_nice(app_pid, -3, include_threads=True)
                for arm, kw_nice in [("uvc_m20_1", -20), ("uvc_0_1", 0), ("uvc_0_2", 0), ("uvc_m20_2", -20)]:
                    if time_left() < 60:
                        break
                    uvc_now = find_uvc_kworkers()
                    for p, _ in uvc_now:
                        try:
                            os.setpriority(os.PRIO_PROCESS, p, kw_nice)
                        except OSError:
                            pass
                    s0 = snap_telemetry(gklib_pid)
                    run_sampler_arm(job, runtime, slot, arm, cache_dir,
                                    ["--only", "hold", "swipe", "--rounds", "1"],
                                    host_pid, app_pid)
                    s1 = snap_telemetry(gklib_pid)
                    cam_mid = check_camera_snapshot()
                    exp4.append({
                        "arm": arm, "target_kw_nice": kw_nice, "uvc_pids": uvc_now,
                        "cam_snap": cam_mid, "telemetry": diff_telemetry(s0, s1),
                    })
            finally:
                for p, _ in set(uvc_orig + find_uvc_kworkers()):
                    try:
                        os.setpriority(os.PRIO_PROCESS, p, -20)
                    except OSError:
                        pass
                set_process_nice(app_pid, 10, include_threads=True)
            cam_post = check_camera_snapshot()
            report["experiments"]["exp4_uvc_kworker"] = {"cam_pre": cam_pre, "cam_post": cam_post, "arms": exp4}

        # Stop bench_app before I/O & DRM experiments so perf.csv is flushed cleanly and copied to every arm
        log("Stopping bench_app and copying perf.csv to all UI arms...")
        try:
            os.kill(app_pid, signal.SIGTERM)
            for _ in range(15):
                try:
                    os.kill(app_pid, 0)
                    time.sleep(0.2)
                except ProcessLookupError:
                    break
        except ProcessLookupError:
            pass
        perf_csv = runtime / "perf.csv"
        if perf_csv.exists():
            for arm_dir in job.iterdir():
                if arm_dir.is_dir() and (arm_dir / "external.json").exists():
                    shutil.copy2(perf_csv, arm_dir / "perf.csv")

        # ---------------- EXP 5: FLASH I/O SCHEDULER & READAHEAD & FAULT_AROUND ----------------
        if time_left() >= 55:
            log(f"Exp 5 (Flash I/O mmcblk0): time_left={time_left():.0f}s")
            report["experiments"]["exp5_io"] = run_io_bench(job, gklib_pid, orig_snap)

        # ---------------- EXP 6: DRM vblankoffdelay (5000 vs 100 ms) ----------------
        if time_left() >= 30:
            log(f"Exp 6 (DRM vblankoffdelay): time_left={time_left():.0f}s")
            report["experiments"]["exp6_drm_vblank"] = run_drm_vblank_exp(gklib_pid, orig_snap)

    finally:
        log("Final restore of all kernel tunables...")
        restore_tunables(orig_snap)
        for p, _ in find_uvc_kworkers():
            try:
                os.setpriority(os.PRIO_PROCESS, p, -20)
            except OSError:
                pass
        mismatches = verify_tunables(orig_snap)
        report["restore_mismatches"] = mismatches
        (job / "kernel_report.json").write_text(json.dumps(report, indent=2) + "\n")
        if mismatches:
            log(f"ERROR restore mismatches: {mismatches}")
            raise SystemExit(1)
        log("All kernel tunables verified restored to exact original values.")


if __name__ == "__main__":
    main()
