import glob
import gzip
import os
import subprocess
import sys
import time


def read_text(path, default=""):
    try:
        with open(path, "r", errors="replace") as f:
            return f.read()
    except Exception as e:
        return default


def run_cmd(cmd):
    try:
        out = subprocess.check_output(cmd, shell=True, stderr=subprocess.STDOUT, timeout=5)
        return out.decode("utf-8", errors="replace")
    except Exception as e:
        return f"<err: {e}>"


def section(title):
    print(f"\n==================== {title} ====================")


def parse_stat_line(txt):
    # pid (comm) state ppid ...
    lp = txt.find("(")
    rp = txt.rfind(")")
    if lp < 0 or rp < 0:
        return None
    pid = int(txt[:lp].strip())
    comm = txt[lp + 1 : rp]
    fields = txt[rp + 2 :].split()
    # fields[0] = state (field 3), [1]=ppid (4), ..., [11]=utime (14), [12]=stime (15),
    # [15]=priority (18), [16]=nice (19), [37]=rt_priority (40), [38]=policy (41)
    if len(fields) < 39:
        return None
    return {
        "pid": pid,
        "comm": comm,
        "state": fields[0],
        "ppid": int(fields[1]),
        "utime": int(fields[11]),
        "stime": int(fields[12]),
        "prio": int(fields[15]),
        "nice": int(fields[16]),
        "rt_prio": int(fields[37]),
        "policy": int(fields[38]),
    }


def snapshot_tasks():
    tasks = {}
    for pid_dir in glob.glob("/proc/[0-9]*"):
        pid_s = os.path.basename(pid_dir)
        if not pid_s.isdigit():
            continue
        pid = int(pid_s)
        cmdline = read_text(f"{pid_dir}/cmdline").replace("\x00", " ").strip()
        for tid_dir in glob.glob(f"{pid_dir}/task/[0-9]*"):
            tid_s = os.path.basename(tid_dir)
            if not tid_s.isdigit():
                continue
            tid = int(tid_s)
            st = read_text(f"{tid_dir}/stat")
            info = parse_stat_line(st)
            if not info:
                continue
            info["tgid"] = pid
            info["tid"] = tid
            info["cmdline"] = cmdline
            tasks[tid] = info
    return tasks


def parse_proc_stat_cpu():
    txt = read_text("/proc/stat")
    res = {}
    for line in txt.splitlines():
        parts = line.split()
        if not parts:
            continue
        if parts[0] == "cpu":
            res["cpu"] = [int(x) for x in parts[1:]]
        elif parts[0] in ("ctxt", "intr", "processes", "procs_running", "procs_blocked"):
            res[parts[0]] = int(parts[1])
    return res


def parse_interrupts():
    txt = read_text("/proc/interrupts")
    res = {}
    for line in txt.splitlines():
        if ":" not in line:
            continue
        irq, rest = line.split(":", 1)
        irq = irq.strip()
        parts = rest.split()
        if not parts or not parts[0].isdigit():
            continue
        cnt = int(parts[0])
        desc = " ".join(parts[1:])
        res[irq] = (cnt, desc)
    return res


def parse_softirqs():
    txt = read_text("/proc/softirqs")
    res = {}
    for line in txt.splitlines():
        if ":" not in line:
            continue
        name, rest = line.split(":", 1)
        parts = rest.split()
        if parts and parts[0].isdigit():
            res[name.strip()] = int(parts[0])
    return res


def parse_vmstat():
    res = {}
    for line in read_text("/proc/vmstat").splitlines():
        parts = line.split()
        if len(parts) == 2 and parts[1].isdigit():
            res[parts[0]] = int(parts[1])
    return res


def main():
    clk_tck = os.sysconf("SC_CLK_TCK")
    section("BASIC SYSTEM")
    print("uname:", " ".join(os.uname()))
    print("CLK_TCK:", clk_tck)
    print("/proc/version:", read_text("/proc/version").strip())
    print("/proc/cmdline:", read_text("/proc/cmdline").strip())
    print("/proc/uptime:", read_text("/proc/uptime").strip())
    print("/proc/loadavg:", read_text("/proc/loadavg").strip())
    print("/proc/cpuinfo:\n" + read_text("/proc/cpuinfo").strip())

    # Take t0 snapshot before sleeping 8 seconds
    t0 = time.monotonic()
    stat0 = parse_proc_stat_cpu()
    irq0 = parse_interrupts()
    sirq0 = parse_softirqs()
    vm0 = parse_vmstat()
    tasks0 = snapshot_tasks()

    section("KERNEL CONFIG")
    cfg_text = ""
    if os.path.exists("/proc/config.gz"):
        with gzip.open("/proc/config.gz", "rt", errors="replace") as gz:
            cfg_text = gz.read()
        print(f"/proc/config.gz present: {len(cfg_text.splitlines())} lines")
        keys = [
            "CONFIG_PREEMPT", "CONFIG_HZ", "CONFIG_NO_HZ", "CONFIG_HIGH_RES_TIMERS",
            "CONFIG_CGROUP", "CONFIG_UCLAMP", "CONFIG_FAIR_GROUP_SCHED", "CONFIG_RT_GROUP_SCHED",
            "CONFIG_CFS_BANDWIDTH", "CONFIG_MEMCG", "CONFIG_BLK_CGROUP",
            "CONFIG_ZRAM", "CONFIG_ZSMALLOC", "CONFIG_SWAP", "CONFIG_ZSWAP", "CONFIG_FRONTSWAP",
            "CONFIG_CMA", "CONFIG_DMA_CMA", "CONFIG_KSM", "CONFIG_COMPACTION",
            "CONFIG_TRANSPARENT_HUGEPAGE", "CONFIG_CLEANCACHE",
            "CONFIG_CPU_FREQ", "CONFIG_CPU_IDLE", "CONFIG_THERMAL", "CONFIG_DEVFREQ",
            "CONFIG_MQ_IOSCHED", "CONFIG_IOSCHED", "CONFIG_BFQ", "CONFIG_BLK_WBT",
            "CONFIG_DRM", "CONFIG_ROCKCHIP", "CONFIG_RGA", "CONFIG_CRYPTO_LZ4", "CONFIG_LZ4",
            "CONFIG_ZSTD", "CONFIG_LZO", "CONFIG_SCHED", "CONFIG_TIMER", "CONFIG_DEBUG_FS",
            "CONFIG_STACKTRACE", "CONFIG_SCHEDSTATS", "CONFIG_PSI", "CONFIG_TASK_DELAY_ACCT",
            "CONFIG_USB_VIDEO", "CONFIG_RTL", "CONFIG_8723", "CONFIG_CFG80211",
            "CONFIG_ARCH_RV1106", "CONFIG_SMP", "CONFIG_NR_CPUS", "CONFIG_ARM_THUMB",
            "CONFIG_NEON", "CONFIG_KERNEL_MODE_NEON",
        ]
        for line in cfg_text.splitlines():
            if any(line.startswith(k) or line.startswith("# " + k) for k in keys):
                print(line)
    else:
        print("/proc/config.gz NOT present")
        for p in ("/boot/config*", "/proc/config*", "/lib/modules/*/build/.config"):
            ms = glob.glob(p)
            if ms:
                print("Found config:", ms)

    section("SCHEDULER SYSCTLS (/proc/sys/kernel/sched_*)")
    for p in sorted(glob.glob("/proc/sys/kernel/*")):
        bn = os.path.basename(p)
        if any(x in bn for x in ("sched", "timer", "printk", "hung", "watchdog", "preempt", "rt_", "rr_", "threads", "pid_max", "panic")):
            if os.path.isfile(p):
                print(f"{bn} = {read_text(p).strip()}")
    if os.path.exists("/sys/kernel/debug/sched_features"):
        print("sched_features =", read_text("/sys/kernel/debug/sched_features").strip())
    else:
        print("debugfs sched_features not present")

    section("CGROUPS & FILESYSTEMS")
    print("--- /proc/cgroups ---")
    print(read_text("/proc/cgroups").strip())
    print("--- /proc/filesystems ---")
    print(read_text("/proc/filesystems").strip())
    print("--- /sys/fs/cgroup ---")
    if os.path.exists("/sys/fs/cgroup"):
        for root, dirs, files in os.walk("/sys/fs/cgroup"):
            depth = root.count("/") - 3
            if depth <= 2:
                print(root, "dirs:", dirs[:10], "files:", files[:15])
    else:
        print("/sys/fs/cgroup does not exist")

    section("MOUNTS & TMPFS & DISK USAGE")
    print("--- /proc/mounts ---")
    print(read_text("/proc/mounts").strip())
    print("--- statvfs per mount ---")
    seen = set()
    for line in read_text("/proc/mounts").splitlines():
        parts = line.split()
        if len(parts) < 3:
            continue
        dev, mnt, fstype = parts[0], parts[1], parts[2]
        if mnt in seen:
            continue
        seen.add(mnt)
        try:
            st = os.statvfs(mnt)
            tot = st.f_blocks * st.f_frsize
            free = st.f_bfree * st.f_frsize
            avail = st.f_bavail * st.f_frsize
            used = tot - free
            if tot > 0 or fstype == "tmpfs":
                print(f"{mnt:30s} {fstype:10s} total={tot/1048576:6.1f}M used={used/1048576:6.1f}M avail={avail/1048576:6.1f}M ({dev})")
        except Exception:
            pass

    section("VM SYSCTLS & MEMORY")
    for p in sorted(glob.glob("/proc/sys/vm/*")):
        if os.path.isfile(p):
            print(f"{os.path.basename(p)} = {read_text(p).strip()}")
    print("--- /proc/meminfo ---")
    print(read_text("/proc/meminfo").strip())
    print("--- /proc/swaps ---")
    print(read_text("/proc/swaps").strip())
    print("--- /proc/buddyinfo ---")
    print(read_text("/proc/buddyinfo").strip())
    print("--- /proc/pressure/* (PSI) ---")
    for p in sorted(glob.glob("/proc/pressure/*")):
        print(p, read_text(p).strip())
    print("--- /sys/block/zram* ---")
    print(glob.glob("/sys/block/zram*"))
    print("--- /lib/modules & zram search ---")
    print(run_cmd("find /lib/modules /oem /usr/lib/modules -maxdepth 4 -name '*zram*' -o -name '*.ko' 2>/dev/null | head -n 60"))
    print("--- reserved-memory in device-tree ---")
    for p in sorted(glob.glob("/proc/device-tree/reserved-memory/*")):
        if os.path.isdir(p):
            reg = p + "/reg"
            size_p = p + "/size"
            s = ""
            if os.path.exists(reg):
                with open(reg, "rb") as f:
                    b = f.read()
                vals = [int.from_bytes(b[i:i+4], "big") for i in range(0, len(b), 4)]
                s += f" reg={[hex(v) for v in vals]}"
            if os.path.exists(size_p):
                with open(size_p, "rb") as f:
                    b = f.read()
                vals = [int.from_bytes(b[i:i+4], "big") for i in range(0, len(b), 4)]
                s += f" size={[hex(v) for v in vals]}"
            compat = read_text(p + "/compatible").replace("\x00", ",")
            reus = os.path.exists(p + "/reusable")
            print(f"{os.path.basename(p)}: compat={compat!r} reusable={reus}{s}")

    section("FLASH / BLOCK / MTD / IO SCHEDULER")
    print("--- /proc/partitions ---")
    print(read_text("/proc/partitions").strip())
    print("--- /proc/mtd ---")
    print(read_text("/proc/mtd").strip())
    for blk in sorted(glob.glob("/sys/block/*")):
        bn = os.path.basename(blk)
        q = f"{blk}/queue"
        if os.path.isdir(q):
            items = {}
            for k in ("scheduler", "read_ahead_kb", "nr_requests", "rotational", "rq_affinity", "nomerges", "iostats", "max_sectors_kb", "wbt_lat_usec"):
                if os.path.exists(f"{q}/{k}"):
                    items[k] = read_text(f"{q}/{k}").strip()
            sz = read_text(f"{blk}/size").strip()
            print(f"{bn} (sectors={sz}): {items}")

    section("CPU / THERMAL / DEVFREQ / CLOCKS")
    for p in sorted(glob.glob("/sys/devices/system/cpu/cpu0/*")):
        if os.path.isdir(p):
            print("cpu0 dir:", p, os.listdir(p)[:20])
    for p in sorted(glob.glob("/sys/devices/system/cpu/cpufreq/*/*")):
        print(p, "=", read_text(p).strip())
    for p in sorted(glob.glob("/sys/class/thermal/thermal_zone*")):
        t = read_text(p + "/type").strip()
        temp = read_text(p + "/temp").strip()
        print(f"{os.path.basename(p)}: type={t} temp={temp}")
    for p in sorted(glob.glob("/sys/class/devfreq/*")):
        print("devfreq:", p, os.listdir(p))

    section("MODULES & DRIVER PARAMS (DRM/VOP/RGA/CAMERA/WIFI)")
    print("--- /proc/modules ---")
    print(read_text("/proc/modules").strip())
    print("--- /sys/class/drm ---")
    for p in sorted(glob.glob("/sys/class/drm/*")):
        bn = os.path.basename(p)
        extra = ""
        for sub in ("status", "modes", "enabled", "dpms"):
            if os.path.exists(f"{p}/{sub}"):
                extra += f" {sub}={read_text(f'{p}/{sub}').strip()!r}"
        print(f"{bn}:{extra}")
    print("--- /sys/module/*/parameters ---")
    for mod in sorted(glob.glob("/sys/module/*")):
        pdir = f"{mod}/parameters"
        if os.path.isdir(pdir):
            mname = os.path.basename(mod)
            if any(x in mname for x in ("drm", "rockchip", "rga", "rockit", "rkisp", "rkcif", "rknpu", "mpp", "dvbm", "uvc", "xhci", "usb", "dwc", "8723", "rtl", "cfg80211", "mmc", "mtd", "ubi", "zram", "printk", "workqueue", "rcu")):
                params = {}
                for pf in sorted(glob.glob(f"{pdir}/*")):
                    params[os.path.basename(pf)] = read_text(pf, "<unreadable>").strip()
                if params:
                    print(f"{mname}: {params}")
    print("--- /sys/kernel/debug/dri ---")
    if os.path.exists("/sys/kernel/debug/dri"):
        print(run_cmd("ls -la /sys/kernel/debug/dri /sys/kernel/debug/dri/0 2>/dev/null"))
        for f in ("state", "summary", "framebuffer", "clients"):
            p = f"/sys/kernel/debug/dri/0/{f}"
            if os.path.exists(p):
                print(f"--- {p} ---\n" + read_text(p)[:1500])
    print("--- /proc/rga* /proc/rk* /proc/vcodec* /proc/mpi* ---")
    for pat in ("/proc/rga*", "/proc/rk*", "/proc/vcodec*", "/proc/mpi*", "/proc/mpp*", "/proc/net/rtl*"):
        for p in sorted(glob.glob(pat)):
            if os.path.isdir(p):
                print("DIR:", p, os.listdir(p)[:25])
            else:
                print(f"FILE {p}:", read_text(p)[:500].strip())
    print("--- Wi-Fi info ---")
    print("iw power_save:", run_cmd("iw dev wlan0 get power_save 2>&1").strip())
    print("iw link:", run_cmd("iw dev wlan0 link 2>&1").strip())
    print("iwconfig:", run_cmd("iwconfig wlan0 2>&1").strip())
    for p in sorted(glob.glob("/proc/net/rtl*/wlan0/*")):
        bn = os.path.basename(p)
        if any(k in bn for k in ("lps", "ips", "ps", "power", "rx", "tx", "trx", "rate", "chan", "stats")):
            print(f"{p}: {read_text(p)[:200].strip()}")

    section("USB DEVICES & CAMERA")
    for p in sorted(glob.glob("/sys/bus/usb/devices/*")):
        prod = read_text(p + "/product").strip()
        if prod:
            speed = read_text(p + "/speed").strip()
            vid = read_text(p + "/idVendor").strip()
            pid_u = read_text(p + "/idProduct").strip()
            pwr = read_text(p + "/power/control").strip()
            print(f"{os.path.basename(p)}: {vid}:{pid_u} speed={speed}Mbps power={pwr} product={prod}")

    # Wait until at least 8 seconds have elapsed since t0
    elapsed = time.monotonic() - t0
    if elapsed < 8.0:
        time.sleep(8.0 - elapsed)

    t1 = time.monotonic()
    dt = t1 - t0
    stat1 = parse_proc_stat_cpu()
    irq1 = parse_interrupts()
    sirq1 = parse_softirqs()
    vm1 = parse_vmstat()
    tasks1 = snapshot_tasks()

    section(f"SAMPLED RATES OVER {dt:.2f}s")
    c0, c1 = stat0["cpu"], stat1["cpu"]
    cd = [b - a for a, b in zip(c0, c1)]
    ctot = sum(cd) or 1
    labels = ["user", "nice", "sys", "idle", "iowait", "irq", "softirq", "steal"]
    print("CPU%:", ", ".join(f"{l}={100.0*d/ctot:.1f}%" for l, d in zip(labels, cd)))
    print(f"ctxt/s={(stat1['ctxt']-stat0['ctxt'])/dt:.1f}, intr/s={(stat1['intr']-stat0['intr'])/dt:.1f}, forks/s={(stat1['processes']-stat0['processes'])/dt:.2f}")
    print(f"procs_running={stat1.get('procs_running')}, procs_blocked={stat1.get('procs_blocked')}")

    print("\n--- IRQ RATES (>0.5/s) ---")
    irq_rows = []
    for irq, (cnt1, desc) in irq1.items():
        cnt0 = irq0.get(irq, (cnt1, desc))[0]
        rate = (cnt1 - cnt0) / dt
        if rate >= 0.5 or cnt1 > 1000:
            irq_rows.append((rate, cnt1, irq, desc))
    for rate, cnt1, irq, desc in sorted(irq_rows, reverse=True):
        print(f"  IRQ {irq:5s}: {rate:8.1f}/s  (total={cnt1:10d})  {desc}")

    print("\n--- SOFTIRQ RATES ---")
    for name, cnt1 in sirq1.items():
        cnt0 = sirq0.get(name, cnt1)
        rate = (cnt1 - cnt0) / dt
        print(f"  {name:12s}: {rate:8.1f}/s  (total={cnt1:10d})")

    print("\n--- VMSTAT DELTAS (interesting) ---")
    for k in ("pgpgin", "pgpgout", "pgfault", "pgmajfault", "pgalloc_normal", "pgfree", "pgsteal_kswapd", "pgsteal_direct", "pgscan_kswapd", "pgscan_direct", "allocstall_normal", "compact_stall", "workingset_refault_file", "workingset_activate_file"):
        if k in vm1:
            d = vm1[k] - vm0.get(k, 0)
            print(f"  {k:26s}: {d/dt:8.1f}/s  (total={vm1[k]})")

    section("D-STATE TASKS (UNINTERRUPTIBLE SLEEP)")
    d_tasks = [info for info in tasks1.values() if info["state"] == "D"]
    print(f"Count: {len(d_tasks)}")
    for info in sorted(d_tasks, key=lambda x: (x["tgid"], x["tid"])):
        tid = info["tid"]
        tgid = info["tgid"]
        wchan = read_text(f"/proc/{tgid}/task/{tid}/wchan").strip()
        stack = read_text(f"/proc/{tgid}/task/{tid}/stack").strip().replace("\n", " | ")
        t0_i = tasks0.get(tid)
        cpu_pct = 0.0
        if t0_i:
            ticks = (info["utime"] + info["stime"]) - (t0_i["utime"] + t0_i["stime"])
            cpu_pct = 100.0 * ticks / (clk_tck * dt)
        print(f"  tgid={tgid:5d} tid={tid:5d} comm={info['comm']:20s} nice={info['nice']:3d} pol={info['policy']} rt={info['rt_prio']:2d} cpu={cpu_pct:4.1f}% wchan={wchan}")
        if stack:
            print(f"    stack: {stack[:300]}")

    section("ALL NEGATIVE-NICE OR RT THREADS")
    pol_names = {0: "OTHER", 1: "FIFO", 2: "RR", 3: "BATCH", 5: "IDLE"}
    hi_tasks = [i for i in tasks1.values() if i["nice"] < 0 or i["policy"] != 0]
    for info in sorted(hi_tasks, key=lambda x: (x["policy"] == 0, -x["rt_prio"], x["nice"], x["tgid"], x["tid"])):
        tid = info["tid"]
        tgid = info["tgid"]
        t0_i = tasks0.get(tid)
        cpu_pct = 0.0
        if t0_i:
            ticks = (info["utime"] + info["stime"]) - (t0_i["utime"] + t0_i["stime"])
            cpu_pct = 100.0 * ticks / (clk_tck * dt)
        wchan = read_text(f"/proc/{tgid}/task/{tid}/wchan").strip()
        pstr = pol_names.get(info["policy"], str(info["policy"]))
        print(f"  tgid={tgid:5d} tid={tid:5d} st={info['state']} {pstr:5s} rt={info['rt_prio']:2d} ni={info['nice']:3d} cpu={cpu_pct:5.2f}% comm={info['comm']:22s} wchan={wchan}")

    section("TOP CPU THREADS OVER SAMPLE WINDOW")
    cpu_rows = []
    for tid, info in tasks1.items():
        t0_i = tasks0.get(tid)
        if not t0_i:
            continue
        dticks = (info["utime"] + info["stime"]) - (t0_i["utime"] + t0_i["stime"])
        if dticks > 0:
            cpu_pct = 100.0 * dticks / (clk_tck * dt)
            cpu_rows.append((cpu_pct, info))
    for cpu_pct, info in sorted(cpu_rows, key=lambda x: -x[0])[:30]:
        pstr = pol_names.get(info["policy"], str(info["policy"]))
        print(f"  {cpu_pct:5.2f}%  tgid={info['tgid']:5d} tid={info['tid']:5d} {pstr:5s} rt={info['rt_prio']:2d} ni={info['nice']:3d} comm={info['comm']:22s} cmd={info['cmdline'][:50]}")

    section("TIMERSLACK & SCHED DETAILS FOR KEY PROCESSES")
    for info in sorted(tasks1.values(), key=lambda x: x["tgid"]):
        if info["tid"] != info["tgid"]:
            continue
        cmd = info["cmdline"]
        if any(k in cmd or k in info["comm"] for k in ("gklib", "main.py", "moonraker", "mjpg_streamer", "K3SysUi", "gkapi", "ksoftirqd")):
            pid = info["tgid"]
            tslack = read_text(f"/proc/{pid}/timerslack_ns").strip()
            oom = read_text(f"/proc/{pid}/oom_score_adj").strip()
            sched = read_text(f"/proc/{pid}/sched")
            sched_lines = [l.strip() for l in sched.splitlines()[:12]]
            print(f"PID {pid} ({info['comm']}) ni={info['nice']} timerslack_ns={tslack} oom_score_adj={oom} cmd={cmd[:60]}")
            for sl in sched_lines:
                if any(k in sl for k in ("nr_switches", "nr_voluntary", "nr_involuntary", "se.sum_exec_runtime", "se.statistics.wait_sum", "se.statistics.wait_max", "se.statistics.iowait_sum")):
                    print("   ", sl)

    section("DMESG HIGHLIGHTS")
    dmesg = run_cmd("dmesg 2>/dev/null")
    print(f"dmesg lines: {len(dmesg.splitlines())}")
    for line in dmesg.splitlines():
        lo = line.lower()
        if any(k in lo for k in ("linux version", "memory:", "cma", "preempt", "hz", "vop", "drm", "rga", "rockit", "8723", "uvc", "xhci", "cpufreq", "clocksource", "sched_clock", "oom", "killed process", "mtd", "ubi", "mmc")):
            print(" ", line[:160])

    section("SLABINFO TOP 20")
    slab = read_text("/proc/slabinfo").splitlines()
    slab_rows = []
    for line in slab[2:]:
        p = line.split()
        if len(p) >= 4 and p[2].isdigit() and p[3].isdigit():
            bytes_used = int(p[2]) * int(p[3])
            slab_rows.append((bytes_used, p[0], int(p[1]), int(p[2]), int(p[3])))
    for b, name, act, num, sz in sorted(slab_rows, reverse=True)[:20]:
        print(f"  {b/1024:8.1f} KiB  {name:28s} active={act} num={num} objsize={sz}")


if __name__ == "__main__":
    main()
