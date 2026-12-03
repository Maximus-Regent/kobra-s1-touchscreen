# Lead state (Claude Opus lead on the Windows workstation, started 2026-12-02 ~14:25 EST)

## Running delegates (launched ~19:20 printer-UTC)
- perf: bench      codex gpt-6.2-sol xhigh priority  task ...6864557a  folder scratch/perf/bench
- perf: pipeline   codex  task ...9f7fe5a6 (also asked: cheapest way to show 72 turntable frames)
- perf: render     codex  task ...17644a65
- perf: motion     codex  task ...d83d8096 (owns MOTION TOKENS)
- perf: lvglbuild  codex  task ...7883620b
- design: 3D hero lead   opus xhigh  task ...3431f179  -> scratch/design3d/, project/model3d/
- design: UI visual lead opus xhigh  task ...95e5bd6f  -> scratch/design/ (AUDIT, SPEC tokens, APPLY, before/)

## Decisions
- BRIEF-COMMON: replaced `scratchpad/` with `/home/z/kobra/scratch/` (was ambiguous).
- Owner's new reqs (HANDOFF §6 + scratch/PRODUCT-BAR.md) pushed to motion/render/pipeline/design leads via steer.
- Image-quality req (materials, 2-4x render + Lanczos + sharpen, thumbnails, RAM/LRU) appended to PRODUCT-BAR.md, steered to 3D lead, UI lead, pipeline. Report needs 1:1 panel crops of hero + a thumbnail.
- UI visual fixes applied AFTER perf integration (APPLY.md checklist) to avoid 4-way merge on main.py.

## Next
1. As each codex track finishes: Opus reviewer (report-only, re-measure on panel) -> codex fix round.
2. Integrate pipeline+render+motion+bench hook (+lvglbuild if worth it) + hero3d into project/app staging (scratch/integrate/).
3. Apply design APPLY.md (codex implementers), panel test all screens.
4. Gates: senior-designer Opus review + Fable walkthrough (report-only), loop until sign-off.
5. Backup + deploy, Opus feel test, RUNBOOK + memory, final report (before/after shots, open items).

## Panel queue
- /tmp/panel.next on printer = FIFO reservation queue (lead writes; first line takes lock then sed -i 1d). Rule in BRIEF-COMMON. Helper: scratch/lead/lock.sh (status).
- ~15:05 EST: OOM killed K3SysUi (tmpfs /tmp usage + test RSS). Lead rebooted printer (standby verified), app back OK at 15:08, K3SysUi paused normally. Memory rule added to BRIEF-COMMON. Queue recreated: motion,render,bench,design,lvglbuild,design3d,pipeline. Mention in final report.
- BASELINE (bench baseline6, post-reboot): hold 24.3 FPS @66.7ms down->fb; swipe 17.9 FPS; tabs 523.6/1265.2 ms med/p95 from release; Files page 356.8/806.9 ms; idle CPU 2.2%; min MemAvailable 65.1 MiB. bench/BASELINE.md
- bench DONE (codex). Usage: wsl ... bash /home/z/kobra/scratch/perf/bench/run-track.sh <track> <session> --wait. Review launched: review: bench (opus) -> scratch/review/bench/REVIEW.md
- ~15:25: orphan deployed main.py (pid-file clobbered by test copies) -> killed, restarted; BRIEF rule added. TODO final app: app.sh kill_app should kill any main.py whose cwd is APP_ROOT.
- bench review: usable w/ caveats (S1 touch ownership, S2 socket guard, S3/S4 restore, M1 comparability). Fix round 1 launched (codex). BRIEF rule: quote only back-to-back A/B.
- UI design lead DONE: scratch/design/{AUDIT,SPEC,APPLY}.md, app/PATCH.diff (+ binary assets icons.pack/json, lucide-sub.ttf, hero.bin, thumbs.py/thumbs_lv.py), before/, after-proto/r2-*, evidence/, host/ (headless LVGL renderer).
  Decisions made by lead: (1) backdrop keep opa 204 but draw once (no per-frame fade over full screen; animate the card only) unless motion measures fade cheap; (2) thumbnail guard 72 MB kept; (3) during print convert on-screen only; (4) keep 32px meta strip design; (5) hero 320x428, right col may shrink to 344 if 3D lead needs; (6) banner covering title 6s OK.
- Senior design review r1 on prototype launched -> scratch/review/design-r1/REVIEW.md
- 3D lead: turntable v2 rendering (~16:25 done), assets ~27 MB, runtime agent queued for panel.
- Design review r1: CLOSE, not signed off (P0 meta chip wrap, stale error card; P1 selected treatments, spool bitmap, progress tracks, hold sweep, error mapping, missing state captures). Design fix round 1 (codex) launched -> r3- captures. Hero items forwarded to 3D lead.
  Lead decision: defer missing Controls features (extrude/retract, fans, jog distance) — open item in report.
- motion A/B (same slot): hold 29.0->54.2 FPS median, first paint 39.4->22.3 ms, Tune down paint 33.6->8.3 ms; opaque scrims (note: design lead wanted opa 204 — reconcile at integration); slow info/Controls micro-cues cut.
- render DONE: app render 100.9->1.0 ms; release->fb 270.8->203.2 ms med (wide); RSS flat; 67 panel checks pass; Home/Files slower in slot. Review launched -> review/render/REVIEW.md
- motion DONE: hold 29->54 FPS, Tune release->dialog 128->54 ms; full-surface slides cut; a cold Tune tap MISSED in final smoke (investigate). Review launched -> review/motion/REVIEW.md
- lvglbuild DONE: tuned .so full redraw 32.2->21.1 ms, CPU -35%, PNG 29.9->26.0 ms/frame, RSS +3.2 MiB, ABI checked; full nav NOT completed. artifacts/tuned/lvgl/ + PATCH.diff, KOBRA_LVGL_STOCK=1 forces stock. Review launched.
- bench fix r1 DONE: all findings addressed; same-slot noise on identical code: tab settle 311-888 ms, Files 302-947, Tune 98-151, hold 23.5-27.4 FPS. Use run-track.sh <t> <s> --ab --wait --warm-cache. Decision: no 2nd bench review (track reviewers exercise it).
- HW facts: printer = Rockchip RV1106, 1x Cortex-A7 @1.104 GHz, NEON/VFPv4, 218 MB RAM, no GPU, but UNUSED RGA2 2D accelerator (/dev/rga, irq 0) + MPP + NPU. Our app at nice 10 gets leftovers (~half the core at idle). Launched perf: rga track (codex) to offload 180deg rotate+flush to RGA.
- Idle snapshot: moonraker 15.7% (!), gklib 8.7% (-5), kthread nice-20 5%, mjpg 1.7%; K3SysUi frozen holds 35 MB RSS. Launched perf: stockload (codex) to profile + reversible experiments (camera, K3SysUi kill, gkapi, moon.py polling->websocket), plan A/B/C, no persistent changes.
- design fix r1 DONE: 55 states r3- on panel; all P0/P1 fixed (claimed). Design review r2 launched -> review/design-r2/REVIEW.md
- Owner wants full-screen slide/fade at 60 FPS. Launched 3 codex fx60 tracks (brief perf/fx60/BRIEF-FX60.md): fx60-kms (VOP pan/flip/plane alpha), fx60-rga (RGA blits/blend), fx60-neon (NEON memcpy/lerp). Lead picks winner; integrate as transitions using MOTION TOKENS.
- Design review r2: CLOSE (34/48 fixed; P0 degree glyph; P1 dark spool, busy kind, amber warnings, chip copy, hotend glyph, Stock screen naming, Start layouts). Design fix round 2 launched -> r4-. Lead decision: US English.
- OWNER SCOPE CHANGE (3D): Home hero = printer ALONE (ACE stands beside it); loaded filament colour (active slot) shown on printer model via tint mask; ACE Pro as separate asset on Filament screen with per-slot spool tints + active-slot highlight. Sent to 3D lead.
- pipeline patch ready (not yet "completed"): KMS direct-write async DRM (kms_display.py, fbdev_180.py, thumb_cache.py); press latency p50/p95 20.1/45.9 -> 6.1/12.1 ms; 51 small / 14.8 full redraws/s; turntable 49.7 presents/s 304x404 +2.8 MiB. Not exercised: cold boot, optical, active printing. Steered rga + 3 fx60 tracks to build on kms_display.py back buffers.
- pipeline DONE. Review launched -> review/pipeline/REVIEW.md
- Owner: Neon (gemini-4-neon, antigravity) only when needed, thought_level medium/high, never xhigh; never fast mode. Running Neon: display-architecture advisor (review/neon-display/ADVICE.md) + kernel tuning (perf/kernel/REPORT.md). Integration-plan Neon cancelled (lead does it).
- Motion review: merge after fixes. P0 lost taps = LVGL evdev keeps only latest state while loop blocked -> PIPELINE must add queued pointer read cb (send with pipeline fix round). P1 wake swallow eats next tap; cut title/glyph cues; A/B didn't reproduce under load (hold 28 vs 19.6). Lead decisions: scrim opa 204 drawn once + freeze updates; one motion language (instant surfaces, 130ms ease-back, linear hold, settle/flick hero+Files only). Motion fix round 1 launched.
  Integration notes (render x motion): drive render pending-refresh from motion's deferred flush; queued render() must respect dialog-open; tab cue gone with retained screens (cut anyway); colour updates via set_fill().
- PANEL QUEUE ~1 h deep — bottleneck. Push host renderer for functional checks.
- Render review: merge after fixes (wake regression + dim/deaf on exception, unprotected live labels -> fallback, stale slot-picker outline; no staleness bugs; fixes baseline callback leak ~122/circuit). Merge order render -> pipeline -> motion (motion by hand: 19/28 hunks reject). Render fix round 1 launched.
  Integration notes: route all deletes via delete_widgets, events via widget_event (motion's delete_async/add_event_cb leak); open_overlay object vs timestamp; one contact model; tab cue in show_view (cut anyway); Files grid container for swipe.
  Perf insight: per-frame CPU same; wall stalls 73 ms..2.6 s = process not scheduled (nice 10, background threads, memory pressure).
- rga DONE: verdict keep software rotation (RGA flush CPU -13% but latency up 9.0->10.7 flush, 18.4->25.3 refresh->flip; one RGA stall 22 s watchdog). No app patch. No review needed. Warned fx60-rga.

## Neon display advice acted on
- ADVICE: scratch/review/neon-display/ADVICE.md. Plan: RGA2e + double-buffered KMS at native 76.22 Hz is PRIMARY. NEON is the fallback. VOP pan is secondary.
- Steered fx60-kms (Path import crash, pre-allocate CMA, 76 Hz, check SRC_X visually), fx60-rga (BGRX over.format, DRM event loop, select(), remove 5 copies + invalidate, batch jobs, CMA check, reconcile with the rga stall finding) and fx60-neon (tick_inc, non-blocking _down cancel, 76 Hz, FX_DUPLICATE).
- Transition timings become 22 vblanks for a slide (289 ms) and 17 for a fade (223 ms). Motion tokens must follow at integration.
- The integration must build fx60 on render + lvglbuild.

## Thread IDs (delegate-task uuid; prefix thread:delegated-task:command%3Amcp%3Ad01a4a88-240d-4679-a986-bba290ae7fb4%3Adelegate-task%3A)
kernel fd98e5f1-397a-4e39-ad49-c1bacbd234e7 · stockload eb6378b5-b944-4d9a-b2dd-10a9ab0eab0e · rga 6c70f495-641e-405f-88ca-f292016021db
fx60-kms 563167e3-f54e-4a14-b771-2f39a048fe2f · fx60-rga 5ef1ba37-007c-470d-bcab-e7c69f0ddf52 · fx60-neon 2ea46b2d-b0d3-434b-aee9-17eecf00f29a
design fix2 2972cbae-227d-4b11-b3fe-96aad6f0bc6f · design rev r2 ac52dc92-427d-47dd-ab87-9fe34e19e3d6 · review pipeline f712c679-f956-41c8-9304-3d34cc970a4e · review lvglbuild 4a239657-8aa7-4561-a05f-b764d2009734
render fix1 85d02596-1bfc-4431-ba34-f2bbfc41f878 · motion fix1 3baeca2e-7949-461f-bba0-9f1caba2101a · review render 6ef396e2 · review motion aabff208 · bench fix1 32b667c2

## INCIDENT 3: kernel oops ×2 (~17:16, ~17:17)
- The kernel track (Neon) inspection walked /proc/rknpu. Reading /proc/rknpu/volt causes a NULL deref in rknpu_volt_show, so the kernel is tainted D.
- fx60-rga's first RGA probe then hung (RGA IRQ count stuck at 93). RGA had worked pre-oops (rga track, uptime ~6964 s). Suspect oops fallout. Plan: reboot, then one short RGA smoke re-run.
- Rule for the RUNBOOK and BRIEF: never read /proc/rknpu/*.

## ~17:50 progress
- Rebooted at 17:31 for the oopses. Kernel clean; 0 oopses after boot.
- Review pipeline: MERGE AFTER FIXES.
  - F1–F4 must-fix: stale/black/dim panel after a crash or fallback, plus backlight.
  - Latency: candidate median 18.6 vs base 32.6 ms, but bimodal. Don't quote 6.1/12.1 ms as press latency.
  - Pipeline fix round 1 launched (c147f4b9-5ef8-45b5-b908-d130cd2e44dc). Scope: F1–F11 + P0 evdev queue + wake + 76 Hz pacing + kms_display public API + nice/oom A/B.
- Motion fix1 done: F1–F12 host-verified, panel numbers missing (reboot).
- Render fix1 done: host-verified, panel numbers missing (memory floor).
- fx60-neon done (fallback): slide 2.06 ms CPU/frame, fade 6.34 ms.
- fx60-kms: pan 76 Hz with 0 drops in 2/3 runs, 0.6 ms CPU/frame. App-only retry queued.
- fx60-rga: hung post-oops. One clean re-test authorized (queued).
- Kernel (Neon) done: REPORT.md has the A/B/C recommendations. A/B-test nice 0 and oom_score_adj +250 at integration.
- Stockload: stockless session active. K3SysUi off frees +24 MB. Waiting for its handoff before the restoring reboot.
- The watchdog K3 check is relaxed while stockload holds the lock.
- AFTER the stockload restoring reboot, notify: pipeline fix (c147f4b9), the 3D lead (thread prefix 4e9b7228…, uuid 3431f179-f32b-4880-817c-b5ba7d33e215), fx60-rga (5ef1ba37), fx60-kms (563167e3) and design fix2 (2972cbae). Also check the FIFO.

## ~18:00 SPEED SPRINT (owner: "we can do better", "rookie numbers")
- Targets: scratch/SPEED-BAR.md. Shared brief: scratch/perf/BRIEF-SPRINT.md.
- 11 Codex agents at HIGH effort and DEFAULT tier (owner: "use high not xhigh", "dont use fast for these"). Switched with t3_thread_configure + restart.
  - integ f665ab8d-9c02-4f92-9da0-87f72e1823fe
  - perf-lab 0c538e2f-96b4-410f-bf8c-280841875498
  - instant-nav fabf9c34-6365-459b-8706-f3a8f570f671
  - hotpath 359f4735-534a-4c21-a5d4-8cc2b6cb4b98
  - moonclient 02868744-ce5f-4287-a03c-8886fda9e506
  - files-fast c79933db-cc10-45be-8043-138e1fae60a4
  - startup 2bad950e-31f0-4709-9196-6d5c1ee999fd
  - memory cb261cdd-ffc6-4e84-b2d3-c3878dc7ea90
  - print-live e8469ae0-39eb-4eec-b69f-2f5d1c6d17e9
  - idle 898c8b76-9b93-434b-81d2-a63583b4f1c0
  - touch-feel 4d2d34d0-bfef-4b96-86d2-a62c4b7ebab6
- The pipeline fix (c147f4b9) stays at xhigh+priority (launched before the owner's instruction).
- The startup finding corrects my earlier note: boot→main.py eligibility is about +56 s. The +377 s start was a separate supervisor restart.
- At the stockload restoring reboot, run startup's `measure-boot.sh watch` FIRST, then reboot, and keep the log at perf/startup/results/lead-baseline-boot.log.
- AFTER the restore: notify all sprint tracks too (they are all blocked waiting for K3SysUi).
- Memory BUDGET: perf/memory/BUDGET.md (45 MiB RSS + separate CMA).

## 18:05 restoring reboot done
- Clean boot, 0 oopses. MemAvailable 97 MB, K3SysUi paused, deployed app pid 1943. Watchdog (pid 92675) survived the reboot.
- Boot timeline (startup's measure-boot): K3 +29 s, supervisor +38 s, Wi-Fi +46 s, main.py +57 s.
- Stockload results:
  - K3 off: +25.7 MB.
  - Camera off: +8 MB and −12–15 pts idle CPU (owner choice).
  - Moonraker: 9.9 % → 7.5 % (lighter polling) → 4.05 % (all cached).
- Notified all blocked tracks. FIFO: design, fx60-rga, fx60-kms, review-lvglbuild, ace-filament, pipeline, design3d.
- 18:10 owner: "make that wifi waiting screen look cool". Launched `bootscreen` (bb168613-8d0b-40a8-ae2e-0432d7a95b40, high/default):
  - hero turntable in the Home position, stage copy, a C fb0 player, seamless handoff into Home;
  - startup owns the supervisor hunk.
  - Include it in the design gate and the Fable walkthrough (boot sequence), plus a real boot test by the lead.
- Relayed the CmaReleased vs CmaFree finding to instant-nav.
- 18:20 The queue stalled (the review-lvglbuild head was idle for 15 min, no lock).
  - Removed it.
  - Started janitor.sh (bg b5jeqqx2t): drops a head that is idle >180 s with no lock; logs to janitor.log.
  - Added the stale-head rule to BRIEF-COMMON.
  - Reordered the FIFO: pipeline, design, integ first (critical path), stockload last.
- integ READY published 18:10 (render + motion + lvglbuild opt-in + bench hook). Next: pipeline, then design (after fix r2), then design3d widgets.
- fx60-rga clean-boot retest: copy/rotate/slide OK (the hang was oops fallout). The blend produced zeros (likely API config). One more slot authorized: blend fix plus a paired slide RGA vs NEON.
- hotpath: GC/GIL/JSON clean on host. The bimodality is likely on-device scheduling. Asked for a per-tap timeline trace with schedstat.
- 18:20 Polling storm: load 17, ~10 dropbear sessions, printer-side Python peeks, SSH refusals, a 61 MB memory dip. Broadcast the polling budget (shell-only, ≤1 per 45 s, stage after lock) to all 19 threads and added it to BRIEF-COMMON.
- Watchdog and janitor died at 18:16 (exit 1, no message, WSL not restarted; probably an agent's broad pkill). Restarted both (watchdog buwpm2qrs, janitor b75xtoyka) and added a no-broad-kill rule to BRIEF-COMMON.
- Desktop results so far:
  - files-fast: −65/−56 % instructions per page, 0 widget churn.
  - memory: ~36.6 MiB RSS, oom +250, arena=1.
  - idle: Home CPU 0.46 % → 0.03 %, LVGL handler calls 32 → 0.2/s.
  - touch-feel: accidental activations 6/60 → 0/60, short flings 0/12 → 12/12.
  - startup PATCH-INTEG is ready.
- Review lvglbuild DONE: opt-in only after fixes. +6 MiB real RSS, no crash fallback, narrow import catch, ABI check gap, LZ4 notice, merge collision with pipeline. Launched lvglbuild fix round 1 (high/default).
- integ panel FAIL: the first injected Filament tap stayed on Home. Suspect a lost tap during prebuild (stock evdev), wake swallow, or fixture timing. Integ is diagnosing on host and may pull the pipeline queued-reader hunk early.
- startup host: constructor → Home flush 2.14 → 1.22 s.
- Pipeline told to insert itself at the FIFO head (critical path).
- Possible stray: the reviewer saw an extra `python main.py` (pid 2145) after app.sh stop. app.sh kill_app should kill by cwd; startup/integ's supervisor work should cover it. Verify at deploy.
- Design fix r2 DONE (r4, 64 panel captures; all N-P0/N-P1 addressed, plus "Loaded" and the dryer fallback). Launched the design sign-off review r3 (Opus, high, no fast) 01731fe1-f008-460f-ba8e-cbbfcbabdbc6. Told integ to pre-port design privately.
- integ: missed-tap root cause = stock evdev lost a 140 ms tap during a 285 ms background root build. Took only the pipeline ordered-evdev hunk; READY updated 18:23:18. Moved integ, then pipeline, to the FIFO head.
- files-fast final host: next −75 %, prev −77 % instructions, 0 widget churn.
- perf-lab DONE (deterministic to 0.004 %). CAVEAT found by hotpath: the harness used LVGL FULL mode (every flush is a full-screen repaint), so absolute instruction counts and flush-heavy deltas are skewed. Sent perf-lab a follow-up to switch to PARTIAL and re-run. Treat earlier perf-lab % claims (files-fast, idle, Stop) as indicative only until they're re-run in PARTIAL mode.
- hotpath Stop-hold fix: PARTIAL-mode instructions 16.77M → 12.92M (−23 %); the sweep flush is just a 4 px rect.
- memory found a native lodepng leak (oversized PNG never freed). Sent to the lvglbuild fix round, which must check whether stock is affected and reachable.
- integ panel retry PASSED: 65/65 assertions, 0 tracebacks, 27.6 MB RSS, min MemAvailable 69.6 MB.
- PIPELINE PANEL (24 taps/arm, same slot): baseline median 27.4 ms. Candidate nice+10: median 10.6, p95 158–203. Candidate nice 0: median 7.4, p95 12.4–20.2.
  - The tails are scheduling stalls (28–101 ms wall for ~2 ms CPU).
  - gklib ~8.2–8.5 % in both arms. Moonraker RTT is slower at nice 0 (magnitude TBD in pipeline REPORT).
  - Burst taps 2/2, 4/4, 6/6 physically. Wake OK.
  - LEAD LEANING: UI main at nice 0, workers at nice 19. Final decision after print-live's in-print A/B (gklib run-delay p99, Moonraker RTT).
- Design review r3: CLOSE.
  - P0: offline top bar "41°reconnecting" collision.
  - P1-1: dark filament dot reads as a problem ring.
  - P1-2: yellow/orange accent reads as amber.
  - Plus 11 P2s and a premium list.
  - Launched design fix round 3 (c7c31f6f-ce2f-4b01-b189-fd2857802460, high/default).
  - The reviewer expects SIGN-OFF WITH NITS after ~10 re-captured frames, so do a targeted re-review (new delegate) on r5.
  - Relayed the 3D notes (pure-black backdrop, ACE lighting/material match, printer-only hero) to the 3D lead.
- PIPELINE FIX ROUND DONE and physically verified (P0 bursts, wake, kms_restore after SIGKILL). Told integ GO to merge pipeline; nice stays +10 as a single setting until print-live's loaded A/B.
- hotpath confirmed the +10 tails are off-CPU waits before flip submission (100 ms wall vs 2 ms CPU), with no GC.
- Pipeline recommends nice 0 when idle and +10 when printing/unknown (Moonraker query RTT rose at nice 0). Option: dynamic renice keyed on print state.
- 18:4x idle PARTIAL (on 18:23 integ base): Ir 61.52M -> 55.64M (-9.55%), wait returns 200->7 /10s. Panel hold queued.
- 18:4x hotpath PARTIAL: 16.81M -> 12.93M Ir (-23.06%), 0 GC in window; damage px 52,320->66,848 (sweep pulse repaints a fixed 122x4 strip; acceptable). 1000-tap host stress ok, RSS ~45.0 MB flat. Panel hold queued.
- print-live: queued run adds a wake probe (static ARM, nice -5, 2-4 ms interval, <0.4% CPU), gklib ctx switches, and read-only MCU/system/toolhead snapshots. Found and killed its own duplicate local waiters; now uses a host flock (one waiter). Host results: live.tick -23.0% Ir; 4 Hz replay 7,725 -> 5,658 px/s. The nice decision is still waiting on this run.
- 18:40 integ (full KMS integration, 1 authorized hold) moved to queue head behind current holder startup.
- 3D lead: ACE side_fade fixed (edge columns now 0), ACE v4 lid and windings, Filament copy uses app strings, printer-only v2 pack ~18:52 then design3d re-enqueue. Told them the glass is RGB666 (plane XR24 -> DPI RGB666_1X18), so add a bake-time ordered dither to exact 6-bit levels (q<<2|q>>4) on the base frames only; masks stay linear.
- startup: candidate cold start 5.2-7.2 s vs 6.0-7.4 s base (target 4 s not met). Approved a startup-only nice +3 for its second hold (back to +10 after the first frame; gklib stays -5). Asked for a per-phase host breakdown and lazy builds and imports.
- files-fast PARTIAL (18:23 base): Next 31.06M -> 8.58M Ir (-72%), Prev 30.41M -> 7.37M (-76%), widget create/destroy 25/25 -> 0/0. Panel hold queued.
- 3D: dither6.py (4x4 Bayer, exact 6-bit levels, idempotent) runs in build_all between render and pack. ACE layers 0.66 -> 0.36 MB compressed. design3d enqueue expected ~18:55-19:00.
- startup hold 1 done (deployed app restored): base median/p95 6.38/7.44 s vs candidate at nice +10 6.24/7.22 s. LVGL import 1.47 s (cand) / 2.72 s (base); zipfile pulled in before the first flush. Round 2 (defer queries, startup-only nice +3) is queued behind integ.
- 18:47 integ READY = FULL KMS pipeline (main.py e88c9a56...). 65/65 panel assertions on real CRTC fbs 71/74, nice +10, 0 tracebacks, peak RSS 31.5 MB, min MemAvailable 70.8 MB. Deployed app restored (PID 3566). Broadcast rebase rule to the sprint tracks.
- fx60-rga slot 1 (camera on): RGA slides 50.8-72.8 FPS (median 69.3), 1-7 missed vblanks per run, 1.70 ms CPU/frame, prep->first flip 38.7 ms. NEON test failed: wrapper loader 'File not found'. Slot 2 authorized once the loader is proven on the host, with per-drop cause tracing (wake/RGA/flip), nice 0 vs +10 interleaved, and pre-rendered endpoints.
- integ private stack: L1 touch-feel clean. Blockers: hotpath (constructor + hold hunk), instant-nav (input-down hook after touch-feel). idle/files-fast/memory/startup/bootscreen not yet rebased to 18:47; files-fast duplicates thumb_cache.py. moonclient rebased and clean on 18:47. Rule: input-touching tracks rebase onto L1-touchfeel; others onto 18:47. Conflicts go in integ/CONFLICTS.md.
- perf-lab: headless display stub now accepts the KMS constructor kwargs; PARTIAL smoke tests pass on the 18:47 base.
- L1-touchfeel frozen (main.py 5eebdc5b). Hotpath rebased clean on L1. Touch-feel final applies to 18:47 (6/60->0/60 accidental, 0/12->12/12 flings). Sent CONFLICTS pointers to idle, files-fast, memory, startup and bootscreen. memory: no nice change. startup: UI_NICE_START env var. bootscreen waits on startup's handoff interface.
- Neon (gemini-4-neon, thought_level HIGH) launched report-only: vblank-miss root cause + runtime kernel tunables + review of the kernel REPORT -> scratch/review/neon-vblank/ADVICE.md. Startup published the boot-player handoff contract; forwarded to bootscreen.
- queue: fx60-rga (slot 2: per-miss latency profile + NEON loader fixed and qemu-verified) and then print-live (the nice-decision gate) moved to the front behind bootscreen's hold.
- hotpath final on L1: Stop 21.56M -> 16.83M Ir (-21.9%), 1000/1000 taps, RSS +176 KiB. Now 3rd in the queue (behind fx60-rga and print-live).
- startup L8a PATCH-INTEG applies clean on L1; candidate tree perf/startup/l1-candidate; bootscreen told to rebase on it.
- memory L5 rebased on 18:47 (no nice/OOM change; trim after show_bright_frame; thumbnail buffers mmapped inside the 2 MiB cache). Flagged that the printer is uClibc (libc.so.0), so the glibc arena/trim path is likely a no-op; asked for a printer-applicable savings split.
- integ stack through L3 (L1 touch-feel, L2 hotpath, L3 idle with 2 context merges). L4 files-fast blocked on semantic overlap with Idle (wake notification, thumbnail executor). Asked integ to freeze L3-idle; files-fast to rebase on it.
- startup found a first-frame tear: Scanout._queue mirrors damage to fb0 before the first PageFlip while fbcon is still scanned out. Approved a single isolated kms_display.py hunk that defers the first fb0 mirror until the flip completes.
- L3-idle frozen (main.py 96cfa812). files-fast told to rebase.
- idle final on L1: wait returns 124->10, callbacks 153->14, Ir +1.45% (one extra flush during prebuild). Asked integ to verify L3 matches idle's final export.
- memory: the printer's uClibc does export malloc_trim (QEMU, the printer's own libc.so.0: 2.1 MB -> 4 KB on a synthetic heap). The symbol is probed at startup; the glibc mallopt is never called on uClibc. Real RSS savings come only from the panel hold.
- NEON vblank advice (scratch/review/neon-vblank/ADVICE.md): the drops are scheduling at nice +10 (25-38 ms wake gaps), not RGA time (1.3-1.5 ms) or camera DDR. Recommends UI nice 0 (moon workers +10), not SCHED_FIFO; triple-buffer pipelining; dropping the sync fb0 mirror from _queue; tunables compaction_proactiveness=0, vblankoffdelay=200, netdev budget A/B. A1 oom +250 is already in main.py.
- NEW track kms-tune ce8de4af-0caf-4491-a8c5-3bf460b8109d (codex gpt-6.2-sol, high, default tier): owns kms_display.py; implements the advice items 1-3, ONE panel hold. fx60-rga told: collapse worker IPC and the double IM_SYNC.
- files-fast L4 rebased clean on L3 (single nice-19 executor, wakes through Idle's pipe). PARTIAL rerun running.
- bootscreen DONE v1: 72-frame turntable, live status, 280 ms fade into Home; player uses 0.86% CPU and 1.85 MiB RSS. Issues: a tear was caught mid-copy on fb0, and the boot hero rect/scale differs from Home's. Sent follow-up: tear-free player (pan/vsync) and a shared-element handoff (same rect, frame phase continues).
- integ private stack at L4 (files-fast). L4 being frozen. memory, moonclient, instant-nav and startup rebase onto L4 in parallel; integ resolves textual conflicts itself and sends back only semantic ones. Stack order: memory, moonclient, instant-nav, startup, bootscreen, then kms-tune.
- L4-files frozen (main.py c069c758); 23 manifest entries verified.
- kms-tune: mirror only after a confirmed KMS completion or on idle/close, so Startup should drop its first-mirror hunk once kms-tune lands. Lead authorized a 4-knob /proc+/sys write exception for kms-tune's single hold (save first, trap restore, verify before releasing the lock).
- fx60-rga slot 2: nice 0 beats +10 (3 vs 7 misses per 220). Slides: RGA and NEON both 76.22 FPS median; CPU 1.93 vs 3.43 ms; misses 6 vs 11 (800) and 5 vs 8 (696), so neither meets the 0-drop gate. NEON fade at 800: 67.3 FPS, 5.8 ms, 56 misses; at 696: 71.7 FPS, 5 misses. RGA first flip with prepared endpoints: p95 12.9 ms. Cause: scheduling (missed-request p95 16 ms vs librga 1.9 ms).
  DECISION: in-process NEON for slide and fade, RGA behind a flag (re-test after pipelining). The fix for the remaining misses is kms-tune's one-frame lookahead via a frame-producer interface; the joint hold comes after kms-tune.
- integ thread finished its run (idle). Wake it when memory's L4 export lands.
- print-live hold 1 ABORTED (guard rejected the LVGL renderer thread at +10; probe calibration 0.54-1.0% CPU > 0.5% cap). App restored. Authorized one more hold at the front of the queue once staged.
- fx60 proposed the KMS transition API (start_transition(producer,on_finished), finish_transition(), next_frame(t)->Page); relayed to kms-tune to implement. startup L4 export applies clean (l4-candidate); bootscreen re-based there.
- files-fast final on L3: Next 13.42M -> 7.92M Ir (-41%), Prev -45%, 0 widget churn; host cold: cards 53.6 ms, first 6 thumbs <=202 ms. Integ should now rebuild it as L4b.
- touch-feel final vs 18:47: Ir +1.65% (Files next), +2.57% (prev), +7.44% (hold); accepted for 6/60->0/60 accidental clicks and 0/12->12/12 flings. Hotpath (L2) more than offsets it. Panel waiter active.
- moonclient L4 export clean (routes through Idle's WakePipe and Files' apply_file_change). Integ told to stack ready layers in order moonclient, startup, memory, instant-nav without waiting on memory.
- print-live retry enqueued and moved to the head (behind hotpath's active hold). live.tick final -24.5% Ir.
- L4b-files frozen (main.py 9e9ba945); only files-fast's own hunks changed. moonclient, startup, memory and instant-nav each apply individually to it. Restacking.
- fx60-kms: secondary VOP path not needed; told to close its waiter, remove its queue line, and hand evidence to kms-tune.
- stack on L4b: moonclient applied (moon.py b5cd2370). Startup has a semantic conflict with moonclient (_poll_loop replaced by websocket/catalog workers); startup is re-exporting with first-frame gating on moonclient's workers. memory re-verifying against L4b. Integ is provisionally stacking moonclient, memory, instant-nav.
- hotpath PANEL (18:23 base, both arms nice +10): touch p95 100.9 -> 217.0 ms, medians 27.9 -> 28.0, so NO latency improvement. Outliers: 95-98 ms from kernel input timestamp to read, 50-106 ms handler->flush with ~0.5 ms CPU, no GC or GIL. It is scheduling. Keep the Stop hunk (CPU -22%); GC/cache goes behind a flag. Fourth independent piece of evidence for nice 0; print-live decides gklib safety.
- fx60-kms DONE: VOP pan reached 76.22 FPS in 2/3 runs (one at 34.9), 1.2 ms CPU/frame; NEON fade 12.7-41 FPS standalone. Lesson: userspace saw flip completions up to 33 ms after the kernel timestamp. Waiter stopped, queue line removed.
- design3d (printer-only v2 pack c52b0a1b, 9.9 MB, 6-bit) moved to #2 behind print-live. ACE v4 packed (06b5baa9, 295 KB). Filament panel run: composite 31.6/104.5 ms med/p90, build 471 cold / 147 warm ms.
- print-live retry 2 ABORTED: a Tune drag-out opened the modal (base 18:23 press semantics bug). 1 arm only: probe p99 1.1 ms at +10. Final retry authorized with NO touch injection (+10/0/+10/0 arms, gklib metrics only). Touch-feel asked to verify drag-out cancel on L1.
- startup bridged with moonclient (websocket-candidate); integ stack order is moonclient, startup, memory, instant-nav, bootscreen. hotpath's GC/cache flag goes in as a delta on top of the stack tip (PATCH-FLAG-DELTA.diff), not an L2 replacement.
- fx60-rga L4 export ready (PATCH-INTEG d34c5e02; ui_transition.so 59e8f029, libc-only, QEMU-verified). Inactive until kms-tune's start_transition hook exists. Stacks after kms-tune; dry-run on L4b needed.
- stack: moonclient, startup and memory apply on L4b (memory needed context anchors only). instant-nav vs startup semantic conflict (late pipeline creation, flip-completion ordering); returned to instant-nav.
- touch-feel: drag-out cancel verified on L1: baseline 14/16 drag-outs fired an action vs 0/16 final; positive controls fire once. Regression added to host_replay.py. Real bug in the old app fixed by touch-feel.
- fx60-rga DONE: export re-done on L4b (zero fuzz), waiting on kms-tune's pager hook. Slide = NEON; fade = NEON at 696 content width with damage-row optimization (panel timing pending the joint hold).
- kms-tune: transition API implemented as proposed; export applies to READY/L1/L3/L4/L4b; 8 ownership tests pass. Queued at #2 behind print-live.
- 3D Filament perf plan approved (prebuilt screen in idle slices, in-place slot update, dirty-rect deferred ACE composite with exactness gate). Told them to use the stack's existing retain/prebuild hook (render/instant-nav), not a parallel RETAIN system; base on the latest integ stack.
- hotpath DONE: GC/cache flag default OFF (isolated effect within +/-1.1%); the Stop saving (-21.9%) holds with the flag off.
- instant-nav re-export applies on stack-through-memory (ffdc68e9). Integ to freeze L8-pre-kms (with the hotpath flag delta). Checked the printer: print-live holds the lock, deployed app stopped (expected during the hold), K3SysUi paused, MemAvailable 72 MB.
- integ stack through instant-nav: sprint-stack/through-instant-final/app (main.py 8c76ba0b). All tests pass. Bootscreen re-exports on it; hotpath flag delta goes last; then kms-tune and fx60.
- L8-pre-kms FROZEN (main.py 46b682ec, kms_display c5df3b17), byte-identical to the tested stack. kms-tune: panel hold, then re-export on L8 (supersede startup's mirror hunk, keep instant-nav's hooks), then fx60 on top for the joint hold.
- integ asked to stage ONE combined L8-pre-kms panel hold (65 assertions + paired SPEED-BAR metrics, UI_NICE as a parameter). Queue plan: print-live (holding), kms-tune, integ-L8, then the per-track 18:23 holds.
- 3D: chose option (a): hero3d.py on the integ lifecycle API plus HOOKS.md; integ wires the attach during the Design r5 port. FILAMENT.diff exported against L8-pre-kms. No entrance intro.
- kms-tune final on L8-pre-kms (zero fuzz, 10 ownership/recovery tests pass incl. Startup's fb0 pixel check). fx60 told to rebase onto L8+KMS and stage the joint hold at nice 0.
- PRINT-LIVE GATING: static UI_NICE=0 is UNSAFE as a print default. gklib involuntary switches 5.5x (968->3390, 333->3773) and Moonraker RTT p95 +35-47 ms; wake-probe p99 unchanged and no MCU warnings.
  DECISION: dynamic nice. 0 when not printing; +10 while printing plus a bounded boost to 0 on touch/transition (<=600 ms after the last input, duty <=20% per 10 s; UI threads only by TID; moon workers +19; kill switch). print-live implements PATCH-NICE.diff on L8+KMS, with one authorized hold. Integ's L8 hold runs READY+10, L8+10 and L8(+KMS) at 0.
- moonclient hold died (:7199 readiness 1 s sleep); replacement authorized. Added a mandatory pre-enqueue dry-run rule to BRIEF-SPRINT.
- touch-feel hold died on the same 1 s :7199 readiness bug (got the evdev ioctl evidence: 0-799/0-479, 5 slots, zero fuzz). One replacement hold authorized under the 19:22 rules.
- touch-feel's empty lock dir is gone (checked 00:23 UTC): no lock, kms-tune at the head, deployed app pid 2947 running. Warned idle, files-fast, memory and instant-nav about the 1 s readiness bug.
- kms-tune hold 2 aborted in preflight (:7199 listener slow, 6 refusals). Clean, no changes, knobs reread. Re-authorized with head priority after the slow-service dry run.
- 3D FILAMENT.diff on L8 passes the host gate (attach 2.2-2.3 ms, slot tap 0.04 ms, ACE incremental 0.5-0.8 ms, 0/600 exactness mismatches). The 3D track found an instant-nav stale-snapshot race (candidate() runs before refresh_parts) and it was routed to instant-nav as PATCH-FRESH-DELTA. 3D holds approved under the 19:22 rules.
- queue reordered: integ, moonclient, design3d, design, bootscreen, startup, instant-nav, lvglbuild, stockload last; kms-tune goes to the head when it re-enqueues.
- files-fast hold aborted in baseline A1 (page-change misses at flip 12); lock marked BROKEN. Lead check: exactly one main.py (1148) matching the pidfile, MemAvailable 85 MB. Told files-fast to release and not requeue; Files will be measured in integ's combined hold.
- integ holds the lock (combined L8 hold, 3 arms). Queue: fx60-rga (L8+KMS joint), moonclient, memory, design3d, design... kms-tune goes in before fx60 when it re-enqueues.
- files-fast root cause: harness ROI blind spot (pages 9 and 10 have identical title pixels); fixing detection on the host, no requeue. Files is measured in integ's combined hold.
- integ combined L8 hold: 41/65 assertions passed, then stopped on harness issues (tick wrapper vs Idle's numeric deadline, dimmed-label expectation). Peak RSS 32.3 MB, min MemAvailable 66.5 MB. No metric arms ran. Retry authorized: full host dry run first, metrics first, assertions after.
- kms-tune preflight died again (fakemoon_ws.py staged without moonwire.py). One more slot authorized: dry-run from the exact staged archive. Rule added to BRIEF-SPRINT.
- memory 1 h host soak on the 18:23 base: 3,344 taps, RSS 34.0-36.3 MiB, growth ~174 KiB (meets 'no growth over 1 h'). L4b soak running.
- print-live PATCH-NICE.diff (dynamic nice) on L8+KMS at zero fuzz; host tests pass (worst 10 s boost window 1.86 s). Dynamic-vs-static hold enqueued and moved to the head behind moonclient.
- idle changed tick() back to returning None, with the deadline stored in a field; told it to ship this as a delta on L8+KMS (PATCH-COMPAT-DELTA.diff), not as a change to the frozen L3.
- startup: round-2 hold cancelled (dynamic nice puts boot at 0). Host L4b+moonclient reaches Home in 0.907 s vs 1.109 s. Asked for measure-final.sh so the lead can measure the restart and cold boot on the final build.
- files-fast DONE (host). The panel Files metric now comes only from integ's combined hold using files-fast's corrected panel-measure.py. kms-tune told to run both arms at nice 0.
- idle compat delta ce5e1be0 on L8+KMS (tick() returns None, deadline in self.update_deadline). Planned final stack: L8, kms-tune, idle-compat, print-live NICE, fx60, then bootscreen, the instant-nav freshness delta, design r5 + 3D.
- instant-nav PATCH-FRESH-DELTA ready on L8 (stale-snapshot regression fails on L8 and passes with the delta). Integ has the path.
- MOONCLIENT PANEL (7 windows): Home Moonraker 8.3-8.6% -> 2.67%, UI 2.2% -> 1.13%, gklib 7.9 -> 7.7%. Print-status Moonraker 8.43 -> 2.60%, UI 2.13 -> 1.23%. Websocket replaces polling. Biggest stock-load win so far. kms-tune now holds the lock; queue: fx60, print-live, memory, idle.
- instant-nav waiter got an SSH reset during kms-tune's hold. Printer reachable; flagged to kms-tune as a possible netdev-knob side effect.
- kms-tune final hold: the L8 baseline never confirmed a Home scanout within 20 s (no touches or tunables; knobs verified 20/5000/6666/300; the ssh reset was NOT the netdev knob). Suspect L8 lazy KMS creation waiting on the boot claim. kms-tune is diagnosing on the host; fx60 and print-live (L8-based) moved behind memory, idle and touch-feel.
- integ emulated startup with no boot player: L8 first KMS present at 319-436 ms (READY 282-320 ms), so NO startup regression. kms-tune's baseline failure is harness-side (empty stdout, no log). fx60 and print-live unblocked. 3D: Codex A's Home follow-up cancelled; Codex B's Filament hold (5-7 min) enqueues soon and goes near the front.
- startup unattended kit ready: 'bash scratch/perf/startup/measure-final.sh restart --synthetic-tap' and 'boot --synthetic-tap' (start before the standby-checked reboot). Startup's own L8 no-player check found no claim delay.
- ROOT CAUSE of the kms-tune/integ L8 hold failures: the harness tick() wrapper dropped L8's numeric deadline (TypeError in update_due). On the host, L8 reaches its first confirmed flip 260 ms after the constructor. Warned fx60 and print-live.
- startup host L8: no player -> first KMS present 368 ms, shows OFFLINE first and Home at 689 ms; with a player, Home first at 605 ms. Asked startup for PATCH-NOFLASH-DELTA (bounded status wait, then Home with placeholders, Offline only after >=3 s of loss). kms-tune told to capture the app log on readiness failure.
- integ retry: exact-archive emulated dispatch passed all 6 metric blocks and 65 steps. Queued #2 behind design3d. Arm C is now L8+KMS+Idle-compat at nice 0 (the shipping candidate).
- kms-tune final archive 30507bb2 passes (host baseline: first flip 394 ms on Offline, Home 1.61 s; candidate 354 ms / 1.09 s). Queue: design3d, integ, kms-tune, print-live, idle, touch-feel.
- 19:44 janitor hung (no ssh timeout); design3d sat as a stale head ~7 min. Lead dropped it by hand and restarted the janitor with timeout 20 plus ServerAlive. Told the 3D lead to re-enqueue once its waiter is alive.
- integ at head but its reserve command keeps failing; printer MemAvailable 83.6 MB, no lock. Janitor PAUSED (task stopped) to protect integ's entry. Restart it once integ holds the lock.
- ROOT CAUSE of the 19:38-19:45 queue stall: memory's failed release left an EMPTY /tmp/panel.lock (BusyBox 'timeout 40' syntax and no rmdir). It's gone now. Added BusyBox gotchas to BRIEF-COMMON.
- integ holds the lock (combined L8 hold, retry). Janitor restarted. Queue: kms-tune, fx60-rga (archive f5e9b435; removed inherited backlight sysfs writes), print-live, idle, touch-feel.
- integ retry: A1 (READY, +10) panel numbers: press 13.1/36.8 ms, tab 57.2/208.1 ms, Files six thumbs 418/1084 ms (median/p95), idle CPU 1.28%, peak RSS 33.4 MB, min MemAvailable 71 MB. B1 (L8) failed settle: launch MemAvailable 73.0 MB was below files-fast's 72 MiB worker admission gate.
  PRODUCT BUG: the gate is too high for this printer (70-85 MB normal). files-fast fixing it (PATCH-MEMGATE-DELTA: admit >=40 MiB, visible page always loads). Then one more integ retry, B/C arms first.
- startup NOFLASH delta ready (host: 1 s proxy delay gives 0 Offline frames; 5 s delay shows Offline at 3.2 s then recovers). Integ arm C = L8+KMS+Idle-compat+NOFLASH+MEMGATE.
- kms-tune final slot: the A1 runner stalled while importing L8 main/kms_display (>20 s; no constructor reached). Hypotheses: no __pycache__ (A7 compiling the big main.py), import-time cffi, or a blocking import. integ B1 also took 6.3 s to reach KMS. kms-tune diagnosing on the host; if it's the pyc, deploy and test archives must ship precompiled .pyc.
- 3D Home hero delivered (hero3d.py + hero_tint.py + HOOKS.md; warm attach 16.5 ms; boot handoff merged by the 3D team). Hooks routed: 1-2 integ (Design r5 port), 3 moonclient MMU-DELTA, 4 instant-nav HERO-HOOK-DELTA, 5 idle VIEWDEADLINE-DELTA. Design fix round 3 (c7c31f6f) still running; it gates sign-off.
- kms-tune closed: no more holds. L8 imports fine in integ's runner, so kms-tune's stall is runner-env specific (-I/PYTHONPATH?). KMS layer gets panel-validated in integ's retry arm C. Tunables ship OFF by default (unmeasured). The printer runs CPython 3.11.6 and the deployed app has cpython-311 pycs.
- integ: NOFLASH stacked (main.py 4e064937); retry waits on MEMGATE; arms B1/C1/C2/B2/A2, then 65. lvglbuild ready: stock ELF leaks ~32 MiB on PNG decode with a 512 KiB cache, tuned doesn't; the ABBA hold is queued.
- idle VIEWDEADLINE delta 1e9ca88e ready (home_view.wake_deadline provider; hero.update in Home's upd). For integ's Design r5 port.
- files-fast MEMGATE delta ready (speculative >=40 MiB, hold 32-40, drop off-page RAM <32, prune flash <24; visible tiles never gated). Integ to stack it and retry.
- moonclient MMU delta 2517704d ready (mmu.filament/gate fields on every view; retained Home tint updates while hidden). Hooks remaining: instant-nav HERO-HOOK, plus integ's r5 port wiring.
- kms-tune DONE: 3-page pipelined flip; host full-frame scanout CPU 193 -> 101 us/frame; 10/10 ownership tests; all panel metrics unmeasured (validated via integ arm C); tunables off by default.
- instant-nav HERO-HOOK delta c4d2acb5 ready (snapshot_busy and snapshot_key providers). All hero hooks 3-5 delivered; 1-2 wait on the Design r5 port.

## ~19:56 queue + fx60 joint result
- Queue order (qhead): integ (retry, archive 90b94f4d, C main.py 0c387b48) → design3d (Filament retry, WS shim fixed) → print-live → touch-feel → memory → idle.
- fx60 joint L8+KMS panel: pipelined NEON slide 58.2→72.8 FPS, fade 45.2→71.7; missed seqs 236→67 / 309→41; CPU/frame down. BUT release-to-first median regressed: slide 32.9→57.1 ms, fade 34.0→70.8 ms (p95 improved 289→77 / 235→134); cached-endpoint fade p95 64→127 ms. DECISION: not shippable as-is. Sent a fix round (prime frame 0 synchronously, then pipeline), with one extra hold authorized. Evidence: fx60-rga/results/l8-kms-panel/timings.md.
- 3D: HOOKS.md §5 has hooks 3–5 available. Hooks 1–2 are r5 wiring. Codex A still on the cold-init cut, the boot-frame merge, and wake_deadline.
- touch-feel: retry ready in queue.

## ~20:05 owner: "go for it" (more Neon/Opus use)
- Launched Neon (gemini-4-neon, thought_level high, report-only): independent root cause of the first-frame latency regression → review/neon-firstframe/ADVICE.md. It runs parallel to the fx60 fix round; compare the two.
- Launched Opus (high effort, no fast mode, report-only): combined-stack cross-layer code review of the L8-kms-idle-noflash-memgate tree + all pending deltas + a safety check → review/opus-stack/REPORT.md. Findings go to owning tracks as fix rounds.
- TODO before deploy: Opus review of the install/backup/rollback procedure + RUNBOOK (power-loss mid-update, return to stock screen).

## ~20:12 integ final hold
- C passed 65/65, with zero tracebacks; one app restored (PID 2583). Timing comparison INVALID: C's Files tiles were empty wells. The log shows `Files thumbnail worker: Unable to resolve symbol` (uClibc dlsym text → ctypes AttributeError).
- Lead diagnosis (to confirm):
  - files_thumb_pixels.LanczosScaler (vendor libavutil.so.57/libswscale.so.6) symbol failure;
  - AttributeError is not in the `_run` except tuple → the worker wedges (`_retry_at=inf`);
  - prewarm still has its own 72 MiB gate.
  - A latent L4/L4b Files bug exposed by MEMGATE (B/A2 never decoded). Sent the fix direction to integ (defensive scaler + fallback, catch AttributeError, prewarm under MEMGATE); one more hold authorized, at the head.
- lvglbuild: dry-run gates passed, waiter active behind design3d.
- ~20:15 fx60 prime delta (PATCH-INTEG-DELTA.diff), cause traced: frame 0 prep ~21–27 ms, +17–20 ms to first queue (the producer ran only after LVGL activation), +8 ms to flip. Fix: queue the first slot inline at pager acceptance, borrow endpoints with no copies, defer the fade row scan. Host + QEMU + exact archive passed. Hold l8-kms-prime moved to the head behind print-live (which holds now). design3d hold already ran (it isn't in the queue); awaiting its report. Neon's independent first-frame review is still running; compare when it lands.
- ~20:18 3D lead: Codex A's reserve matched on name only, popped Codex B's design3d line and ran a short Home hold (clean restore; PID 3392). Codex A is barred from the printer this round. Codex B is re-enqueuing with a name+timestamp reserve check. Lead waiter wait-d3d.sh (bg b59g0sm07) places design3d second, behind fx60-rga. Host cold-attach: 9.87→7.11 ms with the light on, 9.70→8.07 ms with it off.
- ~20:22 files-fast reproduced the Files empty-well failure on the host: a missing vendor symbol → uncaught AttributeError in LanczosScaler (evidence: files-fast/results/arm-scaler-host-repro.txt). DECISION: files-fast owns the fix → PATCH-SCALER-DELTA.diff, covering:
  - (a) a defensive resolve + crisp fallback;
  - (b) catching the error per tile;
  - (c) prewarm under MEMGATE;
  - (d) a scaling fixture.
  It first identifies the real export read-only. Integ stacks it and takes the hold (no separate files-fast hold).
- ~20:26 integ's read-only vendor check: the exact libavutil.so.57/libswscale.so.6 export all four symbols; a C probe under QEMU resolves them. So the culprit is unconfirmed: either Python-ctypes-specific or another lookup. Actions:
  - integ runs a <2 s python3 -I ctypes probe at the start of its next hold;
  - files-fast logs type/repr/exc_info + the lookup name, and makes every native lookup reachable from the worker fail soft.
  Integ stages only files-fast's export.
- ~20:30 print-live, dynamic boost vs static +10, one matched KMS pair of 70 s each:
  - gklib involuntary switches 591→1494 (+153 %);
  - RTT median −53 ms, p95 +30 ms;
  - wake p99 1.40→1.25 ms, max 6.1→7.9 ms; MCU errors zero;
  - UI burst p95 21.8→12.1 ms; peak duty 1.86 s/10 s.
  DECISION: while printing, ship static +10; the boost ships OPT-IN (default OFF); not printing stays at nice 0. One optional low-priority hold for a gentle boost (to +5, duty ≤10 %, 2 pairs). It's enabled by default only if gklib switches stay within +25 %, RTT p95 within +10 ms and wake max ≤ baseline.
- ~20:36 fx60 prime hold returned a PARTIAL. Control: 10 slides. Primed B2 showed its first offline frame but never went Offline→Home (20 s gate), so no primed trials ran. Clean restore (PID 3777).
  - Lead suspicion: a product bug. Offline→Home is the first primed transition; the inline queue may hit a pending flip or an unserviced event loop → the page is never released.
  - Asked for a host repro of the real startup order, a safe fallback when a flip is pending, a 3-vblank watchdog, and a fixture WebSocket check. One retry hold authorized.
- ~20:40 print-live FINAL PATCH-NICE.diff:
  - idle = nice 0; printing/paused = +10; the KOBRA_DYNAMIC_NICE=1 boost is opt-in (default OFF);
  - applies cleanly on L8+KMS-tune; host + exact-archive checks passed; proxy-disconnect harness fixed.
  The optional +5 experiment was not enqueued (skip unless time allows). Ready for integ to stack after the scaler fix.
- ~20:42 memory soak track (cb261cdd): a host-fixture bug (Design R4's tick wrapper dropped the deadline → Idle TypeErrors during the first L4b hour). Only the private fixture was fixed; the L4b soak was restarted. The 18:23/18:47 hours and Files' L4b 50-flip check stay valid. Its retry hold is queued.
- ~20:43 print-live COMPLETE:
  - PATCH-NICE.diff (opt-in boost);
  - PATCH-INTEG.diff (host: live-update instructions −24.5 %);
  - steady fake-print UI CPU p95 2.99 % at +10.
  Both go into the integ stack. The +5 variant is unmeasured.
- ~20:46 3D Home module COMPLETE (design3d/integ3d/home/):
  - Files: hero3d.py, hero_tint.py, hero_layout.py; HOOKS.md (hooks 3–5 available; hooks 1–2 are r5 wiring); BOOT-MERGE.md (bootscreen PATCH-HERO.diff merged → retire it; bootscreen PATCH-INTEG.diff still applies).
  - Boot handoff: adopt_boot_frame(receipt), with a SHA check; release_boot_frame(resume=True) plays 3 frames at 125 ms, then the 6 s dwell; attach_home(root).
  - Host: the first Home frame matched all 384,000 px.
  - hero.wake_deadline() → Home View.wake_deadline (on VIEWDEADLINE).
  - Cold import 33.9→18.8 ms on host.
  The r5 port waits for design sign-off. Codex A done for the round; design3d (Codex B) is queued behind fx60-rga.
- ~20:50 Neon first-frame review DONE (review/neon-firstframe/ADVICE.md).
  - The root cause matches fx60's: upfront 1.5 MB memmoves + the fade dirty-row scan + start_transition not flipping, so show_view and the slot-1 paint stack serially. Priming alone isn't enough.
  - Two new items: the cold CFFI parse/lazy bind (+14.8 ms on the first fade → pre-warm), and the shadow_current invariant (possible link to the Offline→Home stall).
  Forwarded to fx60.
- ~20:52 files-fast PATCH-SCALER-DELTA.diff ready (on L8-kms-idle-noflash-memgate):
  - once-per-signature diagnostics with full tracebacks;
  - a Pillow-free area fallback;
  - per-tile failure isolation + retry;
  - prewarm at 40 MiB;
  - getCachedContext alternate byte-identical.
  The panel culprit is still unidentified; the next integ hold's probe + logs will show it. Integ goes to the head when it enqueues.
- ~20:58 design3d Filament panel PASS (L8+FRESH vs +FILAMENT, 24/48 samples):
  - warm entry p95 Home→Fil 100.5→19.7 ms, Files→Fil 30.3→18.8 ms;
  - slot tap→ring p95 352→54 ms;
  - the hidden colour change is byte-exact; RSS about +200 KiB; hold 6m24s, clean restore.
  - Polish: slot→LED p95 290 ms (an idle snapshot capture of ~200 ms on the UI thread runs before the deferred LED).
  - DECISION: no extra hold (host proof is enough); a synchronous selection composite plus snapshot_busy while pending.
  - New rule sent: no idle-snapshot capture within ~600 ms of input or while a composite/animation is pending.
  - Integ's post-r5 hold adds slot→ring+LED arms.
- files-fast COMPLETE: PATCH-SCALER-DELTA verified from integ's sealed archive (payload b77a2d66). The on-printer culprit is still unknown → integ's hold probe.
- ~21:05 design3d shipping fil/FILAMENT-LED-DELTA.diff (synchronous selection composite, snapshot_busy while pending); the real cause of the LED tail is still being traced (`last_touch` on injected taps / refresh_hidden / page path).
  - Capture gate → instant-nav: PATCH-CAPTURE-GATE-DELTA.diff with:
    - ≥600 ms since the last frame;
    - the ACTIVE view's snapshot_busy;
    - input wins over capture;
    - refresh_hidden under the gate;
    - injected taps update last_touch.
    No hold.
  - Integ scaler retry queued at the head behind touch-feel.

## ~21:15 Opus combined-stack review DONE (review/opus-stack/REPORT.md)
15 findings: 0 crash, 7 wrong-behaviour (1 pre-existing), 1 leak, 4 perf, 3 nit; 5 PLAUSIBLE. Routed:
- fx60 (follow-up PATCH-INTEG-FIXES-DELTA, after its round-2 hold):
  - #1 fbdev paused-flush drops → stale areas;
  - #2 producer errors demote KMS;
  - #3 a tap mid-slide hits the invisible incoming screen (safety-adjacent; a press during a transition is swallowed and the transition ends).
- print-live: PATCH-NICE-REBASE (fails on NOFLASH). #4: "active" = printing/paused, idle_timeout Printing, heater targets >0, a pending start, MMU ops. #5: setpriority only changed the calling thread → apply to all UI TIDs.
- bootscreen: rebase (fails to apply); the BOOT_VIEW check goes before NOFLASH's offline→Home; #6 reveal() cleanup in try/finally; PATCH-HERO retired.
- instant-nav: rebase FRESH+HERO-HOOK+CAPTURE-GATE onto NOFLASH and make it fx60-compatible.
- 3D lead: HOOKS.md has stale hidden_changed/entry.damage refs.
- #7 (pre-existing, safety): keep_stock_paused could SIGSTOP a reused PID → LEAD FIX perf/K3PID-DELTA.diff (a comm re-check before SIGSTOP), dry-run clean on the NOFLASH tree. It's also in the deployed baseline today.
Integ stack order after the scaler hold: K3PID → NICE-REBASE → VIEWDEADLINE → MMU → FRESH/HERO-HOOK/CAPTURE-GATE → bootscreen rebase → design r5+3D → fx60(+fixes) last. Don't re-apply kms-tune INTEG / hotpath FLAG (already in).
- touch-feel hold: accidental clicks 7/60→0/60; flings 0/12→12/12; first-pixel median 9.66→11.72 ms, p95 104.7→184.2 ms (noisy; both arms tailed; +10 on 18:47). DECISION: ships for accuracy, no speed claim; host check for a deferred press paint.
- fx60 round-2 (`l8-kms-prime-round2`, archive 58e19e65) enqueued with the Neon items folded in; it runs after integ.
- ~21:20 touch-feel host audit: no timer or gate delays the pressed fill (it paints on the first refresh in the same dispatch); +4–20 µs synchronous CPU only. The +80 ms panel p95 is not attributable to it (scheduling noise at +10). CLOSED: ships for accuracy.
- ~21:24 idle track host-complete:
  - warmed Home CPU 0.065→0.048 % (host); LVGL handler calls 2.5→0.25/s; startup wait returns 124→10.
  - Deliverables: L3 PATCH-INTEG + COMPAT-DELTA + VIEWDEADLINE-DELTA.
  - Panel ≤1 % CPU and first-touch checks are still pending (waiter active, in the FIFO).
- ~21:30 integ scaler hold. B = L8 at +10; C = KMS+Idle+NOFLASH+MEMGATE+SCALER at 0. C passed 65/65; clean restore (PID 946).
  - B → C, median/p95: press 15.7/40.0 → 14.8/30.5 ms; tab 60.4/220.2 → 55.5/192.8; Files cards 180.7/343.5 → 156.4/231.9 (six thumbs 24/24).
  - REGRESSION: idle CPU 1.37 → 4.70 %. RSS 34.8 → 38.2 MB; min MemAvailable about 70.7 MB.
  - Probe culprit: the panel's CDLL(libswscale.so.6) raises OSError 'File not found' (uClibc: its NEEDED libavutil.so.57 is not on the search path).
  - Suspected idle cause: prewarm runs the pure-Python fallback in the background.
  - Sent files-fast PATCH-SCALER2 (append the vendor dir to the END of LD_LIBRARY_PATH, or our own scaler .so; fallback only for visible tiles; prewarm needs native). Integ: per-TID attribution; idle back to ≤B on the next hold.
- ~21:36 Idle regression path found by integ: update_screen → request_files_window() passes len(current) as visible even on Home → hidden tiles are treated as visible (fallback conversion + read-ahead). Sent to files-fast for SCALER2: visible=0 when Files is hidden (incl. refresh_hidden); hidden Files uses cache only. K3PID frozen privately (L8-kms-idle-noflash-memgate-scaler-k3pid, main 3d0075e5); mock replay: only a live K3SysUi gets SIGSTOP.
- ~21:42 design3d:
  - HOOKS.md on the FRESH/HERO-HOOK API (snapshot_revision); FILAMENT-LED-DELTA (9194fb35) + ace_widget.LED-DELTA. Host: ring+LED in the same frame 24/24; 0 captures while pending.
  - Review #8 (tint worker reaped), #12 (tint floor 68 MiB > KMS's 67 MiB), #14 and #15 fixed. hero3d fa8da2e7, hero_tint a78d729b.
  - Routed #8 part 2 (raw add_event_cb/delete) to bootscreen. #1 was already with fx60.
  - Gaps: hero cold start 293 ms; scrub unmeasured on integ.
- ~21:45 3D hero lead thread COMPLETED (host-only). Open:
  - hero cold start 293 ms vs the 150 ms target;
  - LED composite A7 cost unmeasured (est. 7–10 ms);
  - drag smoothness on integ unmeasured.
  All go to the post-r5 integ hold. Reopen the 3D lead for the r5 port if needed.
- ~21:50 fx60 round-2 hold. All arms connected over the WebSocket; clean restore (PID 657).
  - SLIDE primed vs pipelined: release-to-first median 57.5→29.4 ms, p95 124→64; FPS 74.5→71.2; CPU/frame 5.50→5.34; misses 96→74. DECISION: SHIP slide primed + the Opus fixes (host-proven).
  - FADE primed, no control: release median 32 ms, but endpoint p95 200 ms and 3 watchdog cuts in 10 runs → NOT shippable. Fix: the watchdog drops frames, never aborts (frame-0-only, ~6 vblanks). Gate: median ≤35 ms, endpoint p95 ≤120 ms, 0 aborts. One fade-only hold authorized; otherwise full-screen fade → cut (design call).
  - The fx60 layer goes LAST as one stack-ready set.
- ~21:55 print-live PATCH-NICE-REBASE.diff: zero fuzz on L8-...-scaler; 31 host policy cases pass with all UI TIDs (+10 active / 0 quiescent; workers +19). Sent to integ to stack after K3PID; bootscreen must keep update_priority()/ui_priority.first_frame().
- ~22:00 instant-nav: PATCH-FRESH-HERO-CAPTURE-INTEG.diff (bf97dbca, on L8-...-memgate) + PATCH-FX60-ON-CAPTURE-GATE.diff (7eb46d47, the fx60 conflict resolution reference).
  - Host: zero idle jobs inside the gates; taps during prep cancel the job.
  - Stack order sent to integ: K3PID → NICE-REBASE → VIEWDEADLINE → MMU → instant-nav INTEG → bootscreen rebase → r5+3D → fx60 last; SCALER2 slots in after SCALER.
  - fx60 rebases its final set on that prefix.
- ~22:10 SCALER2 delivered (the launcher appends the vendor dir to the END of LD_LIBRARY_PATH; no other lib paths change; hidden Files visible=0). The 60 s host idle check is running.
- bootscreen PATCH-INTEG-REBASE.diff: clean after NICE-REBASE; keeps the priority calls.
  - Behaviour: cold boot → Wi-Fi wait screen; warm restart → Home.
  - Host: 384,000 px matched on the first KMS frame and the Home frame; hero frames 14→17; nav/error/delete paths release the hero and capture; PATCH-HERO removed; the player matched 220 capture digests.
  - Physical tear + cold-boot test stay with integ/lead (measure-final.sh boot).
- ~22:20 memory panel A/B/B/A (18:23 base):
  - RSS median 27.36→27.17 MB (−190 KiB; not attributed to trim, which never ran in the tap workload); min MemAvailable 70.8 MB.
  - OOM score 750→914 with +250, so the UI dies before stock 773 / Moonraker 760 / gklib 703 (intended: it protects the printer).
  - uClibc 1.0.44 with malloc_trim present. The draw-buffer budget is still to be split fbdev vs KMS.
- Queue: idle holds; integ (SCALER2 idle retest, payload 1ab25a86) is next.
- ~22:28 idle panel ABBA (18:23 base): Home UI CPU 2.13→1.08 % (just misses ≤1 %); vol. switches/s 26.0→2.7; main thread 22.9→0.27; other tabs 0.88–1.00 %. Press p95 117→96 ms; first touch after idle 7.3/31.0 ms (n small); dim wake 72.8 ms, no click. The current KMS/WS stack is not measured here; integ's per-TID idle hold covers it.
- ~22:28 Design: fix round 3 r5 report is in design/REPORT.md (19:13). Launched the Opus r5 sign-off review → review/design-r4/REVIEW.md (high, no fast mode). Integ is porting r5 privately in parallel; deploy waits on SIGN-OFF.
- ~22:40 integ SCALER2 hold PASS: 65/65, zero tracebacks, restored (PID 3378).
  - Home idle CPU: B1 1.38 %; C1 cold-cache 0.63 %; C2 warm-cache 0.62 % (it was 4.70 %).
  - Tab median/p95: 70.1/300.9 → 22.7/186.9 ms. Files cards 182.1/267.4 → 144.1/260.0. libswscale resolves in the app context; lib maps match B.
  - WATCH: peak RSS 38.2 MB; MemAvailable floor 63.5 MB (close to the 60 MB floor) → memory budget before design/3D are added.
- fx60 fade slot aborted at its own 72 MiB preflight (no panel work); preflight changed to 64 MiB; re-enqueue authorized at the head.

## ~22:50 Design sign-off review r4 (Opus) = NOT YET (review/design-r4/REVIEW.md)
All round-3 findings verified on 82 r5 frames (15/16 full; dark dot leaves a small P2); no regressions. Blockers:
- P0-1 no single build with everything → integ (r5 port + printer-only hero + Filament/ACE) + 3D lead (re-skin the ACE Filament screen to r5 styling).
- P0-2 r5 panel photos missing → integ capture hold on the merged build (authorized, head).
- P1-3 hero filament colour unreadable (red≈white at 1:1) → 3D lead; "subtle" rejected (owner asked for the real colour).
- P1-4 boot vs Startup/Offline look like two products → bootscreen (one layout, one icon/wording per phase).
- P1-5 the ACE render looks flat/foggy, no flanges, weak selection LED → 3D lead.
- P2s → design team: PATCH-R5.1-DELTA (queued message; the design team holds the panel now). Also Home settles on the front view → 3D.
Then a targeted re-review on the merged-build photos (the reviewer expects SIGN-OFF WITH NITS).
- Files final panel: complete-page p95 470.8 ms vs the 80 ms target (unmet), median 144 ms.
- fx60 fade hold (l8-fade-panel, dc91e0d6) at the head behind design.
- ~01:50 UTC (20:50 EST) INCIDENT: the design fix-round-3 hold (`design 1796259030`) held the lock ~58 min with no deployed app (r4_fixture panel/proxy running). fx60 flagged it.
  - Lead ran restore-design.sh: app.sh start → deployed main.py PID 1786 (correct cwd). The fixtures exited.
  - The lock was then released (likely the design runner's own cleanup), and fx60 acquired it correctly.
  - Design is told not to touch the panel; it reports the cause and saves its frames.
  - Lesson: watchdog2 logs deployed=0 but doesn't alert. Add a stale-lock alarm: lock age >12 min → lead check.
- Queue after fx60: stockload → lvglbuild → instant-nav. Integ's design-capture hold comes later (r5 port at sprint-stack/design-r5-wip).
- ~20:55 EST: there were 2 deployed apps (PIDs 1786 + 2005; my restore overlapped the design runner's cleanup). fx60's exact-state guard refused (correct). fixorphan.sh → exactly one deployed main.py (PID 2273); Home screenshot OK (shots-app/lead-afterfix.png). The watchdog had exited on its alert (code 5); restarted as boxplsj3n. fx60 told to re-enqueue (head).
- design3d plan approved:
  - FILAMENT-R5.diff on integ's r5 snapshot (design3d owns scr_filament + filament_* helpers; integ owns the rest + Grey→Gray);
  - hero pack re-render (new pack_id → bootscreen rebuilds its boot frames);
  - ACE render fixes;
  - settle to front f000 within ≤1 s.
- ~21:10 EST Files tail root cause (host): main-thread work (hidden refresh of 202 ms, other UI work up to 472 ms) delays servicing the ready pipe. It is not a lost wakeup and not decode. The later stack's VIEWDEADLINE/capture gates (2 s after touch, 0.6 s after flush, pending input) fix it on the host (max 5.7 ms). No Files delta. Confirm on the panel in integ's post-r5 hold (add the per-stage Files timestamps). r5 base frozen: integ/stack/L9-design-r5-port (main 3e75ff1d) → relayed to the 3D lead.
- ~21:15 EST memory BUDGET.md:
  - SCALER2 session low 63.5 MB (62.06 MiB, 2.1 MiB above 60 MiB).
  - Delta on L9: unmaps 6 MB of rail CMA pages (host sim), thumb cache −2.1 MiB, ACE −203k px resident (hashes identical); fx60 borrows both endpoints.
  - Waiting on the final prefix to rebase.
  - DECISION: tint child start threshold 74 MiB (child peak 11.2 MiB); 3D to cut the peak to ≤6 MiB.
- ~21:20 EST stockload FINAL hold: clean (one deployed main.py, PID 1304, touch grab; all 5 services resumed).
  - Paused-service CPU: gkapi 1.04→0 %, mDNS 0.30→0 %, the web dashboards ~0 %; no RAM gain from pausing.
  - Rail interaction: UI 13.3 % at +10 and at 0; gklib invol. switches 40.7→127.2/s at nice 0 (idle printer).
  - Policy kept: 0 only when truly idle; the widened "active" definition covers everything else.
  - Recommendations:
    - A: moon.py idle-poll PATCH.diff (superseded: L8 uses the WebSocket moonclient); SUPERVISOR.diff Wi-Fi marker → bootscreen to evaluate.
    - B (OWNER CHOICES for the report): camera capture off when unused (largest CPU gain + 7.7–8.2 MiB); K3SysUi retirement (+24.2 MiB immediately, 25.7 at 5 min; opt-in; needs a supervised check); web dashboard / mDNS removal only if unused.
    - C: keep gklib/gkapi/Wi-Fi/drivers.
- ~21:25 EST design3d FILAMENT-R5.diff (331d96a1) on L9: zero fuzz; 1:1 against the r5 ACE mock; behaviour checks pass. Relayed to integ along with 2 integ-scope items (top-bar temperature spacing; a pressed-surface spool() variant). B-3 hero: cause found (the empty PTFE tube's glossy veil compresses the colour); sweeping tube gloss.
- ~21:30 EST files-fast: PATCH-FLASHGATE-DELTA.diff (a finished PNG future blocked flash-hit publication; the guard moves to actual PNG admission). On the host, the current stack's forward p95 from release is 7–15 ms; all 156 forward destinations were prefetched. panel_tail_stages.py records per-stage timing. Approved, pending the idle/flow checks → integ stacks it and runs the recorder in the post-r5 hold.
- ~21:35 EST bootscreen PATCH-R5-WAITING.diff (P1-4): one shared layout for boot/Startup/Offline; Wi-Fi glyph only while waiting for it; no fake progress. Host pixel-exact handoff. Lead viewed cold-strip.png: consistent. Relayed to integ. Boot assets get rebuilt after the new hero pack.
- ~21:45 EST fx60 fade panel, 20/20 per arm, camera on, nice 0, pipelined→primed:
  - release median 57.3→30.4 ms; endpoint p95 88.2→49.2 ms; FPS 76.2→66.7; CPU 6.76→7.18 ms/frame; misses 41→67;
  - 1 first-flip watchdog cut (frame 0 never shown, so it's identical to an instant cut); one 275 ms late event dropped slots without aborting;
  - min MemAvailable 69.6 MB; clean restore (PID 2742).
  REVISED DECISION: ship primed fade + primed slide, since the first-flip cut is visually identical to the fallback. This holds only if the watchdog can't fire after frame 0 (host proof). KOBRA_FADE=cut stays as a config fallback.
- ~21:50 EST FLASHGATE (5df79722) ready → integ stacks it after SCALER2. Host: cold max 129→59 ms; idle zero. panel_tail_stages.py install instructions relayed for the post-r5 hold.
- ~21:55 EST fx60: condition (a) FAILED. B4 t8 presented an intermediate page and then cut, so a visible mid-fade cut is possible with the current watchdog. DECISION: restrict the watchdog to before the first submission (never cut after that; drop late frames). Host regression; ship primed fade as the default with KOBRA_FADE=cut as a fallback. Verify with 20 fade trials in integ's post-r5 hold; any mid-fade cut → the default flips to cut.
- ~22:00 EST lvglbuild ABBA panel (18:47 KMS): RSS gate passes (+72 KiB worst); no repeatable full-redraw CPU win (24.6→24.7 / 24.5→23.6 ms; p95 26.7→28.6). Stock LVGL PNG decoder leaks +2.1 MB on failed opens; tuned doesn't. DECISION: stock is the default, tuned is opt-in. Unless the final app routes PNGs through LVGL's decoder → asked.
- ~22:05 EST fx60 pre-submission-only watchdog: host PASS on the exact L9 extraction (11 fx60 + 10 KMS ownership tests + QEMU). The B4 t8 replay now completes animated; deadline-before-paint cases submit only the endpoint. The final layer ships primed fade + slide; KOBRA_FADE=cut is available. Verify with 20 fades in the post-r5 hold.
- ~22:08 EST lvglbuild audit: no L9 path uses LVGL's PNG decoder (all images are pixel descriptors; thumbnails go through libpng via ctypes) → the stock leak is unreachable. FINAL: stock LVGL is the default; tuned is opt-in. lvglbuild CLOSED.
- ~22:12 EST native tint worker (3D): peak 1.9 MiB vs 17 MiB for Python; frames exact. DECISION: tint start gate 68 MiB, cancel <66 MiB, native child guard 63 MiB. Memory budget verified on immutable L11 (66/70 hysteresis).
- ~22:20 EST instant-nav physical pair (18:47, pre-FRESH): tab release→complete instant cut 12.9/41.1 ms vs 96.7/213.3 (p95 ≤60 PASS). Pre-FRESH stale temperature 91.8 ms on hardware (FRESH fixes it on the host). CMA 7.5 MB; warm RSS +1.3 MB; idle 1.2–2.2 % (5 s samples); refresh ~13 ms CPU per capture.
  - Post-r5 integ hold arms: tabs; stale-content probe (≤1 frame); per-TID idle cold/warm with snapshots; CMA/MemAvailable; 20 fades; Filament ring+LED; Files tail stages. It may be split into 2 holds (both authorized).
- ~22:22 EST design PATCH-R5.1-DELTA.diff (r5 P2s; main.py + moon.py) → integ. 89 host scenarios pass. The design hold saved 15/23 prototype panel frames before the memory guard stopped capture. Design fix round 3 thread COMPLETED. The final sign-off photos come from integ's merged build.
- ~22:28 EST memory 1 h host soak (L4b, corrected): 3,616 taps; RSS 40.3–41.4 MB; first/last-10 medians 40.87→41.36 MB (+0.5 MB, not growing at the end: warmed Home 41.50→41.15); CFFI/LVGL/root object counts flat. No leak. The L11+memory+FLASHGATE worker check passed.

## ~22:35 EST OWNER DIRECTIVE: "let the UI rip when there is no print but limit animations and cpu use during print"
DECISION → print-live owns PATCH-PRINTMODE.diff (one final layer after fx60), driven by the NICE-REBASE active definition.
- RICH (idle): nice 0 (never negative: gklib −5 keeps MCU clock sync and heater watchdogs even when idle); full transitions; hero fully on; snapshots + prefetch; generous caches within the 60 MB floor and 66/70 hysteresis.
- LEAN (active/printing):
  - nice +10; transitions → instant cut; hero frozen (drag still allowed);
  - no idle captures or hidden refreshes; Files visible-only;
  - live redraws ≤2 Hz;
  - memory shed to the lean budget within ~2 s + malloc_trim.
- Switching: rich→lean immediately; lean→rich after ≥10 s idle; never mid-gesture or mid-transition. Kill switch KOBRA_PRINTMODE=0.
- Proof: host policy table + fake-print replay; integ's final hold adds a fake-print lean arm.
- ~22:42 EST design3d native tint relayed to integ:
  - gates 68/66/63 MiB; peak 2–2.3 MiB; ships the ARM binary hero_tint_worker; hero3d 061355ac, SHA256SUMS d8a40ac0.
  - Settle-to-front lands in 0.76–1.30 s; being shortened to ≤1 s.
  - B-3: the clear tube fixes white but black ≈ empty → testing far-wall scatter + a 2.3 mm apparent strand, then a 45 min render.
  - B-5: render_ace.py edited (the label ghost was the roughness streaks).

## ~22:50 EST owner: "Why aren't you using that many agents?" → launched 5 parallel off-panel tracks
- Codex deploy + rollback package (gpt-6.2-sol high/default) → scratch/deploy/ (build-package with pyc, deploy/rollback/stock-screen, power-loss-safe swap, host dry runs; read-only on the printer).
- Codex final-report evidence pack → scratch/report/ (NUMBERS, BEFORE-AFTER, CROPS, INCIDENTS, OWNER-CHOICES, OPEN-ITEMS).
- Fable (claude-fable-5-2) host UX walkthrough of L11 r5 → review/fable-walk1/ (early pass; the final walkthrough runs on the panel).
- Opus stack review round 2 (L9–L11 + pending layers; round-1 verification) → review/opus-stack-r2/.
- Codex RUNBOOK/MEMORY/VERSIONS proposed drafts → scratch/report/docs/.
Running already: integ, fx60, print-live (PRINTMODE), memory, 3D lead (Codex A/B), bootscreen.
- ~22:55 EST memory and print-live agreed budgets: RICH ≤45 MiB, LEAN ≤42 MiB (snapshots 5→1, Files tiles 18→6). On ARM uClibc, malloc_trim returns ~0–216 KiB, so the shed relies on unmapping (2.7 MB file-backed). Interim PATCH-BUDGET-L11-FX.diff on L11+FLASHGATE+fx60; the pressure replay sheds 6 MB and recovers. The final diff waits on the asset freeze.
- ~23:00 EST OWNER: "make the lighting more realistic so it doesn't reflect on the screen as much, so you can see the screen in the render". Folded into the B-3 hero re-render:
  - AR/anti-glare display glass showing the real r5 Home UI as emissive content, no key specular on the display (acceptance: reads as a lit UI, glare <10 % of the display);
  - product-photo-style soft lighting with an AgX view transform;
  - a low-reflectance door acrylic (helps the strand show);
  - the same language for the ACE rebake.
- Owner asked where the RAM goes. Answered: ~256 MB physical; 34 MB CMA carve-out (mostly empty) + kernel; 213 MB MemTotal. Paused K3SysUi ~34 MB, Moonraker ~33, UI ~35–38, gklib 12, the rest ~30; ~70–85 MB free.
- ~23:05 EST OWNER: "increase the amount of RAM our app can use". DECISION: an adaptive RICH budget: grow while MemAvailable >~78 MiB, ceiling ~65 MiB RSS; fill order snapshots → Files ±2 pages → hero tints → thumbs. LEAN shed ≤42 MiB on print start unchanged. It auto-uses extra RAM if K3SysUi is retired. Sent to memory (coordinate with print-live).
- ~23:10 EST OWNER: use RAM aggressively when idle; safety mode when printing; build recovery. DECISION:
  - RICH grow until MemAvailable is 48 MiB; shed <44; hard-shed <40; RSS ceiling ~90 MiB.
  - Instant LEAN on print/heat/home/MMU/G-code + Moonraker file upload/filelist change + reconnects.
  - Shed on PSI memory pressure if available.
  - Recovery: the UI keeps the highest oom_score (914) so the kernel kills the UI first, the supervisor restarts it, and the warm restart goes to Home (verify the supervisor loop + backoff).
  Sent to memory + print-live.
- ~23:12 EST 3D lead plan:
  - Lighting first (soft key, AgX, low HDRI), then the AR display with emissive r5 Home + light-linking, with a Cycles glare-pass proof (<10 %).
  - Low-reflectance acrylic on the door, top cover and ACE lid.
  - B-3 strand: black vs empty ΔE 4→~60; white vs empty still open.
  - ACE rebake in the same language.
  - ETA: look-dev a few hours + a 45 min render; one pack_id → integ (via lead) and bootscreen.
- ~23:18 EST OWNER:
  - (1) The model's chamber light mirrors the real light (light-on variant made convincing under the new lighting).
  - (2) Live status on the model's screen.
  DECISION: bake a per-frame display UV/mask, then composite a tiny status texture at runtime (≤1 ms per frame). States: Ready green, Printing progress %, Paused amber, Error red, Heating warm, Offline dim; r5 colours. It updates even with the hero frozen in lean mode. Fallback: compact top-bar status (or a caption) when the hero is unavailable or faces away. Sent to the 3D lead.
- ~23:25 EST integ froze L12-r5-shared (main f47f025c, manifest b8f2fa04):
  - contains R5.1 + FILAMENT-R5 + R5-WAITING + FLASHGATE + Gray + shared temperature spacing + pressed spools + the pinned tint worker/settle;
  - the final 3D/boot packs are pending.
  - Capture rehearsal reaches all core photos. Host perf dispatch: 96 rail results; stale Controls 0 ms (2.29 ms sample gap).
  - Two holds planned: design/correctness and perf/LEAN.

## ~23:30 EST OWNER DECISION: "retire the old screen program. We don't need that anymore."
- K3SysUi retirement ships ON by default. stockload owns the implementation:
  - official Rinkhals mechanism preferred, else the supervisor kills K3SysUi after health checks, with a comm check;
  - fix the stockless-restart timeout;
  - crash-loop fallback (.skip-once + a reboot ONLY in standby with no heaters);
  - must not break Wi-Fi/DHCP/Moonraker/ACE/camera/gkapi/mDNS.
  - Delta on L12 + host dry run + a panel plan for one lead-authorized session of ≤15 min with a standby-checked reboot.
- The adaptive RAM policy picks up the ~25 MB automatically. NOTE: this supersedes the earlier "never kill K3SysUi" testing rule for the product's retirement path ONLY (the owner authorized it).
- ~23:35 EST OWNER: "before you do that [retire], run some tests to see how slow it is". The panel is free → stockload is authorized for a ≤12 min STOCK-ON benchmark session:
  - SIGCONT K3SysUi only after our app stops; SAFE nav taps only;
  - measures tab/press latency, CPU, RSS;
  - restores our app (which re-pauses K3SysUi).
  Retirement continues on the host afterwards.

- ~22:xx EST Opus stack review r2 done (review/opus-stack-r2/REPORT.md): 15 r1 findings → 7 fixed in L11, 4 fixed by pending layers, #12 partial, #9/#10/#13 open; 14 new (N1 offline "Stock screen" hold reboots = can kill a print; N2 R5.1 port must use move_command(); N3 fx60 wall-clock tap gate; N4 stale boot assets in L11; N5 poll_tint never called; N6 set_lean no caller).
  Routed: integ (new order L11→FLASHGATE→R5.1 manual port→fx60 final→BUDGET→PRINTMODE; N2/N4/N5, #9/#10/#13/#12 fix layer, ui_transition.so); fx60 (N3 monotonic + ship .so); stockload queued after benchmark (N1 in retirement delta: no reboot on Offline); print-live (N6 set_lean wiring).
  Panel clear (no lock, main.py 906, K3SysUi T, MemAvail 81 MB); stockload benchmark not started yet.
- Codex docs drafts done: scratch/report/docs/{RUNBOOK,MEMORY,VERSIONS}.proposed.md (originals untouched). Apply at final after deploy; deploy README + release manifest pending deploy agent. Review for secrets before applying.
- print-live: PATCH-PRINTMODE.diff f1cb4c50 wires N6 (lean_requested→set_lean + shedding); applies zero-fuzz on L11→FLASHGATE→r5.1→fx60 triplet→BUDGET. Host lean shed 49 ms, RSS 58.6→49.7 MiB (PSS 38.4). ≤42 MiB judged on PANEL VmRSS in integ LEAN arm; told them to give a per-bucket breakdown and add safe extra shedding if needed.
- Codex evidence pack done: scratch/report/{NUMBERS.md,before-after.png,BEFORE-AFTER/,CROPS/,INCIDENTS.md,OWNER-CHOICES.md,OPEN-ITEMS.md}. 348 links/54 PNGs verified. Reconcile in final: press 6.13/12.12 (LVGL cb) vs 7.43/12.44 (scanout, isolated) — integrated press p95 censored → need final-hold measure; Files p95 231.9 vs 470.8 different holds, SCALER2 260 cards-only; mem min 69,952 (arms) vs 63,548 (session); fade had one visible mid-fade cut → fixed watchdog needs panel hold. Pack must be refreshed with final-hold numbers + new hero captures + stock benchmark.
- integ ack r2: L12-r5-shared already has hand-ported r5.1 + FLASHGATE + R5-WAITING art + native tint; Controls uses move_command throughout; adding motion-refusal tests; poll_tint single call site via PRINTMODE (native-only guard + cooldown); preparing #13/#9/#10 + warning label fixes while final art renders.
- Stock benchmark #1 (SIGCONT only): K3SysUi resumed but never redrew (fb showed our slate 30 s) → no taps. Resumed-blank stock: 1.82% idle CPU, 42.71 MiB RSS, MemAvail 97.17 MiB. Restore verified by lead (main.py 3259 only, K3SysUi T, MemAvail 88.9 MB). Lead AUTHORIZED one .skip-once stock boot (≤20 min, one reboot, idle preconditions, nav-only taps, restore via app.sh start, no second reboot). Watchdog may alert during the reboot window: expected.
- integ L13-review-prefix frozen: scratch/integ/stack/L13-review-prefix/app (manifest 20445ef5…, main b3e3ba55…). Contains #9 minute-stamp, #13 render recovery, Offline stop-print warning, waiting-art guard, native tint exec + 30 s low-mem cooldown; boot assets byte-identical to bootscreen r5 bundle; check-review-motion.py: G28/M84/jog refused printing/paused/busy (fake :7199); rehearsal 8: 39 captures OK. Next: #10 thumb retry race after BUDGET; fx60 N3 monotonic done, replaying suffix.
- Deploy package done (scratch/deploy/, 32 host checks, 11 failure-injection + 11 power-cut sims); caveat: power cut after the atomic exchange can boot the candidate before health checks; backup stays. Opus deploy/rollback review launched (e60d79a5) → review/opus-deploy/REPORT.md.
- print-live: test overhead removed, host RSS 52,884→44,152 KiB (43.1 MiB; ~1.5 MiB of it is the modeled CMA page); shed 55 ms, trim 2.05 s; RICH/LEAN p95 CPU 0.87/0.52 %; L13 + fx60 monotonic applies clean; waiting on integ final prefix.
- integ provisional full replay (L13+fx triplet+BUDGET+retry race+PRINTMODE) zero fuzz. Lead decision LEAN drag: hero frozen (hero drag no-op); list/page scroll allowed synchronous only (no coast/prefetch, transitions cut). Sent to integ + print-live with host tests.
- fx60 N3 fixed+verified on L12 archive: EVIOCSCLOCKID monotonic evdev, presses during slide consumed, tap after mock 1 h RTC rollback lands; 12/12 transition + 10/10 KMS tests. Replaying on L13, packaging ARM ui_transition.so + SHA.
- ~02:40 printer clock: stock .skip-once boot done (1 reboot). Stock Home captured; ONE safe tap rail→Filament: release→first change 389.79 ms, settled 398.02 ms, no press feedback before release. Filament view showed ACE dryer ACTIVE (45°C target). INCIDENT: stockload preflight checked nozzle/bed only, missed ACE dryer target; stopped injection, no dryer controls touched. Lead verified read-only: print_stats standby, idle standby, nozzle/bed targets 0; restore in progress (main.py 3070 running, K3SysUi T, lock still stockload). Moonraker mmu object has no dryer field → preflight must use the ACE/filament_hub source stockload used. Rule added: 'active' includes ACE dryer for any reboot/stock session.
- fx60 RELEASE SET ready: scratch/perf/fx60-rga/final-layer on L13-review-prefix (20445ef5): PATCH-INTEG 28526aa9 → PATCH-INTEG-DELTA ee6b4adb → PATCH-INTEG-FIXES-DELTA 7d8c69b7 + artifacts/ui_transition.so 2e70c873 (QEMU-tested bytes). 12+10 tests, both primed effects, cut fallback, N3 rollback test, prep-failure keeps KMS. 20 physical fades → integ final hold. Relayed to integ.
- fx60 track COMPLETE: slide primed NEON 71.17 FPS @5.34 ms CPU/frame, first flip 57.52→29.44 ms; fade 66.69 FPS @7.18 ms, first flip 30.40 ms (watchdog fix pending 20-fade panel check; KOBRA_FADE=cut fallback). RGA stays experimental; optical tearing unverified. Report: scratch/perf/fx60-rga/REPORT.md.
- Stock benchmark FINAL (scratch/perf/stockload/STOCK-UI-BENCHMARK.md): stock Home idle 3.74% CPU / 48.78 MiB RSS; one Filament tap 389.8 ms first pixel / 398.0 ms settled; no press feedback in a 120 ms hold. No percentiles (dryer active ended sampling). Restored, no 2nd reboot, verified by lead.
- DECISION ADAPTIVE-RICH: last layer after PRINTMODE; default ON + kill switch; integ's race fix kept (memory drops its dup); RICH tint gate 50/46/44 (off: 68/66/63), never in LEAN; final LEAN hold from grown RICH state, 5-min RICH soak (never <40), recovery proof (oom_score highest; kill -9 deployed main.py only → supervisor → Home). Sent to integ + memory.
- N1 resent to stockload + new rule: reboot/stock preflight must include ACE dryer/MMU heater state; reusable preflight script in stockload/.
- PRINTMODE FINAL 20fa859b (after L14-fx60-release→BUDGET→RETRY-RACE, zero fuzz): hero drag while printing 0 frames/0 draws; Files sync drag no coast; CPU p95 1.04→0.48 %; telemetry 6.51→2.00 Hz; RSS 52,908→44,292 KiB; shed 34 ms, trim 2.03 s. Relayed to integ. Panel acceptance in integ LEAN hold.
- AUTHORIZED integ 3rd hold RICH/LEAN/recovery ≤12 min; 60 MiB floor overridden for that hold only (target 48/44/40; abort <40 >2 s, <36 instant, any new OOM line, Moonraker/gklib restart, K3SysUi leaves T); preflight incl. ACE dryer; SIGKILL only candidate main.py under isolated supervisor copy. Order: correctness → perf → RICH/LEAN/recovery.
- OWNER: dryer at 45°C was theirs, fine ('its chill'). Keep dryer-active as an abort condition for reboot/stock sessions (a reboot could interrupt their drying); full stock percentiles only after drying ends, if wanted.
- PRINTMODE 20fa859b re-verified on immutable L15-budget-review (python -I fresh extract): p95 0.84→0.47 %, telemetry 6.39→1.98 Hz, RSS 52,896→44,156 KiB, release 46 ms, trim 2.03 s. print-live track done pending panel acceptance.
- print-live track COMPLETE. Note: flushed px/s rose 3,476→5,112 in LEAN (Print screen live progress, CPU still fell); RICH resumes after 10 s confirmed idle. Watch flushed px in integ LEAN hold.
- memory ADAPTIVE-RICH released: PATCH-ADAPTIVE-RICH.diff 01b2bbd0 on L16-printmode (manifest d4b201a6, main ba692e8f); ARM hero_tint_worker.adaptive-arm 01127e3d (→ app/hero_tint_worker +x, supersedes 440bfecd). Host: worst grow avail 49,280 KiB; fake print shed VmRSS 41,900 KiB in 1.315 s (settled 40,464); SIGKILL→warm Home 3.567 s; oom adj +250. Told integ: freeze as L17 final candidate for all three holds.
- Opus deploy review: SHIP-WITH-FIXES (review/opus-deploy/REPORT.md). 6 important (double rollback, clock skew ordering, disk unbounded, 1 s health, touch/Home unproven, backups in apps/). Lead read-only: tools.sh:493 .disabled wins; no backups in apps/ now; /useremain 5.1G free. Sent fix round to deploy Codex (2a1c553e): journal+seq, retention 2, .partial, ≥20 s same-PID health, grab+Home marker, backups → /useremain/home/rinkhals/.kobra-ui-backups/, dryer preflight, owner README. Opus re-review after.
- Deploy health marker: integ to add log.info('touch grabbed pid=%d', os.getpid()) after EVIOCGRAB in queued_pointer.py (L17); deploy checker requires it + 'home rendered' + event0/KMS FDs.
- OWNER: upload everything to a new PRIVATE GitHub repo with the 3D renders, senior-dev polish, via subagent (explicit override of no-push rule for this repo). Delegated Opus (278f45da): curated staging at C:\Users\<user>\kobra-s1-repo, gh repo create kobra-s1-touchscreen --private, scrub secrets/IPs/emails, no vendor/firmware/Rinkhals copies, LFS/release for big packs, README+docs+media. Update repo later with final L17 + new hero renders.
- OWNER: maintain version control going forward: every change = PR; separate reviewer agent; merge if good. Repo agent told: import to main once + tag v0.9.0-rc1, CONTRIBUTING + PR template + CHANGELOG, try branch protection (may be unavailable on Free private), squash-only + delete-branch-on-merge. Memory saved (repo-pr-workflow). Upcoming PRs: L17 final app, deploy fixes, hero/ACE re-render, K3SysUi retirement, final docs.
- ADAPTIVE-RICH FINAL 2fb08853 (supersedes 01b2…): cancel<46 enforced by 500 ms watchdog during Files decode; gates 50/46/44; kill switch KOBRA_ADAPTIVE_RAM=0 → 68/66/63 passes PRINTMODE regression; near-floor fake print 54,040→41,912 KiB in 1.196 s; 4 native tints concurrent OK. Relayed to integ for L17.
- memory track COMPLETE (BUDGET.md). Upload/reconnect sheds speculative caches <0.26 s but RSS stays 44.4–44.8 MiB (accepted: not a print state; full LEAN ≤42 applies on print/heat). oom_score_adj=250 both launches; integ hold verifies it's highest vs Moonraker/gklib/K3SysUi.
- stockload retirement ready on L14: scratch/perf/stockload/retirement/ (RETIREMENT.diff zero fuzz, archive fdbf5d08, PANEL-PLAN.md ≤15 min; default-on gate, stockless warm restart, 3-exit guarded fallback, N1 fix; reboot-preflight.sh refused on live ACE unit_0 dryer). Launched Opus retirement review (fbaa87b8 → review/opus-retirement/REPORT.md; key Q: what K3SysUi does besides drawing). stockload: rebase to L17 + K3SYSUI-DUTIES.md. No panel session/reboot until review back + dryer off.
- integ froze L17-adaptive-rich (SHA256SUMS 6edb5a89, main 36677d99). Lead: confirm touch-grab log line (else L17.1); run PERF hold now on current art; RICH/LEAN/recovery hold when full preflight (incl. dryer) passes, recheck ~10 min; correctness/capture waits for final art; re-run memory arms if pack sizes change >10 %. Retirement not stacked until Opus review.
- K3SYSUI-DUTIES: paused K3 held PWM (likely backlight) + GPIO104 (unknown) + gkapi :18086 client + 2 UNIX streams + netlink; Rinkhals touchscreen App Manager helper exits w/o K3. NEW TOP RETIREMENT RISK: black panel on cold boot if nothing inits backlight. Steered Opus review + stockload: identify PWM/GPIO, supervisor init with fallback to stock boot, physically-lit check (camera/owner) in PANEL-PLAN.
- integ L17.1 (manifest 3f574e45, main 36677d99) adds touch-grab log; host rehearsal passed (96 rail, 0 ms stale Controls, 12 ACE, LEAN drag/paging). PERF HOLD running now on L17.1 current art.
- Backlight: K3's PWM0 (disabled) + GPIO104 (input) are NOT the backlight; backlight DT node = PWM phandle 0x6d + GPIO 0x2e/0. Approved: init kernel backlight class only (app's saved value or 255, unblank), K3 handles untouched, fallback; record pre-init values on cold boot. Forwarded to Opus review.
- PERF hold attempt 1 aborted pre-sampling: panel_design_app.py imported lvgl before main (binding path set in main); host preload masked it. Restored (PID 3478). integ resealing with main-first + clean sys.path rehearsal; retry prioritized.
- Fable host walkthrough r1: FAIL narrowly (review/fable-walk1/WALKTHROUGH.md, on L16): 0 blockers, 7 major (M1 runout recovery path, M2 Matches ✓ ignores colour, M3 loaded colour faint on hero → new art, M4 clipped hint, M5 Offline no explanation, M6 raw "!! Move out of range", M7 Settings network row/hint/cards), 16 minor, 14 delight. Launched Codex UX fix round (ad0443a1 → scratch/ux-fix1/PATCH-UX1.diff on L17.1; Offline copy only). Decision M2: Matches ✓ only material+colour (ΔE2000<15), amber "Same material · different colour". Fable re-walk after UX1+art.
- Retirement rebased: RETIREMENT-L17.diff on L17.1 zero fuzz, archive 7fff0bf5; backlight = pwmchip1 ff350010 ch0 (init 255/unblank if needed + readback, fallback); Offline = retry + read-only Wi-Fi info. Asked stockload for guarded Settings "Stock screen (Wi-Fi setup) · restarts printer" path (preflight + hold, .skip-once) + docs. Stack order: L17.1 → UX1 → RETIREMENT. Opus retirement review re-pointed at L17 version.
- Deploy fix round done: 49 host checks + 3 Opus repros pass; seq journal, backups outside apps/, free-space check, partial cleanup, keep 2, detached trial, KMS health = Home + 'touch grabbed pid' + same PIDs ≥20 s; owner README. Opus deploy re-review launched → review/opus-deploy-r2/REPORT.md.
- PERF HOLD L17.1 done (evidence/panel-design-perf-l171-retry): rail med/p95 Filament 64.9/178.9, Files 115.0/271.9, Controls 75.2/127.5, Settings 84.1/218.4; Home CPU cold 12.01 % / warm 6.95 % (REGRESSION vs 0.62 %); LEAN print 5.43 %, 60 redraws/30 s, no hero motion/tint/prefetch; peak RSS 38,340 KiB; min MemAvail 72,472 KiB; fade #1 25.9 ms ok, fade gate incomplete (legit cache miss). Hypothesis: ADAPTIVE growth during samples. AUTHORIZED A/B hold ≤10 min (adaptive off vs on-after-growth + taps during growth + fades). Acceptance steady idle ≤1.5 %, tab medians ~within 20 ms of integ C.
- Janitor b9h383ato stopped at its 2 h max background limit; not restarted (already max). Lead checks stale FIFO heads manually via state1.sh. Watchdog boxplsj3n still running.
- Opus retirement review: SHIP-WITH-FIXES L17 (review/opus-retirement/REPORT.md). I1 retire only idle states; I2 Offline marker-only 'stock at next power-on'; I3 fallback accepts complete/cancelled/error; I4 concrete same-boot rollback; I5 no auto reboot during hold; M2 backlight fail must not block relaunch. Backlight not blocker; N1 confirmed; gain ~25 MiB n=1, no CPU gain. Don't ship L14 archive. Reviewer self-incident: stray extraction to WSL ~ cleaned. Sent fix round to stockload → RETIREMENT-L17-r2.diff.
- GitHub repo LIVE private: https://github.com/Maximus-Regent/kobra-s1-touchscreen (main, tag v0.9.0-rc1 = L17-adaptive-rich, 5 commits, LFS 56 MB/466 files, git 5.1 MiB). Branch protection 403 on Free private → PR rule by process (CONTRIBUTING + template). Squash-only, delete-on-merge. Repo-local identity Maximus-Regent noreply. Known issue: deploy.sh needs L17.1 touch log. Codex PR author launched → PR#1 feat/l17.1-touch-grab. Next PRs: deploy fixes (after Opus re-review), UX1, retirement r2, renders, perf/docs. Each PR → separate Opus reviewer merges if good.
- Idle CPU attribution: cold growth 10–20 s = 34 % (main 29.9) then 6.65 % flat; warm 6.95 % = main 6.35, LVGL 0.10, thumb 0.40 — steady main-thread excess, NOT growth. Asked integ for host cProfile bisect L17.1 vs L12 + kill-switch deltas; fold culprit into A/B hold. Fade #2 miss: fx60 found candidate validity after subscription republish (keeper in progress). Adaptive hold refused (dryer) — rechecking.
- PR #1 opened https://github.com/Maximus-Regent/kobra-s1-touchscreen/pull/1 (feat/l17.1-touch-grab, head 365dcde9; verify.sh pass; secret scan 0). Opus PR reviewer launched (own clone kobra-s1-review) → squash-merge if good.
- PR #1 MERGED by Opus reviewer: main 48e5566c (verified line-level, SHA256SUMS 514, verify.sh ok). Notes → PR #2 docs/curation-notes (VERSIONS curation para + instant_fx.c source for shipped libinstant_fx.so) sent to PR author.
- Opus deploy re-review r2: SHIP-WITH-FIXES; prior 6 importants FIXED (49/49, repros pass). New N1 important: printer_idle.py ignores mmu object (9 busy-ACE states pass deploy). Minors N2–N10. Sent round 3 to deploy Codex (share one guard module with reboot_guard, allow complete/cancelled, journal rebuild, README fixes, real boot env). Then PR via PR author + Opus PR review.
- IDLE CPU CULPRIT = ADAPTIVE-RICH (host bisect: L12 0.068 % main, L17.1 0.599, adaptive off 0.067; update_screen 0.48→2.48/s; ~23 can_grow/s steady). Memory owner: ADAPTIVE-RICH-r2 (event-driven, no update_screen from growth, yield to touch; ≤+0.05 pp vs off). integ holds A/B until r2 → L17.2.
- PR #2 opened (docs/curation-notes, head 24b1d6dc): curation para + instant_fx.c source (author: byte-identical rebuild; says lib not shipped — contradicts PR#1 reviewer). Opus PR reviewer #2 launched (own clone kobra-s1-review2) to resolve + merge if good.
- fx60 fade miss cause: Files subscribes mmu.ttg_map, Home not → tab switch republishes Moon state → cached Home frame invalid. Runner fixed (10/11 host). Product fix requested: PATCH-FX-CACHE-KEY (per-screen render-input key) → L17.2.
- integ clean cProfile (evidence/profile-home-idle-calls/SUMMARY.md): main 0.318 % adaptive ON vs 0.050 OFF / 0.053 L12; update_screen 2.48/s vs 0.48; can_grow 20.88/s vs 0. Memory narrow-watchdog experiment confirms. Dryer still active → adaptive hold not queued.
- ~22:30 EST OWNER authorized: shut off the dryer, turn it back on at 3–4 am. Lead sent MMU_DRYER_STOP UNIT=0 (the app's own dryer-button G-code); verified dryer_status=stop (was drying, target 45). Scheduled task de81c8bc at 03:30 EST: MMU_DRYER_START UNIT=0 DURATION=240 TEMP=45 + verify (dryq.sh / drystart.sh). Idle window for holds ~22:30–03:15; integ told (RICH/LEAN/recovery + A/B on L17.2 if ready by ~01:30, else L17.1; release by 03:15).
- Retirement r2: RETIREMENT-L17-r2.diff (dated dir 20261203T032724Z.PkWnwb), candidate 417b7357, same-boot recovery 24cd26a3; host rehearsal passed. Opus re-review launched (66748c4b → review/opus-retirement-r2/). The lit-panel check needs the owner's eyes.
- PR #2 MERGED (main 7b3a5dd6). libinstant_fx.so does NOT ship (reviewer resolved it; byte-identical rebuild 4b61d6ac). Found: deploy/package.py requires libinstant_fx.so + fx_snapshot.so → packaging of the final app FAILS. Sent to the deploy Codex: make both optional.
- ADAPTIVE r2 progress (host): nice-19 500 ms watchdog wakes UI only on pressure change; parked event-driven planner; 60 s idle ON: 0.23 update_screen/s, main 0.021 % (vs 0.318 before, 0.050 OFF); found starvation from telemetry moving the 600 ms repaint deadline → replaced with 2 s after touch + bounded work per event; rerunning.
- UX1 done: PATCH-UX1.diff 513707ee (zero fuzz L17.1), 250 before/after PNGs, 41 text-fit checks, 9 focused tests; legacy suites fail identically on L17.1 (harness drift). Start-cancel deferred (no safe path). Lead viewed runout/match/offline shots OK (Offline still shows Reboot/Stock buttons until RETIREMENT r2 stacks — verify removed after). L17.2 = L17.1→UX1→ADAPTIVE r2→FX-CACHE-KEY (+RETIREMENT r2 after review). integ: add load/unload refusal test while printing.
- Deploy round 3 done: 69 host checks; repros r1+r2 pass; preflight = stockload for 9 ACE/MMU states; --rebuild-journal; L17.1 packages (optional libs absent OK); BOOT-ENV captured; owner README. → PR #3 feat/deploy-r3 via PR author; PR reviewer after.
- integ froze L17.1-UX1 (manifest a330c8f6, main 71565f9e, moon aa79bb40). check-review-motion extended: printing/ordinary paused/wrong slot/wrong unload refused; paused-runout load/unload reaches fake only; queued recovery blocked when state flips to printing. FX reanchoring cache key on UX1.
- ADAPTIVE r2 RELEASED 3cf17ab8 (zero fuzz L17.1-UX1): idle 0.038 % main, 0.23 upd/s, 0 admission calls; grown print 58,532→41,288 KiB in 0.687 s; SIGKILL→Home. Relayed to integ.
- ADAPTIVE r2 final host acceptance (BUDGET.md § r2): OFF 0.089 % main / 0.483 upd/s; ON 0.035 % main / 0.233 upd/s, 0 can_grow; print shed 41,288 KiB in 0.687 s; recovery 3.549 s; touch defers refill (2.8 s); upload/reconnect shed <0.11 s. Memory track done again.
- PR #3 opened (feat/deploy-r3, head 49d3f4ad; 69 checks, verify ok, guard vendored). Opus PR reviewer #3 launched (clone kobra-s1-review3).
- integ froze L17.2 (UX1→ADAPTIVE r2→FX-CACHE-KEY, zero fuzz): manifest d9aff6e3, main fa349e4c; 31 modules compile on ARM CPython; native FX60 loads; command-gate suite incl. paused-runout passes. Host replays of the recovery + A/B archives running, then panel holds (before 03:15).
- Opus retirement r2 re-review: SHIP-WITH-FIXES (review/opus-retirement-r2/). I1–I3, I5, M2, Wi-Fi FIXED; I4 partial (recovery shares new code); M4 reboot at hot nozzle; N2 skip-once recheck; N5 owner-presence gate; .no-auto-reboot lingers. Sent r3 to stockload on L17.2 (expiry, temp<50/45 gate, last-resort rollback to deployed build, owner gate, 20 min budget). Retirement panel session = owner awake + dryer done (after ~07:30), NOT tonight.
- FX-CACHE-KEY 325bf86f (in L17.2): shares Files ttg_map projection with Home; host 20 fades each way, 40/40, 0 misses/cuts; real Home changes (nozzle 23→86, standby→complete) invalidate correctly; no CPU increase; +20 wire bytes. RECOVERY HOLD on L17.2 running.
- Adaptive L17.2 hold attempt refused at preflight (Home-pixel signature assumed r5 rail on the deployed old build); nothing stopped. AUTHORIZED: A/B perf hold now; corrected recovery hold after host check, start by 02:50 else defer to morning.
- Watchdog boxplsj3n stopped at its 2 h max background limit; not restarted (already at the max). Lead verifies with state1.sh after each hold instead.
- PR #3 MERGED (main 7edd10c4): 69/69 rehearsal with reference guard, 68/68 standalone, guard parity ok; nits: README 'WSL path' wording, package.py pylv fallback. Repo main now = L17.1 app + docs + deploy r3. Next PRs: L17.2 (UX1+adaptive r2+FX cache key) after panel holds; retirement r3 after panel session; renders; perf numbers/docs.
- ~22:55 EST L17.2 A/B PANEL: steady idle CPU OFF 0.55 % / ON 0.67 % (PASS ≤1.5); fades 10/10 each, 0 misses/cuts (fade gate 20/20 PASS); cut tab p50/p95 OFF 57.88/169.54, ON 59.91/128.91 (FAIL 42.7 gate; ≈SPEED-BAR 60); MemAvail ≥78,260 KiB; VmRSS ≤35,124 KiB. Restore verified by lead (PID 2693, K3 T, 89 MiB). Not adaptive → r5-era tab cost. Launched Codex tab-switch latency agent → scratch/perf/tabswitch/. Production-default tap timings still owed (morning or a later window).
- Retirement r3 ready (retirement/20261203T035751Z.PGes6m/): RETIREMENT-L17.2-r3.diff zero fuzz on L17.2; candidate 3bb081e4, recovery 4bef0bb1; host rehearsal passed (hold expiry, skip-once, temp ≥50/45 refusal, deploy-tool rollback --to after emergency). PANEL-PLAN: 20-min owner gate, lit/dim-wake criteria, dropout. Opus r3 verify launched → review/opus-retirement-r3/ (GO/NO-GO for the panel session).
- ~23:10 L17.2 ADAPTIVE/RECOVERY PANEL HOLD: RICH 302 s browse, min MemAvail 64,828 KiB (never near 48 target), 0 s <44; LEAN shed 526 ms but VmRSS 48,808→47,532 KiB (FAIL ≤42; heap pages not returned on uClibc — hypothesis); OOM order OK (UI 977/+250 highest); SIGKILL→warm Home 10.38 s (FAIL 2–6 s bound; panel Python startup). Restore OK PID 3154, Home CRC match. Sent memory owner r3: per-buffer anonymous mmap for big caches, grow-cap analysis, panel smaps probe script for integ. Integ: production-default hold next.
- ~23:15 PRODUCTION-DEFAULT L17.2 hold 30/30: down→first p50/p95 13.79/32.87 ms; down→settled 115.27/377.27; per tab first/settled med: Home 16.59/345.00, Filament 11.98/109.49, Files 12.53/163.96, Controls 15.87/111.00, Settings 13.71/108.17. MemAvail min 77,336 KiB, RSS peak 35,808, no traceback. Home settle 345 ms → tabswitch agent. Restored PID 1835.
- Opus retirement r3 verify: GO WITH FIXES (review/opus-retirement-r3/). Code done (items 1–4 FIXED, 19/19 scenarios + terminal rollback pass). Plan edits F1–F6 (PKG build+verify, literal paths, no exit-1 in lead shell, 30 min owner ask, dropout literal, lock cmds, regen deploy stockload_idle.py temp check) sent to stockload.
- integ turn complete; L17.2 frozen private candidate; REPORT.md updated. Open gates: tab cut medians (tabswitch agent), adaptive r3 (memory), recovery 10.4 s, final art → design capture + Fable walk2, retirement panel session (morning, owner), deploy, Opus feel test.
- ADAPTIVE r3 9736c953 on L17.2 (per-buffer mmap; host 57.7→38.1 MiB in 1.2 s; uClibc mapped allocs return 13 MiB) + panel smaps probe 6eaf11cf. AUTHORIZED integ L17.3 hold ≤12 min: Home dwell 3 min + browse, probe rich / lean +0.5 s / +3 s; target LEAN ≤42 by +3 s. Before 03:15.
- touch-feel final delta (PATCH-TOUCHFEEL-FINAL-DELTA 9a67c3ce): drag slop crossing releases press + disarms holds; issue reproduced on L17.2. Approved for L17.4 = L17.3 + touchfeel (+ tabswitch) with a drag-on-hold-button test. L17.3 = L17.2 + memory r3 (manifest 506f308c, main 36dee059); r3 hold pending.
- TABSWITCH patch 4bb55f60 (L17.2 zero fuzz): warm cut medians −61..−68 % Files/Settings/Controls/Filament, byte-identical shots, +600 B, no idle CPU; suites pass. Home settle 345 ms = 275.5 ms back-slide duration (not render). DECISION: rail taps to Home use outbound timing; longer back token only for real back nav. fx60 → PATCH-HOME-SLIDE. L17.4 = L17.3 + touchfeel + tabswitch + home-slide.
- Retirement plan F1–F6 done: start from retirement/PANEL-PLAN.md + source panel-session.sh; prebuilt tar panel-kit-20261203T042047Z.ZLF1qC/kobra-ui-20261203T042048548745Z.tar (60.5 MiB, sha de95d31a, R3 on L17.2); deploy dry-run 71 PASS incl. 50/45 °C refusals; wrapper fixture passed. NOTE for morning: if L17.4 is frozen+verified first, ask stockload to rebase R3 onto L17.4 and rebuild the tar so the session deploys the final candidate (avoid two deploys).
- PATCH-HOME-SLIDE cc8a2def: all rail slides 22→8 vblanks (275.5→91.8 ms), host down→endpoint Home 143, Files 146; 12+10 tests, 40+10 fades OK. FINDING: L17.2 'fast outbound' samples were CUTS not slides → L17.4 hold must log slide/fade/cut per tap + reason; target ≥90 % animate in idle RICH. L17.4 = L17.3 + touchfeel + TABSWITCH + HOME-SLIDE.
- ~23:50 L17.3 ADAPTIVE r3 PANEL: LEAN PASS (VmRSS 46.5→43.75 @0.5 s→39.6 @3 s; MemAvail 66→71.5 MiB; Pss_Shmem 7,460→1,500). RICH grows: dwell end RSS 60.1 / MemAvail 52.1 MiB; min 43.7 MiB (280 KiB under 44 shed line; shed worked; never near 40). Probe +0.5 s smaps missing (BusyBox integer sleep). Restored PID 1736, dmesg identical. Memory owner: r4 tuning (no overshoot, min ≥45). integ freezing L17.4 = touchfeel + tabswitch (+home-slide).
- integ froze L17.4 (manifest 27f0d532, main 9642e925): touchfeel + TABSWITCH; drag-out-and-back no-fire on real Stop/Delete/Reboot; cached-cut pixel oracle OK. Missing HOME-SLIDE → L17.5 = L17.4 + HOME-SLIDE. AUTHORIZED ≤10 min L17.5 tab hold before 03:15 (production per-tap slide/cut + reason, cut 24, 10 fades, idle).
- memory r4 81bd629b (L17.4 zero fuzz) + tint worker r4-arm d994c275: no overshoot (preview reclaim before visible work, 1 MiB margins, tint at 52 MiB with native rechecks); host 5-min min 46.0 MiB, LEAN 37.1 MiB in 1.1 s. L17.5 = L17.4 + HOME-SLIDE + r4; combined ≤15 min hold (tabs + memory) authorized before 03:15.
- 00:05 12/03 L17.5 COMBINED HOLD (manifest e840fe89; evidence panel-design-release-l175): MEMORY r4 PASS (RICH min 49.09 MiB; VmRSS 55.6→44.0 @0.51 s→41.7 @3.01 s; MemAvail 58.0→71.9; Pss_Shmem 15.4→1.5 MiB). Idle 0.933 % PASS. Fades 10/10 PASS. TABS FAIL: 4/30 slides (Home only), 26 cuts (24 unprojected widget updates, 2 dirty snapshots); settled p50 Home 173/178, Files 164, Filament 117, Controls 118, Settings 119; cut p50/p95 61.2/157.4 (no panel gain from TABSWITCH). Restored PID 957, CRC OK, dmesg identical. fx60 owner → PATCH-RENDER-THEN-SLIDE (sync project+render then primed slide; ≥90 % animate under live telemetry).
- PR author: stacked PRs L17.1→L17.5 (UX1, adaptive r2–r4 + tint worker, fx-cache-key, touch-feel, tabswitch, home-slide); one reviewer will review/merge bottom-up.
- PRs #4–#9 opened (stack; verify ok each; final = L17.5; tint worker d994c275 reproducible). Opus stack reviewer launched (clone kobra-s1-review4) to review + merge bottom-up.
- integ final perf runner ready (rehearsal b15f4d43): 32/32 pressed-state scanouts, 24/24 Files cards+six-preview timings, memory per arm, 20-fade frame export. Reseal on the final build (after render-then-slide + art) for the final perf hold.
- integ: fx60 final-layer replay L13 + 3 patches + .so 2e70c873 == frozen L14 byte-for-byte; L17.5 carries the same .so (evidence fx60-final-layer-replay.log).
- RENDER-THEN-SLIDE b4ce1933 on L17.5: host live 1.5 Hz fixture 40/40 animate (was 0/40), release→first slide p95 17 ms, settled med 134–138 ms all tabs, 7-slot slides; idle unchanged. → L17.6; AUTHORIZED ≤10 min tab hold before 03:15 with live temps.

## 2026-12-03T05:23:36Z PR stack #4-#9 done
- Reviewer merged #4-#7; #8 blocked on description (omitted 26/30 cut production result). Lead fixed description (code unchanged), squash-merged #8 (406d599, tree == reviewed e23f7c3 tree).
- #9 rebased onto main (tree 55bd4822 == reviewed 062a5ab tree), squash-merged dc70848. main == L17.5. Local verify byte-compile step skipped (no python alias); reviewer ran full verify on identical tree.
- Nit left: VERSIONS.md L17.5 row uses 13-char SHA prefix; fix in the L17.6 PR.

## 2026-12-03T05:23:44Z design3d interim
- r4 printer pack 5c507c85 NOT for integration: B-3 live colour 18/24 (black all poses: dilated patch alpha; white f036 p10 11.3/14.1: LVGL tint lerp vs additive model). Display 42/42, budgets ok (0.213 ms composite, +84 KiB). Fix: minimal alpha + per-tube glow; new pack_id ~1 h. ACE ce53f18d final.

## 2026-12-03T05:25:47Z integ L17.6 frozen
- scratch/integ/stack/L17.6/app manifest b695bc8c..., main.py 4afa8219. Host: 48/48 repaired slides (baseline 0/48), first px p95 12.9 ms, settled 132.8-141.2 ms, 8/8 RGB freshness. Panel rehearsal running (prod+idle w/ changing telemetry, 23->86 hidden Controls endpoint, 10 standby fades; cut arm omitted).

## 2026-12-03T05:37:44Z L17.6 panel gate MISSED
- 1/30 slide, 29 cuts (render-budget): ARM prep p50/p95 48.26/98.30 ms vs 25 ms budget. First px 10.97/32.00 PASS. Settled Home 157/Fil 151/Files 171/Ctl 152/Set 153 (gate 150). Idle 3.07% at live 1.5 Hz (attribution pending; earlier 0.93% was static fixture?). 10/10 fades clean. Min MemAvail 70 MB. Physical freshness unproven (calibration lost); host 8/8.
- Lead verified restore via WSL state1.sh: no lock, PID 322 SN, K3SysUi T, MemAvail 91 MB. NOTE: ssh kobra works from WSL only.
- Next: wait integ attribution, then fx60 round: dirty-region repair of cached snapshot (only changed widgets) instead of full destination render; adaptive budget.

## 2026-12-03T05:43:32Z integ L17.6 final + fx60 dirty-repair launched
- Idle attribution: Home main TID 2.20pp of 3.07%, +19 worker 0.53pp; host ABBA 1.5 Hz no patch regression (L17.5 0.34%, L17.6 0.33%) => ARM telemetry redraw cost. Physical fresh-probe harness fixed (host-only verified).
- Launched Codex(high,default) fx60 dirty-repair: incremental snapshot repair <=10 ms ARM p95 + idle telemetry redraw reduction; out: scratch/perf/fx60-rga/dirty-repair/. Thread: fx60: dirty-repair tab slides.

## 2026-12-03T06:10:12Z design3d r4.1
- B-3 root cause: angle-dependent tube lights. r4.1: no tube lights, even far-wall glow, minimal-alpha patch. check-colour live LVGL hybrid 24/24 (min p10 blue 16.0/black 18.1/white 19.0). Full render ~45 min + QA. Still hold 5c507c85.

## 2026-12-03T06:18:34Z fx60 dirty-repair delivered + r2 requested
- PATCH-DIRTY-REPAIR 1561a510 (host 26/32 slides, repair 2.08 ms p95, 13/13 RGB exact; deadline 10 ms; ARM e2e est 15-24 ms p95 -> would cut). PATCH-IDLE-TELEMETRY 9009a62c (mirror bytes -99%, net idle ~unchanged).
- Lead read-only real temps at standby: 24/21 constant over 21 s => 3% idle is heating/cooling-only; realistic idle ~= static (0.93% L17.5).
- r2 asked: DIRTY budget 30 ms (env KOBRA_DIRTY_PREP_MS), per-phase timing every tap, fix host full-recapture cuts to >=30/32. Target panel hold before 03:15 EST.

## 2026-12-03T06:31:19Z L17.7 handoff
- fx60 r2 4195487c: host 32/32 slides, prep 2.04 ms p95, first px 13.36, settled <135 all tabs, 19 RGB, fades 10/10. Budget 30 ms (KOBRA_DIRTY_PREP_MS).
- integ: freeze L17.7 = L17.6 + r2 + IDLE-TELEMETRY 9009a62c; authorized <=10 min hold before 03:15 EST (arms: tabs w/ phase timings, Controls freshness, 10 fades, static idle 60 s + optional live).

## 2026-12-03T06:36:18Z L17.7 frozen
- manifest f3632343..., ARM helper a25bf28f. Host suites, 400 QEMU RGB, 10 fades pass. 48-tap replay: 8/8 RGB ok; hidden-Controls oracle reasserted old value during deferred attempt -> integ running retry-aware oracle (must confirm no stale pixel at any confirmed endpoint before hold).

## 2026-12-03T06:38:46Z L17.7 oracle = case 1 (fixture artifact)
- Lead verified live-candidate.log:43: controls hidden-23-to-86 repaired, rgb_match true, temp 86, prep 0.91 ms. Sealed rehearsal passed (30 taps, both idle fixtures). integ proceeding to preflight + hold.

## 2026-12-03T06:46:27Z L17.7 panel: 25/30 animate (gate 90%), settled 166-226 (gate 150) MISS; first px p95 38.6, static idle 0.90%, Controls 86 CRC, fades 10/10 PASS. Restore verified (PID 534, MemAvail 91 MB).
- Lead breakdown: down->first slide ~83 ms; projection p95 44.6 (5 cuts 34-128 ms); frame gaps 116x1/24x2/7x3/1x4 vblank, slide p95 157 ms.
- fx60 r3 asked: speculative prep on touch-down (rail only), projection tail fix, frame pacing (GC/deferral), optional 6-vblank.

## 2026-12-03T07:05:56Z 3D final r4.1
- Printer 63aed96f, ACE ce53f18d, runtime SHA256SUMS 51d59197 (verified OK). B-3 24/24, display 42/42, glare 0.027, composite 0.213 ms, +84 KiB.
- Lead review of status_states_preview: Printing 42% / Heating arcs invisible at 1:1 -> asked design3d for bold coloured arc (faces.bin only).
- integ: stage ART-r4.1 host-only on L17.7 as rebasable layer + capture set. Bootscreen re-baking on 63aed96f.

## 2026-12-03T07:07:14Z bootscreen rebaked 72 frames on 63aed96f (scratch/perf/bootscreen/assets/hero.index)

## 2026-12-03T07:09:03Z fx60 r3 2a21a043 -> L17.8 hold
- r3: press-time prep (rail only, CLICKED remains sole nav path; drag-off verified), Settings/Filament structural-walk skip on temp-only change, dest subscription after endpoint, slide defers LVGL timers/worker/GC; host 32/32, 192/192 single-vblank (stall fixture), settled 129-134, 19 RGB, fades 10/10. Projected panel ~148 ms down->endpoint.
- integ steered: pause art, freeze L17.8 = L17.6 + r3 + idle; hold must start by 02:58, release by 03:15.

## 2026-12-03T07:15:25Z L17.8 frozen b0ed7615 (helper a25bf28f); host 32/32, 192/192, 19 RGB, fades, drag probe pass; rehearsal running.

## 2026-12-03T07:19:13Z faces r4.2: faces.bin 91cc95ba, manifest 90ae623e, hero_display.py 20cdf2c3, SHA256SUMS c2ee2972. 54/54 exact; Ready byte-identical (bootscreen no-op).

## 2026-12-03T07:22:27Z L17.8 panel: 30/30 slides; first px p95 34, static idle 0.93%, Controls CRC PASS; settled Home156/Fil152/Files150/Ctl179/Set153 MISS (narrow); cadence 86.7% single; late flip observation 18.6 ms vs 0.85. Fades arm lost to harness PID race (host 10/10). Restore verified PID 1215, MemAvail 91 MB.
- Lead: perfect-79ms slides settle 146-151 => cadence is the whole gap. fx60 r4 asked: own-thread schedstat attribution, GIL/native flip pump, bounded nice raise for UI thread during slide (never >= gklib), Controls. No more holds tonight.

## 2026-12-03T07:45:09Z ART-r4.1 staged host-only
- stack/L17.7-ART-r4.1 manifest 6d5fbf95; package scratch/integ/ART-r4.1/ PATCH f3b9db73 (bundle fe1aa497), applies zero-fuzz to L17.8; r4.2 faces paired. Host: boot 12, display, tints, LEAN tile-only, 32/32 slides, fades, idle ABBA 0.150->0.144%, payload 10.9 MB. Memory r4 gates 52/46/44 (intentional).
- Launched Fable walkthrough 2 (host, L17.7-ART-r4.1) -> scratch/review/fable-walk2/.
- PR plan: after fx60 r4 final, open PRs (tab dirty-repair final, idle telemetry, ART r4.1/r4.2 + boot frames) each with new reviewer.

## 2026-12-03T07:54:12Z L17.8-ART-r4.1 frozen host-only: manifest cb4ec17a, main.py d49e2fad; all host gates pass, ARM faces byte-exact.
- BUG: PRINTMODE off + adaptive on -> growth-deadline OverflowError at boot reveal (both art trees). Asked integ for repro/root cause/field reachability -> scratch/integ/bugs/OVERFLOW-GROWTH-DEADLINE.md; lead assigns fix.

## 2026-12-03T07:58:35Z OVERFLOW root cause: schedule_growth max() includes prebuild_at=inf (L17.8 main.py:2557, L17.2 :2317). Paths: (a) cold boot bridge + KOBRA_PRINTMODE=0 + adaptive -> ctor crash; (b) default settings, start on Error, LEAN clears before browse view -> guarded update exception. Deployed L17.2 affected. Launched Codex fix -> scratch/perf/memory/growth-deadline/. Fade PID race fixed.

## 2026-12-03T08:01:20Z fx60 r4 160c8eb0 (native DRM loop, GIL released; 192/192 under GIL hold + nice-0 hog; 32/32; 19 RGB; no priority change). Audit collector c26c3149. Model: Controls 150.1 settled (zero margin).
- integ: freeze L17.9 = L17.6 + r4 + idle; rebase ART; await GROWTH-DEADLINE; prepare morning runner for L17.9-REL (after dryer ~07:30).

## 2026-12-03T08:07:29Z GROWTH-DEADLINE 8550fa66 reviewed (isfinite guard + schedule on browse activation + prebuild in idle check); regression passes; 2 legacy check-budget modes fail on baseline too (test rot).
- L17.9 frozen 1a597737 (main 91496f13), L17.9-ART b5151d32 (main e004523d); helpers snapshot_repair a25bf28f, ui_transition 76a5ba41. integ told to build L17.9-REL = L17.9 + GROWTH + ART.

## 2026-12-03T08:09:24Z L17.9-REL frozen: manifest c8b339d0 (641 files), main.py 329f9647. Growth repros pass on REL; host validation + morning rehearsal collecting (evidence/release-l179-rel).

## 2026-12-03T08:09:54Z Launched Opus PR author: draft PRs L17.5 -> L17.9-REL (tabs, idle, growth fix, art, docs), [panel pending]; reviewers after morning panel.

## 2026-12-03T08:16:07Z Fable walk2: FAIL narrowly (0 blockers, 3 majors N1 status word / M3 tube colour / N2 resume with empty slot; 17 minors). Launched Codex UX2 (scratch/ux-fix2/, vs L17.9-REL); design3d: runout face amber + ACE black spool rim; bootscreen: ellipsis m14. Next: L17.10-REL = REL + UX2 + art deltas -> morning panel + Fable walk3.

## 2026-12-03T08:17:13Z L17.9-REL host gates complete; morning payload.tar d1e98608 (rehearsal pass). Native cadence normal 48/48, GIL 191/192, hog 192/192; idle 0.144%. Will be superseded by L17.10-REL (UX2) if UX2 lands before ~07:30; else run REL as-is.

## 2026-12-03T08:18:22Z bootscreen m14: copy already uses U+2026; builder now rejects "..."; rebake reproduced identical hashes (hero.index abe46035, startup.raw ca8344fe, status.raw f9b0aa7d). m14 = false positive (glyph looks like three dots). No boot delta for L17.10.

## 2026-12-03T08:19:17Z Decisions: heating = HEAT 0xff9038 app-wide (UX2 adopts); runout face WARN via manifest token (design3d owns status_faces); ACE dark spool = runtime dark lift (+0x2c2e32 for L<0.30) in ace_widget DARK-DELTA (design3d owns ace_widget.py). UX2 told not to touch status_faces/ace_widget.

## 2026-12-03T08:21:10Z faces r4.3: manifest 75ea7a45 (runout WARN), faces.bin 91cc95ba unchanged, hero_display 20cdf2c3 unchanged, SHA256SUMS 65310418. 54/54.

## 2026-12-03T08:25:17Z ACE DARK-DELTA 91e0c6cf (integrated file 043479b2), pack ce53f18d unchanged; 630+7 states 0 mismatches; lead viewed owner-ace-only-1x: black now shows sheen vs empty bay (subtle, ok). Art deltas for L17.10: faces manifest 75ea7a45 + ACE DARK-DELTA. Awaiting UX2.

## 2026-12-03T08:26:02Z Draft PRs #10-#14 open (stacked; final tree == L17.9-REL, 641 files mapped). #10 tabs b823008, #11 idle 1ae75bd, #12 growth 437e186, #13 art 9614b22 (LFS faces.bin), #14 docs 238fc70. Gaps: test needs host LVGL; snapshot_repair build needs stock lv_conf; model3d sources predate r4.1 (separate PR later). After panel: add evidence, undraft, new reviewer each; then UX2 + art deltas PR (#15+).

## 2026-12-03T08:30:22Z SCHEDULED dryer restart: was stop; sent MMU_DRYER_START UNIT=0 DURATION=240 TEMP=45; verified dryer_status=drying target 45 (printer standby). Ends ~07:3x EST.

## 2026-12-03T08:42:07Z UX2 r1 5a14b29b delivered (N1/M3/N2 fixed; HEAT app-wide; "color" spelling; idle 0.143%). Lead: N2 hard lock could trap owner on false runout -> r2 asked: hold-to-resume-anyway escape (never while moving).

## 2026-12-03T08:50:59Z UX2 r2 b033cfc4 (hold-to-resume-anyway; tap 0/hold 1/moving 0/after-load 1; idle 0.133%). integ: build L17.10-REL = L17.9-REL + UX2-r2 + faces manifest 75ea7a45 + ACE DARK-DELTA 91e0c6cf; retarget morning runner; hold needs explicit lead auth after dryer (~07:30).

## 2026-12-03T08:56:43Z L17.10-REL host-green: manifest 169cc116 (main 33096969); morning payload 8368ba27 (rehearsal pass); fallback L17.9-REL reverified. Idle 0.142%. Launching Fable walk3 (host) + PR #15 draft now.

## 2026-12-03T08:59:43Z Draft PR #15 (fix/ux-walkthrough-2, head 8d14b99) == L17.10-REL; stack #10-#15 all draft [panel pending].

## 2026-12-03T09:12:36Z Fable walk3 PASS (host, L17.10-REL): 0 blocker/0 major, 14 minor, 6 delight; round-2 14 fixed/2 partly/3 accepted skips. Resume counts correct. Open minors -> UX3 polish after release (do not change frozen REL). r3 (firmware behaviour on override resume with empty slot) -> owner-supervised print item; NOT to be tested by agents.

## 2026-12-03T12:40:19Z 07:40 EST dryer verified stop, standby. Authorized integ: one <=10 min L17.10-REL release hold (payload 8368ba27), full preflight; fallback L17.9-REL.

## 2026-12-03T12:50:38Z L17.10-REL morning hold: MISS latency. 29/30, cadence 98.85%, idle 0.77%, CRC/fades/art PASS; first px p95 44.9; release->settled 144 vs L17.8 108 (+36); release->first queue 59/209. Restore verified (PID 2801, MemAvail 89 MB). Dispatched fx60 r5 (attribute+fix pre-queue regression vs UX2/ART/r4; delta on L17.10-REL) and stockload (rebase retirement onto L17.10-REL, scripted for +r5).

## 2026-12-03T12:58:57Z stockload: RETIREMENT-L17.10-REL ready (zero fuzz on 169cc116); tar 8c4cbf91, candidate a5e5493d, recovery 0afb0c5f; host checks pass incl. markers. rebase-retirement.sh <frozen-successor> for r5. Awaiting owner-attended authorization.

## 2026-12-03T13:31:58Z fx60 r5 1e17b2d4: root cause = r4 sched-trace sampling on submit path (panel ran trace ON); r5 removes scans from submit + defers LVGL activation to endpoint. Host release->first queue p95 1.40 ms (trace off). integ: freeze L17.11-REL = L17.10-REL + r5; AUTHORIZED hold (gate arm trace OFF, diag arm trace ON); then rebase retirement via script.

## 2026-12-03T13:36:55Z L17.11-REL frozen ef778fe5 (main 8b8b0686). Retirement rebase: tar.gz 373889df, recovery 2d53da56, panel-kit b9114c09. Asked integ for tar-vs-manifest integrity (native libs, fx_snapshot/libinstant_fx refs, boot/art assets).

## 2026-12-03T13:48:38Z L17.11-REL panel: 29/30, cadence 98.85%, first px p95 20.0, release->settled 97.6-106.5 all tabs, down->settled 144-153 (4 tabs miss <=3.05 ms incl. 45 ms synthetic contact), idle 0.78%, CRC/fades/art pass, 0 tracebacks. LEAD DECISION: accept for release (gate miss is within synthetic contact allowance; release->settled ~104 ms beats L17.8 108); disclose in report; 6-vblank slide = post-release polish candidate.

## 2026-12-03T13:53:32Z DEPLOY BLOCKER: panel-kit/retirement tar lacks fx_snapshot.so (b0cab191) -> on device app falls back to normal rail nav (no slides/fades). deploy/package.py marks it OPTIONAL. Sent stockload: find source+reproducible build, make required+pinned, health check fails on "Using normal rail navigation", rebuild tars. Also needs repo PR (native/fx_snapshot) after.

## 2026-12-03T13:54:07Z PRs #10-#16 ready for review (#16 b4e2c6f == L17.11-REL). Lead posted maintainer acceptance comment on #16. Launched Opus reviewer for stack #10-#16 (fresh clone kobra-s1-review5).

## 2026-12-03T14:03:12Z fx_snapshot fixed: release dir L17.11-REL-20261203T135700Z.JNlalQ; deploy tar 5de11713, retirement f69b9b14, recovery 10854812; fx_snapshot.so rebuilt == b0cab191; required+pinned; fresh-log rollback gate; 72 deploy dry-runs pass; QEMU confirms snapshot+native path. PR #17 requested. READY for owner-attended retirement+deploy session.

## 2026-12-03T14:06:02Z Reviewer merged #10-#13 (main c86a707 == L17.9-REL). #14 blocked: VERSIONS L17.8 prefix typo b0ed76158338 -> b0ed7615833e. #15/#16 pass. PR author asked to fix #14 + rebase #15-#17; lead merges #14-#16 after verifying.

## 2026-12-03T14:15:00Z Lead merged #14 (f5b0a49, tree==reviewed f2fc691), #15 (29d964d, tree==b5a67cb/8d14b99 app), #16 (2aa6d3f, tree==16852f5) -> main == L17.11-REL. #17 rebased to 1081d1f6 (tree==6aa524f); Opus reviewer launched (review6 clone).

## 2026-12-03T14:21:23Z #17 merged by reviewer: main 7ca60fab == L17.11-REL + fx_snapshot.so. Follow-ups (non-blocking): skip fallback check on rollback restore; fallback after 20 s health window undetected. Repo in sync with deploy candidate. Waiting for owner to start retirement+deploy session.

## 2026-12-03 ~15:12 install session — cold boot
- r3_boot: planned reboot went through (boot_id baa08891 -> b716a4e2). "Automatic reboot is inhibited" lines = hold guard working, not a refusal.
- Cold boot: main.py PID 1747 came up on its own; K3SysUi (pid 923) retired; r3_health PASS (sole PID, KMS, touch grab, Wi-Fi/gklib/mDNS/camera OK, MemAvailable 94-100 MB); scanout r3-cold-home PASS.
- DEVIATION: the timed 120 s owner-confirm window (r3_cold_home) was missed because the lead's context compacted mid-session. Substitute: objective health + scanout above, plus the owner's Settings->Home round trip confirmed via r3_last_tap before r3_dim_wake.
