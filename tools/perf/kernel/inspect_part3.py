import glob
import os
import subprocess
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
    print(f"\n==================== {title} ====================", flush=True)


def main():
    sec("PREEMPT KALLSYMS")
    print(run_cmd("grep -E ' (preempt_schedule|__preempt|cond_resched|ksoftirqd|sysctl_sched|cma_release)' /proc/kallsyms | head -n 40"))

    sec("DEVICE TREE CPU OPPs & THERMAL")
    for p in sorted(glob.glob("/proc/device-tree/opp-table*/*") + glob.glob("/proc/device-tree/cpus/cpu@0/*")):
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
            for l in read_text(f"{pid_dir}/status").splitlines():
                if any(k in l for k in ("Threads", "VmRSS", "voluntary")):
                    print(" ", l)
            for td in sorted(glob.glob(f"{pid_dir}/task/[0-9]*")):
                tid = os.path.basename(td)
                ss = read_text(f"{td}/schedstat").strip()
                w = read_text(f"{td}/wchan").strip()
                print(f"  tid={tid} schedstat={ss} wchan={w}")

    for url in (
        "http://127.0.0.1:7125/printer/info",
        "http://127.0.0.1:7125/printer/objects/query?mcu&system_stats&print_stats",
    ):
        try:
            with urllib.request.urlopen(url, timeout=3) as r:
                print(f"GET {url} -> {r.read().decode('utf-8', 'replace')[:900]}")
        except Exception as e:
            print(f"GET {url} -> ERR: {e}")

    sec("NET & BUSYBOX TOOLS & TIMERSLACK & OOM SCORES")
    for p in ("/proc/sys/net/core/netdev_budget", "/proc/sys/net/core/netdev_budget_usecs",
              "/proc/sys/net/core/netdev_max_backlog", "/proc/sys/net/ipv4/tcp_low_latency"):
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
    print("ksoftirqd/0 stat & schedstat:", read_text("/proc/7/stat").strip(), "|", read_text("/proc/7/schedstat").strip())
    for comm_target in ("K3SysUi", "gklib", "moonraker", "mjpg_streamer", "main.py", "gkapi"):
        for pid_dir in glob.glob("/proc/[0-9]*"):
            cmd = read_text(f"{pid_dir}/cmdline").replace("\x00", " ").strip()
            if comm_target in cmd:
                pid = os.path.basename(pid_dir)
                print(f"  OOM {comm_target:14s} pid={pid:5s} score={read_text(f'{pid_dir}/oom_score').strip():4s} adj={read_text(f'{pid_dir}/oom_score_adj').strip():4s} rss={read_text(f'{pid_dir}/statm').split()[1]}p")


if __name__ == "__main__":
    main()
