raise SystemExit("DISABLED: walking /proc/rknpu reads /proc/rknpu/volt, which causes a kernel Oops (NULL dereference in rknpu_volt_show -> regulator_get_voltage).")
import glob
import os
import subprocess
import time
import urllib.request


def read_text(path, default=""):
    try:
        with open(path, "r", errors="replace") as f:
            return f.read()
    except Exception as e:
        return f"<err: {e}>" if default == "__ERR__" else default


def run_cmd(cmd):
    try:
        out = subprocess.check_output(cmd, shell=True, stderr=subprocess.STDOUT, timeout=5)
        return out.decode("utf-8", errors="replace")
    except Exception as e:
        return f"<err: {e}>"


def sec(title):
    print(f"\n==================== {title} ====================")


def main():
    sec("ALL /proc/sys/kernel FILES")
    for p in sorted(glob.glob("/proc/sys/kernel/*")):
        if os.path.isfile(p):
            v = read_text(p, "").strip().replace("\n", " | ")
            print(f"{os.path.basename(p)} = {v[:120]}")

    sec("PREEMPTION, HZ, SYMBOLS (/proc/kallsyms & /proc/timer_list)")
    if os.path.exists("/proc/timer_list"):
        tl1 = read_text("/proc/timer_list")
        j1 = None
        for line in tl1.splitlines()[:25]:
            print("TL:", line)
            if line.startswith("jiffies:"):
                j1 = int(line.split(":")[1].strip())
        t0 = time.monotonic()
        time.sleep(1.0)
        tl2 = read_text("/proc/timer_list")
        t1 = time.monotonic()
        j2 = None
        for line in tl2.splitlines()[:25]:
            if line.startswith("jiffies:"):
                j2 = int(line.split(":")[1].strip())
        if j1 is not None and j2 is not None:
            print(f"Measured HZ from jiffies: {(j2 - j1) / (t1 - t0):.1f} Hz (dj={j2-j1}, dt={t1-t0:.3f}s)")
    else:
        print("/proc/timer_list not present")

    if os.path.exists("/proc/kallsyms"):
        ks = read_text("/proc/kallsyms")
        lines = ks.splitlines()
        print(f"/proc/kallsyms lines: {len(lines)}")
        probes = [
            "preempt_schedule", "preempt_schedule_irq", "_cond_resched", "__cond_resched",
            "might_sleep", "sys_swapon", "zram_", "zsmalloc", "zs_malloc",
            "ksm_", "uclamp", "cgroup_init", "sched_group", "sysctl_sched_latency",
            "sysctl_sched_min_granularity", "sysctl_sched_wakeup_granularity",
            "ksoftirqd", "run_ksoftirqd", "cpufreq_register", "rockchip_cma",
        ]
        for pr in probes:
            hits = [l for l in lines if pr in l][:4]
            print(f"  sym {pr:34s}: {len(hits)} hits -> {[h.split()[-1] for h in hits]}")
    else:
        print("/proc/kallsyms not present")

    sec("/sys/kernel/mm & /sys/kernel/debug")
    for root, dirs, files in os.walk("/sys/kernel/mm"):
        for f in sorted(files):
            p = os.path.join(root, f)
            print(f"{p} = {read_text(p, '<unreadable>').strip()}")
    if os.path.exists("/sys/kernel/debug"):
        print("debugfs top:", sorted(os.listdir("/sys/kernel/debug")))
    if os.path.exists("/sys/kernel/debug/clk/clk_summary"):
        print("--- clk_summary (filtered) ---")
        for line in read_text("/sys/kernel/debug/clk/clk_summary").splitlines():
            lo = line.lower()
            if any(k in lo for k in ("clock", "arm", "cpu", "vop", "dclk", "rga", "ddr", "mmc", "emmc", "sdio", "isp", "npu", "vepu", "aclk_bus", "hclk", "pclk", "usb")):
                print(" ", line)

    sec("ZONEINFO & ROCKCHIP CMA / DMABUF / RGA / NPU")
    print("--- /proc/zoneinfo ---")
    print(read_text("/proc/zoneinfo"))
    for d in ("/proc/rk_cma", "/proc/rk_dma_heap", "/proc/rk_dmabuf", "/proc/rk_memblock", "/proc/rkrga", "/proc/rknpu"):
        if os.path.isdir(d):
            for fn in sorted(os.listdir(d)):
                if fn in ("alloc_bitmap", "dump_image"):
                    continue
                p = os.path.join(d, fn)
                if os.path.isfile(p):
                    txt = read_text(p, "<unreadable>").strip()
                    print(f"--- {p} ---\n{txt[:600]}")

    sec("DEVICE TREE CPU OPPs & THERMAL")
    for p in sorted(glob.glob("/proc/device-tree/opp-table*/*")):
        if os.path.isdir(p):
            hz_p = p + "/opp-hz"
            uv_p = p + "/opp-microvolt"
            hz = None
            uv = None
            if os.path.exists(hz_p):
                with open(hz_p, "rb") as f:
                    hz = int.from_bytes(f.read(), "big")
            if os.path.exists(uv_p):
                with open(uv_p, "rb") as f:
                    b = f.read()
                    uv = [int.from_bytes(b[i:i+4], "big") for i in range(0, len(b), 4)]
            print(f"  {p}: opp-hz={hz} opp-uV={uv}")
    print("thermal_zone0/temp err:", read_text("/sys/class/thermal/thermal_zone0/temp", "__ERR__"))
    print("thermal_zone0 files:", os.listdir("/sys/class/thermal/thermal_zone0") if os.path.isdir("/sys/class/thermal/thermal_zone0") else "none")
    for p in sorted(glob.glob("/sys/class/thermal/thermal_zone0/*")):
        if os.path.isfile(p):
            print(f"  {os.path.basename(p)} = {read_text(p, '__ERR__').strip()}")

    sec("GKLIB SCHED & MOONRAKER MCU STATS")
    for pid_dir in sorted(glob.glob("/proc/[0-9]*")):
        comm = read_text(f"{pid_dir}/comm").strip()
        if comm == "gklib":
            pid = os.path.basename(pid_dir)
            print(f"gklib PID={pid}")
            print("schedstat:", read_text(f"{pid_dir}/schedstat").strip())
            print("sched:", read_text(f"{pid_dir}/sched")[:800])
            print("status (oom/vol/nonvol):")
            for l in read_text(f"{pid_dir}/status").splitlines():
                if any(k in l for k in ("Threads", "VmRSS", "voluntary", "Cpus_allowed")):
                    print(" ", l)
            for td in sorted(glob.glob(f"{pid_dir}/task/[0-9]*")):
                tid = os.path.basename(td)
                ss = read_text(f"{td}/schedstat").strip()
                st = read_text(f"{td}/stat").split()
                w = read_text(f"{td}/wchan").strip()
                print(f"  tid={tid} schedstat={ss} wchan={w}")

    for url in (
        "http://127.0.0.1:7125/printer/info",
        "http://127.0.0.1:7125/printer/objects/list",
        "http://127.0.0.1:7125/printer/objects/query?mcu&system_stats&print_stats",
    ):
        try:
            with urllib.request.urlopen(url, timeout=3) as r:
                print(f"GET {url} -> {r.read().decode('utf-8', 'replace')[:600]}")
        except Exception as e:
            print(f"GET {url} -> ERR: {e}")

    sec("NET & BUSYBOX TOOLS & TIMERSLACK TEST")
    for p in ("/proc/sys/net/core/netdev_budget", "/proc/sys/net/core/netdev_budget_usecs",
              "/proc/sys/net/core/netdev_max_backlog", "/proc/sys/net/ipv4/tcp_low_latency",
              "/proc/sys/net/ipv4/tcp_nodelay"):
        if os.path.exists(p):
            print(f"{p} = {read_text(p).strip()}")
    print("tools:", run_cmd("for c in chrt ionice renice nice taskset sysctl iw ethtool v4l2-ctl swapon mkswap; do echo -n \"$c:\"; which $c 2>/dev/null || echo MISSING; done").strip())
    print("self timerslack before:", read_text("/proc/self/timerslack_ns").strip())
    try:
        with open("/proc/self/timerslack_ns", "w") as f:
            f.write("1000\n")
        print("self timerslack after write 1000:", read_text("/proc/self/timerslack_ns").strip())
    except Exception as e:
        print("self timerslack write err:", e)
    print("/proc/slabinfo exists:", os.path.exists("/proc/slabinfo"))
    print("/proc/sys/fs/inotify:", [os.path.basename(p) + "=" + read_text(p).strip() for p in sorted(glob.glob("/proc/sys/fs/inotify/*"))])
    print("ksoftirqd/0 stat & sched:", read_text("/proc/7/stat").strip(), read_text("/proc/7/schedstat").strip())
    print("K3SysUi oom_score / oom_score_adj:", read_text("/proc/923/oom_score").strip(), read_text("/proc/923/oom_score_adj").strip())
    for comm_target in ("gklib", "moonraker", "mjpg_streamer", "main.py"):
        for pid_dir in glob.glob("/proc/[0-9]*"):
            cmd = read_text(f"{pid_dir}/cmdline").replace("\x00", " ").strip()
            if comm_target in cmd:
                pid = os.path.basename(pid_dir)
                print(f"  OOM {comm_target:14s} pid={pid:5s} score={read_text(f'{pid_dir}/oom_score').strip():4s} adj={read_text(f'{pid_dir}/oom_score_adj').strip():4s}")


if __name__ == "__main__":
    main()
