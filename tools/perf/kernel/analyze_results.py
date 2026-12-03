"""Analyze collected kernel_report.json + bench schema-2 traces into summary tables."""
import json
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "bench"))
from summarize import load, scalar_metrics


def arm_metrics(res_dir, arm_name):
    arm_dir = res_dir / arm_name
    if not (arm_dir / "external.json").exists():
        return None
    run, scenarios, warnings = load(arm_dir)
    out = {"warnings": warnings, "scenarios": {}}
    for sc, data in scenarios.items():
        out["scenarios"][sc] = scalar_metrics(data)
    return out


def fmt(v, digits=1):
    if v is None:
        return "—"
    return f"{v:.{digits}f}"


def main():
    res_dir = Path(sys.argv[1])
    rep = json.loads((res_dir / "kernel_report.json").read_text())
    print(f"# Kernel experiment analysis: {res_dir.name}")
    print(f"Slot: {rep['slot']}  gklib_pid={rep['gklib_pid']}  restore_mismatches={rep.get('restore_mismatches')}\n")

    exps = rep["experiments"]

    # Exp 1a: nice on tabs
    if "exp1a_nice_tabs" in exps:
        print("## Exp 1a: CFS nice on Navigation (tabs)")
        print("| Arm | Nice | Tabs settle (ms) | Render wall/CPU (ms) | Full refr wall/CPU (ms) | App CPU% | Sys idle% | gklib CPU% | gklib vol/nonvol /s | MCU srtt/retrans |")
        print("|---|---:|---:|---:|---:|---:|---:|---:|---:|---|")
        for row in exps["exp1a_nice_tabs"]:
            m = arm_metrics(res_dir, row["arm"])
            sc = m["scenarios"].get("tabs", {}) if m else {}
            t = row["telemetry"]
            gk = t["gklib"]
            mcu = t["mcu"]
            print(
                f"| {row['arm']} | {row['actual_nice']} | {fmt(sc.get('settle_ms'))} | "
                f"{fmt(sc.get('render_wall_ms'))}/{fmt(sc.get('render_cpu_ms'))} | "
                f"{fmt(sc.get('full_wall_ms'))}/{fmt(sc.get('full_cpu_ms'))} | "
                f"{fmt(sc.get('app_cpu_pct'))} | {fmt(sc.get('system_idle_pct'))} | "
                f"{gk['cpu_pct']:.2f}% | {gk['vol_s']}/{gk['nonvol_s']} | "
                f"srtt={mcu['srtt']} ret={mcu['retransmit_delta']} stall={mcu['stalled_bytes']} |"
            )
        print()

    # Exp 1b: nice on hold + swipe
    if "exp1b_nice_motion" in exps:
        print("## Exp 1b: CFS nice on Touch & Motion (hold + swipe @ 240 Hz)")
        print("| Arm | Nice | Hold down->FB (ms) | Hold FPS | Hold p95/max (ms) | Swipe FPS | Swipe p95/max (ms) | Sys idle% (hold/swipe) | gklib CPU% | gklib nonvol/s | MCU ret/stall |")
        print("|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---|")
        for row in exps["exp1b_nice_motion"]:
            m = arm_metrics(res_dir, row["arm"])
            h = m["scenarios"].get("hold", {}) if m else {}
            sw = m["scenarios"].get("swipe", {}) if m else {}
            t = row["telemetry"]
            gk = t["gklib"]
            mcu = t["mcu"]
            print(
                f"| {row['arm']} | {row['actual_nice']} | {fmt(h.get('down_ms'))} | {fmt(h.get('motion_fps'))} | "
                f"{fmt(h.get('motion_p95_ms'))}/{fmt(h.get('motion_max_ms'))} | "
                f"{fmt(sw.get('motion_fps'))} | {fmt(sw.get('motion_p95_ms'))}/{fmt(sw.get('motion_max_ms'))} | "
                f"{fmt(h.get('system_idle_pct'))}/{fmt(sw.get('system_idle_pct'))} | "
                f"{gk['cpu_pct']:.2f}% | {gk['nonvol_s']} | {mcu['retransmit_delta']}/{mcu['stalled_bytes']} |"
            )
        print()

    # Exp 2: timerslack
    if "exp2_timerslack" in exps:
        print("## Exp 2: Timer Slack (50000 ns vs 1000 ns)")
        print("### Micro-benchmark: 120 x sleep(10ms) wakeup overshoot")
        print("| Slack (ns) | Min (us) | Median (us) | p95 (us) | Max (us) |")
        print("|---:|---:|---:|---:|---:|")
        for r in exps["exp2_timerslack"]["micro"]:
            print(f"| {r['slack_ns']} | {r['min_us']} | {r['median_us']} | {r['p95_us']} | {r['max_us']} |")
        print("\n### Panel (hold + swipe at nice -3)")
        print("| Arm | Slack (ns) | Hold down->FB | Hold FPS | Hold p95/max | Swipe FPS | Swipe p95/max | Sys idle% | gklib CPU% |")
        print("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
        for row in exps["exp2_timerslack"]["panel"]:
            m = arm_metrics(res_dir, row["arm"])
            h = m["scenarios"].get("hold", {}) if m else {}
            sw = m["scenarios"].get("swipe", {}) if m else {}
            t = row["telemetry"]
            print(
                f"| {row['arm']} | {row['actual_slack_ns']} | {fmt(h.get('down_ms'))} | {fmt(h.get('motion_fps'))} | "
                f"{fmt(h.get('motion_p95_ms'))}/{fmt(h.get('motion_max_ms'))} | {fmt(sw.get('motion_fps'))} | "
                f"{fmt(sw.get('motion_p95_ms'))}/{fmt(sw.get('motion_max_ms'))} | {fmt(h.get('system_idle_pct'))} | {t['gklib']['cpu_pct']:.2f}% |"
            )
        print()

    # Exp 3: VM + OOM
    if "exp3_vm" in exps:
        print("## Exp 3: VM & Memory Reclaim Tuning + oom_score_adj")
        print("OOM check:", json.dumps(exps["exp3_vm"]["oom_check"]))
        print("| Arm | Tuned | Tabs settle | Files settle | MemAvail (KiB) | Zone min/low/high (p) | kcompactd cs/s | kswapd cs/s | refaults | direct_steal | gklib CPU% | MCU ret |")
        print("|---|---|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|")
        for row in exps["exp3_vm"]["arms"]:
            m = arm_metrics(res_dir, row["arm"])
            tb = m["scenarios"].get("tabs", {}) if m else {}
            fl = m["scenarios"].get("files", {}) if m else {}
            t = row["telemetry"]
            z = t["zone_end"]
            kc = t["special"]["kcompactd"]
            ks = t["special"]["kswapd"]
            vm = t["vm_delta"]
            print(
                f"| {row['arm']} | {row['tuned']} | {fmt(tb.get('settle_ms'))} | {fmt(fl.get('settle_ms'))} | "
                f"{t['mem_end'].get('MemAvailable')} | {z.get('min')}/{z.get('low')}/{z.get('high')} | "
                f"{kc['vol_s']}/{kc['nonvol_s']} | {ks['vol_s']}/{ks['nonvol_s']} | "
                f"{vm.get('workingset_refault_file', 0)} | {vm.get('pgsteal_direct', 0)} | "
                f"{t['gklib']['cpu_pct']:.2f}% | {t['mcu']['retransmit_delta']} |"
            )
        print()

    # Exp 4: uvcvideo kworker
    if "exp4_uvc_kworker" in exps:
        print("## Exp 4: kworker/u3:*-uvcvideo nice -20 vs 0 (UI at nice -3)")
        print("Camera pre:", exps["exp4_uvc_kworker"]["cam_pre"], "post:", exps["exp4_uvc_kworker"]["cam_post"])
        print("| Arm | Target kw nice | Actual nices | Hold down->FB | Hold FPS | Hold p95/max | Swipe FPS | Swipe p95/max | uvc CPU% | gklib CPU% | Cam snap |")
        print("|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---|")
        for row in exps["exp4_uvc_kworker"]["arms"]:
            m = arm_metrics(res_dir, row["arm"])
            h = m["scenarios"].get("hold", {}) if m else {}
            sw = m["scenarios"].get("swipe", {}) if m else {}
            t = row["telemetry"]
            uvc = t["special"]["uvcvideo"]
            print(
                f"| {row['arm']} | {row['target_kw_nice']} | {uvc['nices']} | {fmt(h.get('down_ms'))} | "
                f"{fmt(h.get('motion_fps'))} | {fmt(h.get('motion_p95_ms'))}/{fmt(h.get('motion_max_ms'))} | "
                f"{fmt(sw.get('motion_fps'))} | {fmt(sw.get('motion_p95_ms'))}/{fmt(sw.get('motion_max_ms'))} | "
                f"{uvc['cpu_pct']:.2f}% | {t['gklib']['cpu_pct']:.2f}% | {row['cam_snap']} |"
            )
        print()

    # Exp 5: Flash I/O
    if "exp5_io" in exps:
        print("## Exp 5: Flash I/O (mmcblk0 scheduler, read_ahead_kb, iostats, fault_around_bytes)")
        print("| Pass | Label | Seq 512K med/p95 (ms) | Seq MB/s | Rnd 16K med/p95 (ms) | mmap 512K med/max (ms) | Sys idle% | gklib CPU% | MCU ret |")
        print("|---:|---|---:|---:|---:|---:|---:|---:|---:|")
        for r in exps["exp5_io"]:
            t = r["telemetry"]
            print(
                f"| {r['pass']} | {r['label']} | {r['seq_512k_med_ms']}/{r['seq_512k_p95_ms']} | {r['seq_mb_s']} | "
                f"{r['rnd_16k_med_ms']}/{r['rnd_16k_p95_ms']} | {r['mmap_512k_med_ms']}/{r['mmap_512k_p95_ms']} | "
                f"{t['cpu_pct']['idle']} | {t['gklib']['cpu_pct']:.2f}% | {t['mcu']['retransmit_delta']} |"
            )
        print()

    # Exp 6: DRM vblankoffdelay
    if "exp6_drm_vblank" in exps:
        print("## Exp 6: DRM vblankoffdelay (5000 ms vs 100 ms)")
        print("| Label | Delay (ms) | Method | Window (s) | IRQ 37 (VOP) count | IRQ 37 rate (/s) | gklib CPU% |")
        print("|---|---:|---|---:|---:|---:|---:|")
        for r in exps["exp6_drm_vblank"]:
            print(
                f"| {r['label']} | {r['vblankoffdelay_ms']} | {r['method']} | {r['window_s']} | "
                f"{r['vop_irq37_count']} | {r['vop_irq37_rate']} | {r['telemetry']['gklib']['cpu_pct']:.2f}% |"
            )


if __name__ == "__main__":
    main()
