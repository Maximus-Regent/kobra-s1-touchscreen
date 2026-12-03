# L17.6 dirty snapshot repair

## R5 on L17.10-REL

Apply `PATCH-TAB-LATENCY-r5.diff` with zero fuzz on top of **L17.10-REL**. The release baseline already includes r4, the idle mirror patch, Growth Deadline, ART and UX2 r2. [R5 patch](PATCH-TAB-LATENCY-r5.diff) · [SHA-256](PATCH-TAB-LATENCY-r5.sha256) · [Layer manifest](../../../integ/CHANGELOG.md)

### Physical timing attribution

The analysis joins the production tap and raw transition by `prep.tap_ns` and reconstructs the observed release from the confirmed endpoint and the measured release-to-settled interval. Times below are milliseconds, p50/p95. Only animated taps enter this comparison. [L17.8 physical timing](../../../integ/evidence/panel-design-cadence-tabs-l178-final/production-samples.jsonl) · [L17.10-REL physical timing](../../../integ/evidence/panel-design-morning-l1710-rel/production-samples.jsonl) · [Timing join](results/r5/panel-model.json)

| Interval | L17.8, 30 slides | L17.10-REL, 29 slides |
|---|---:|---:|
| Release to `show_view` | 4.56 / 15.83 | 3.68 / 47.60 |
| `show_view` to first queue | 7.33 / 18.69 | 55.37 / 129.47 |
| Release to first queue | 13.02 / 30.82 | 59.04 / 209.00 |
| First queue to first confirmed flip | 5.26 / 12.55 | 5.41 / 12.25 |
| First confirmed flip to endpoint | 91.84 / 118.09 | 78.72 / 91.82 |
| Release to settled | 108.20 / 149.77 | 144.17 / 295.77 |

Release-to-settled rose 36 ms at the median even as the slide traversal saved a vblank. The shift appears before the first queue. On cached slides with uninterrupted native ownership, about **46.97/111.05 ms** elapsed before r4 started its trace clock and **6.61/18.42 ms** after that clock up to submission. R4 started that clock after reading each thread's `status` and `schedstat`. The tail also contains delays outside the trace constructor. The worst Home tap spent 47.60 ms before `show_view` and 243.59 ms from `show_view` to queue despite 0.53 ms recorded release preparation and a 78.72 ms traversal. The Filament outlier spent 115.20 ms before `show_view`. Those records lack scheduler counters, so they cannot resolve the CPU scheduling share.

The archived `show_cpu` and `show_wall` include different intervals. R4 runs the seven native slot paints and waits inside `show_view`. L17.8 mostly does that work after the callback returns. Compare first-queue timestamps directly. First pixel on the panel still needs its own check because press feedback precedes these release measurements. [R4 panel ledger](../../../integ/evidence/panel-design-morning-l1710-rel/design-run/production-transitions.jsonl)

### Frozen-layer host comparison

The replay used the same five destinations, 45 ms contact, 1.5 Hz temperature changes and a native 13.12 ms emulated CRTC clock. Each frozen layer ran 16 taps in chronological order and 16 in reverse order. Scheduler tracing was enabled on builds that support it. The columns report p50/p95 in milliseconds.

| Frozen layer | Animated | Release to first queue | `show_view` CPU | Release to settled |
|---|---:|---:|---:|---:|
| L17.8 | 32/32 | 0.47 / 1.64 | 0.50 / 0.86 | 85.13 / 92.42 |
| L17.9 with r4 | 32/32 | 1.22 / 2.12 | 2.85 / 3.50 | 90.78 / 92.90 |
| L17.9-REL with Growth Deadline and ART | 32/32 | 1.33 / 2.56 | 2.95 / 3.87 | 87.14 / 92.81 |
| L17.10-REL with UX2 r2 | 32/32 | 1.21 / 3.18 | 2.96 / 3.76 | 86.98 / 93.67 |
| L17.10-REL + r5 with tracing | 32/32 | 0.54 / 2.78 | 1.66 / 2.63 | 86.62 / 92.88 |
| L17.10-REL + r5 without tracing | 32/32 | 0.48 / 1.40 | 1.45 / 2.04 | 85.90 / 92.01 |

The median step appears with r4. Growth Deadline, ART and UX2 together add about 0.1 ms to median callback CPU in this comparison. R5 cut the release build's median first-queue delay by 55% and improved p95 from 3.18 to 2.78 ms with tracing. Its traced p95 still exceeds the L17.8 reference of 1.64 ms. Each of the three slowest r5 submissions used a dirty repair. Two spent 1.68–2.00 ms in the clipped render. The WSL host measurements provide relative attribution. The 36 ms physical median release-to-settled increase did not appear in this host cohort.

The trace-off r5 cohort met the L17.8 host p95 target, with 32/32 animations and 192/192 one-vblank gaps. L17.8 has no scheduler tracer. The two r5 cohorts are separate runs, so the p95 difference also includes run-to-run variance. [Trace-off replay](results/r5/patched-trace-off/cadence-native.log)

The separate L17.10-REL Python profiles isolate r4's sampling. With tracing, `Scanout.start_transition` used **1.28/2.26 ms CPU**. The trace constructor alone used **1.26/2.23 ms**. With tracing disabled, `start_transition` used **0.013/0.023 ms**. Median CPU for the whole profiled release callback fell from 4.56 to 2.13 ms. The trace-on profiles recorded 818 `read_text` calls across the 16 callbacks, including post-endpoint sampling. The trace-off arm recorded five. Median destination lookup and preparation stayed at about 0.1 ms in both arms.

The profiled release callback called `retain_hero` twice in each arm, with p95 at most 0.08 ms. It called the Home status label twice, with p95 at most 0.012 ms. The profiles captured zero `set_color` and `_present_display` calls in that interval. This supports tracing as the fixed release cost in the tested temperature cohort. The large physical tails remain partly unattributed, and a genuine Home visual change can still require repair or a full capture. [Trace-on profile](results/r5/profile-1/cadence-native.log) · [Trace-off profile](results/r5/profile-0/cadence-native.log) · [Computed profile and layer comparison](results/r5/host-analysis.json)

### Release path

R5 keeps the cached viewport, widget revision, damage, hero colour, lamp, pose and status checks. For a thermal-only update with matched keys, release reuses the label-only projection used on press. Home heating, Controls target overrides and active dryer states use the full projection, as do changes to the visual or structural inputs. A permanently unavailable hero face no longer marks a retained Home view as needing face initialization. The same seven-slot native producer queues the validated endpoint. The LVGL screen load, source hero idle rearm and metadata wake happen after the slide endpoint. Already-started slides still yield for input and state. For a pending rail release, ordinary worker wakes wait until the navigation resolves. Memory-pressure wakes and an offline transition retain their immediate handling.

The trace constructor samples the UI thread's own CPU and context switches through the kernel clocks and libc `getrusage`. App-owned Python workers keep per-slide CPU deltas. Worker switch and run-delay fields are null. Scanout opens one UI counter when it initializes. The reader tries the UI task's own `schedstat`, then the process leader's own `schedstat` if the UI is the leader. On kernels with `se.statistics.wait_sum` in the UI task's `sched` file, it reports the slide-level delta. Native per-flip run delay requires the three-field `schedstat` file. The log records the source or errno, and unavailable metrics stay null. This removes the synchronous per-thread proc scans on both sides of the slide. The existing UI scheduling policy applies throughout. The Cortex-A7 uClibc probe verified the context-counter ABI. [ARM clock probe](results/r5/arm-clock.log) · [Counter path fixtures](results/r5/counter-fixture.log)

### Verification

On the exported r5 patch, the traced host replay animated **32/32** taps with **192/192** single-vblank gaps and **19/19** exact RGB endpoints. Probes included hidden Controls at 86°, changing label width, and hiding and showing a readout. First-pixel p95 was 13.68 ms. Drag-off kept Home active and queued no slide. The release still uses the 30 ms dirty budget and override plus the 25 ms full budget. All 10 fades completed cleanly. The transition, KMS, repair, command and hold suites passed, along with LEAN, adaptive memory, cache-key and touch-grab checks. The ARM cross-build and four QEMU RGB arms passed. [Rail replay](results/r5/patched/cadence-native.log) · [Fades](results/r5/patched/fade-static.log) · [Regression suites](results/r5/patched/unit.log) · [Native ownership tests](results/r5/patched/native-unit.log) · [ARM build](results/r5/patched/arm.log)

The UX2 walkthrough preserved Home status in seven states, retained pose, lamp variants, wake behavior and red, blue and white tube tints. It also verified display-only updates in LEAN. The fake-printer Resume counts were **0 / 0 / 1 / 0 / 0 / 1** for empty tap, pre-threshold hold, completed empty hold, externally moving hold, locally moving hold and post-load tap. All eight guarded-Resume unit tests passed. [UX2 and Resume checks](results/r5/patched/ux2.log)

The supplemental GIL run animated 16/16 timed taps with 96/96 one-vblank gaps and 19/19 RGB matches. All 35 GIL holds across the timed and RGB cohorts overlapped a native read and submission. The oracle accepts a successful press repair reused at release and still requires exact RGB. [GIL replay](results/r5/stress/cadence-gil.log)

The same-core nice-0 hog run also animated 16/16 timed taps with 96/96 one-vblank gaps and 19/19 RGB matches. The 20-second host standby run used 0.15% process CPU. [Hog replay](results/r5/stress/cadence-hog.log) · [Standby sample](results/r5/stress/idle-static.log) · [Stress analysis](results/r5/stress-analysis.json)

For physical acceptance, repeat the same cohort with scheduler tracing enabled and pair it with a trace-off run. Compare the intervals through first scanout and measure press feedback separately. The trace now includes its exact `start_ns`, so the comparison can distinguish pre-trace work from first-frame setup. Check the cached and repaired routes separately for Home. Retain the cadence, settled, hidden Controls CRC, fade and idle gates. Physical R5 results are pending.

```bash
bash r5-suite.sh compare 2
bash r5-suite.sh profile 2
bash r5-suite.sh verify 4
bash r5-suite.sh stress 2
bash verify-r5-arm-clock.sh
FX_FROZEN_LAYER=L17.10-REL FX_TAB_R5=1 FX_REPAIR_REVISION=r4 FX_SCHED_TRACE=0 \
  FX_REPAIR_NO_ORACLE=1 FX_REPAIR_RESULTS=results/r5/patched-trace-off bash reproduce.sh cadence native 4
python3 analyze-r5.py --matrix results/r5 --profile results/r5/profile-1/cadence-native.log \
    --profile results/r5/profile-0/cadence-native.log
```

## R4

Apply r4 with zero fuzz to L17.6, then build `artifacts/snapshot_repair.so` and `artifacts/ui_transition.so` from the patched sources. R4 supersedes r3. Compose the independent idle mirror patch after r4. The release path keeps the 30 ms dirty deadline with `KOBRA_DIRTY_PREP_MS`, the 25 ms full-render deadline and the per-tap preparation logs. The rail uses seven slots. [R4 patch](PATCH-DIRTY-REPAIR-r4.diff) · [R4 SHA-256](PATCH-DIRTY-REPAIR-r4.sha256) · [Idle mirror SHA-256](PATCH-IDLE-TELEMETRY.sha256)

### Attribution and changes

- **First-gap delay.** L17.8 missed 24 of 180 gaps. Twenty-one of those followed the first slide frame. Median confirmation-to-observation was 18.57 ms before a miss and 0.85 ms before a one-vblank gap. Median observation-to-queue was about 0.10 ms in both groups. L17.8 could submit frame one inside the release callback, leaving LVGL and the application to finish that callback before consuming the event. R4 moves first submission and event consumption into one native call at that handoff. Python publishes the buffered frame records and resumes LVGL after activation. This keeps the original early submission point and removes the intervening callback from frame pacing. [L17.8 physical samples](../../../integ/evidence/panel-design-cadence-tabs-l178-final/production-samples.jsonl)
- **GIL and page ownership.** CFFI releases the GIL for the call on the existing UI thread. The native code uses the same three pages and NEON row kernel. It submits a fully painted page, waits on the DRM fd, consumes its completion, queues the prepared page and paints only the newly writable page. It returns the cursor to Python for input and state wakes. A wake already readable before the first submission yields immediately. Raw input and the wake pipe remain owned by the Python event loop. The original guard handles a new contact, a LEAN transition or memory pressure. Fades and the two-page configuration continue through the Python scanout service. `KOBRA_NATIVE_RAIL=0` selects that service for the seven-slot comparison arm.
- **Scheduler and blocking evidence.** With `KOBRA_RAIL_SCHED_TRACE=1`, each slide records this app's thread CPU, run-queue delay, timeslices and voluntary and involuntary context-switch deltas from `/proc/self/task/<tid>`. It records the UI's own nice value, poll entry and return, DRM confirmation and read, queue entry and return, and input, wake or signal handoffs. It takes the all-thread samples outside the frame loop. The UI-only `schedstat` sample follows submission of the next frame. Missing counters are null. A kernel with run-delay accounting disabled can still report zero. The native path retains the app's inherited UI scheduling priority and introduces no scheduling-policy changes. The evidence available on L17.8 does not establish a safe higher priority bound against gklib and Klipper.
- **Controls.** Standby Controls has two large temperature readouts and their status labels. It projects these before submit via the retained snapshot, and reads cached pixels during the slide. Home and Controls Temperature request identical subscription fields, including both heater targets. R4 skips the equivalent WebSocket wake. The Move subview still requests homed axes and wakes the subscription worker as before. The existing deferred view switch also places that change after the slide. Controls had the worst measured cadence, but its trace does not demonstrate a separate mid-slide redraw or subscription effect. [Subscription and policy checks](results/r4-verified/unit.log)

### Host verification

The replay used 45 ms contacts, live temperature changes and a 13.12 ms emulated vblank. The in-process DRM fixture emits vblanks through a local socket from a native clock on a separate CPU. The hog is a separate nice-0 process pinned to the same logical CPU as the UI thread. Each row counts the 32 timed taps and the 19 additional full-RGB probes. [Normal replay](results/r4-verified/cadence-native.log) · [GIL replay](results/r4-verified/cadence-gil.log) · [CPU-hog replay](results/r4-verified/cadence-hog.log)

| Host cohort | Animated | Single-vblank gaps | RGB endpoints | First pixel p95 | Release prep p95 |
|---|---:|---:|---:|---:|---:|
| Native, no injected load | 32/32 | 192/192 | 19/19 | 12.35 ms | 1.12 ms |
| Native, 20 ms GIL hold | 32/32 | 192/192 | 19/19 | 13.24 ms | 1.21 ms |
| Native, same-core nice-0 hog | 32/32 | 192/192 | 19/19 | 13.36 ms | 0.48 ms |

Without an injected stall, settled medians were 132.56 ms Home, 133.54 ms Filament, 137.33 ms Files, 129.24 ms Controls and 129.61 ms Settings. The GIL fixture acquired the GIL through `PyDLL` and held it for 20.21/20.38 ms p50/p95. All 32 timed slides overlapped a hold. Native read and queue completion occurred inside all 51 holds across the timed taps and RGB probes. With the hog, the UI accrued 2.12/5.60 ms p50/p95 run-queue delay per slide, and native confirmation-to-read took 0.19/2.92 ms p50/p95. Without an injected stall, confirmation-to-read was 0.23/0.56 ms. [Normal phase ledger](results/r4-verified/cadence-native-prep.log) · [GIL phase ledger](results/r4-verified/cadence-gil-prep.log) · [Hog phase ledger](results/r4-verified/cadence-hog-prep.log)

The Python-loop GIL control made 90/96 gaps in one vblank (93.75%) across 16 taps with the same native emulated clock. A separate 16-tap test ran the UI at nice +5 against the same-core nice-0 hog and passed 96/96 gaps. Its UI run-queue delay rose to 4.05/11.44 ms p50/p95 per slide, with confirmation-to-read at 0.19/3.07 ms. The +5 setting was applied by the host fixture. [Python-loop control](results/r4-verified/python-control/cadence-gil.log) · [Nice +5 cohort](results/r4-verified/nice5/cadence-hog.log)

Each RGB suite included hidden Controls changing from 23° to 86°, text width growing from 98 to 122 pixels and shrinking to 62 pixels, and hiding and showing the readout. The drag-off probe left Home active with no slide submitted. The native handoff tests covered unread input, mid-slide cancellation, deferred commit, the first-submission watchdog and a lost DRM event. All transition, KMS ownership, repair, cache-key, adaptive RAM, command and hold-gate checks passed, including LEAN, drag-cancels-hold and the touch-grab log. The ARM cross-build passed for both DSOs. All four Cortex-A7 QEMU full and clipped comparison arms matched 100/100 RGB renders. Clipped p95 was 0.54 ms with two labels and 1.51 ms with four in that userspace fixture. [Host unit suites](results/r4-verified/unit.log) · [Native ownership and watchdog](results/r4-verified/native-unit.log) · [ARM compile and QEMU](results/r4-verified/arm.log)

Standby completed 10/10 fades without cache misses or pre-submit cuts. The 20-second static host run used 0.18% process CPU. The physical L17.8 standby reference is 0.93%. R4 schedules its diagnostics per slide and adds no periodic standby task. [Fade replay](results/r4-verified/fade-static.log) · [Idle sample](results/r4-verified/idle-static.log) · [Computed results](results/r4-verified/analysis.json)

### ARM projection and panel acceptance

The projection uses the last physical CRTC sequence and tap timestamps. A contiguous seven-frame slide spans **78.72 ms** from the first confirmed frame to the endpoint. Holding L17.8's first-flip timestamps and replacing all 24 gaps with single-vblank gaps gives modeled settled medians of **147.64 ms Home, 149.19 ms Filament, 145.76 ms Files, 150.10 ms Controls and 142.25 ms Settings**. Removing only the 21 first-gap misses would give **177/180 single-vblank gaps (98.3%)** in that cohort. A second model waits until the archived release callback returns, allows 2 ms for the first paint and assumes perfect subsequent gaps. Its per-tab medians are 155–176 ms. That result motivated starting inside the release callback. These are conditional calculations. The Cortex-A7 shares one CPU under the existing scheduler, where a late first queue, a slow poll wake or a DRM delay can consume a full vblank. The Controls median has essentially zero margin. QEMU verifies ARM binaries and clipped RGB. The physical panel remains the source for scheduler and CRTC timing. [Panel-timestamp model and host aggregation](summarize-r4.py)

For the panel acceptance window, apply the native-aware audit patch to a copy of the existing collector. It records frames from both DRM owners, retains the first confirmed endpoint CRC and associates the scheduler record using `tap_ns` in the raw `production-transitions.jsonl`. Compile the two DSOs, then take the same 30 taps at 1.5 Hz and 45 ms contact with `KOBRA_RAIL_SCHED_TRACE=1`. Require at least 27 animations, at least 95% one-vblank gaps, at most 150 ms settled median per tab and at most 40 ms first-pixel p95. Check the 86° hidden Controls endpoint CRC and a separate 10-fade arm with 24°/21° standby. Sample warm standby CPU against the 1.5% limit. Use `KOBRA_NATIVE_RAIL=0` for a paired attribution run and compare diagnostic-on and diagnostic-off repeats if the instrumentation affects the tails. R4's `show_wall_ms` includes the time spent in the native loop. Use the CRTC endpoints and the separate preparation phases for latency comparisons. [Audit patch](PATCH-PANEL-RAIL-AUDIT-r4.diff) · [Audit SHA-256](PATCH-PANEL-RAIL-AUDIT-r4.sha256)

For a late native frame, use `poll_begin_ns` to distinguish entering the wait late from being woken late. Compare `poll_return_ns` with the confirmation and read times, then compare the next queue and return timestamps. Use the UI's neighboring run-delay samples and the per-slide worker CPU and context-switch deltas to investigate runnable delay and blocking. The counters cover the app's own threads and provide correlations. Confirming GIL ownership would require a separate probe, since a thread can hold the GIL while sleeping, as the host fixture does. Physical R4 acceptance is pending.

Run the reproducible host suites in WSL. The load transport is an in-process fake with its own clock. The ARM command uses the existing cross compiler and QEMU userspace.

```bash
FX_REPAIR_RESULTS=results/r4-verified bash r4-suite.sh
python3 summarize-r4.py results/r4-verified --panel ../../../integ/evidence/panel-design-cadence-tabs-l178-final
sha256sum -c PATCH-DIRTY-REPAIR-r4.sha256 PATCH-IDLE-TELEMETRY.sha256 PATCH-PANEL-RAIL-AUDIT-r4.sha256
```

## R3

Apply r3 directly to frozen L17.6 and build `artifacts/snapshot_repair.so` with the same pinned LVGL configuration. R3 supersedes r2. Keep the idle mirror patch as the separate layer. The dirty deadline remains 30 ms by default with `KOBRA_DIRTY_PREP_MS` overriding it. The full-snapshot deadline remains 25 ms. [R3 patch](PATCH-DIRTY-REPAIR-r3.diff) · [SHA-256](PATCH-DIRTY-REPAIR-r3.sha256)

L17.7 animated 25/30 physical taps. Its five budget cuts were two Filament, two Settings and one Home. Projection alone exceeded 30 ms on three cuts. On the 127.77 ms Settings outlier, projection accounted for 1.69 ms and no clipping or sync ran. The recorded phases cannot attribute the remaining time. The raw app scanout traces show 116 single-vblank gaps across 150 intervals, including two gaps longer than four vblanks. They lack enough queue and scheduler timestamps to attribute individual misses. [L17.7 summary](../../../integ/evidence/panel-design-dirty-tabs-l177/SUMMARY.md) · [Physical samples](../../../integ/evidence/panel-design-dirty-tabs-l177/production-samples.jsonl)

### Press-time preparation

The LVGL rail button's pressed event records the current contact and destination. Preparation first waits for a flush requested after the press and its DRM completion. It then checks the retained backing page, policy, source view and structural state. Only the header and Controls readouts are projected speculatively. Busy Filament and dryer states, modal overlays, LEAN, pressure, structural changes and unavailable pages leave preparation to the ordinary release path. A drag, lost press or input reset drops the pending handoff. The work can refresh the private retained cache, but the existing guarded CLICKED callback is still the only path that can navigate. Release revalidates the page against the latest state before starting the slide. The test dragged off a prepared Filament button and verified that Home remained active and no slide was submitted.

In the final 32-tap host replay, 26 taps prepared on press and 25 reused that work without a second projection. Press preparation was **0.49/1.76 ms p50/p95** on those 26 taps. Across all timed taps, release preparation was **0.015/0.66 ms p50/p95**. The prior panel's 45 ms hold and 13.15 ms median feedback left about 32 ms of contact time for preparation. The measured ARM clip and sync p95 values sum to about 11 ms. Scaling the host press-projection p95 adds roughly 1–2 ms of Python work under the earlier ratio. Absorbing its 13.60 ms median preparation and reaching six consecutive 13.12 ms inter-frame gaps would put the original ~83 ms median down-to-first-slide model near **148 ms down-to-endpoint**. This is an eligible-tap scenario. A late feedback frame, intervening telemetry, scheduler delay or a genuine cut can erase the gain. [Host replay and drag probe](results/r3-final/live-candidate.log) · [Press timing ledger](results/r3-final/prep.json)

### Projection cost

The Python release profile showed Settings walking its retained structural rows and updating the header. A network refresh overlapped one Settings projection in the profiler. Filament ran the ACE interaction/state checks, dryer status and header updates. R3 skips the structural walk when the published state differs only in measured heater temperatures and the independent structural inputs still match. A target, MMU, network, file, layout or command-state change keeps the existing projection. It also starts the destination subscription after a successful slide reaches its endpoint, so switching to Settings does not initiate a fresh network check during preparation.

With speculative press work disabled, the profiled UI-thread projection median fell from **0.474 to 0.320 ms on Filament**. Settings measured **0.399 to 0.393 ms** across three samples per tab and arm, so the host does not show a material Settings CPU reduction. Applying the earlier 8.6–13.7× scaling scenarios to the Filament difference suggests about **1.3–2.1 ms** of ARM CPU savings on that path. These tests identify avoidable calls and overlap. They do not reproduce the panel's 35–128 ms elapsed-time tail. The new wall/CPU split can separate a long application projection from time spent descheduled. [R2 Python profile](results/r3-base-clean/live-candidate.log) · [R3 with press work disabled](results/r3-no-press/live-candidate.log)

### Frame pacing

The slide loop services KMS immediately after consuming a confirmed flip. It defers ordinary LVGL timers, worker wake processing, the destination subscription and the Files-window refresh until the native slide ends. Memory pressure and printer-state exits request the endpoint through the existing cancellation path. Raw input remains serviced under the existing transition guard. Automatic GC is paused for the native slide and restored on completion or failure. The existing idle collector retains ownership of explicit collection. Fades and process priorities are unchanged.

The host stall fixture injects 20 ms the first time an ordinary LVGL timer handler runs during each slide. R2 had **127/144 single-vblank gaps (88.2%)**. R3 with press speculation disabled had **144/144**, which shows the pacing change works independently of press-time preparation. The final run with speculation had **192/192** in the same fixture. This isolates one reproducible source of missed gaps. There is no physical evidence that GC caused the L17.7 misses. A perfect seven-frame slide on ARM spans **78.72 ms** between its first and last frames, saving one **13.12 ms** interval against L17.7's 91.84 ms median span. RV1106 scheduling, real DRM ioctl time and bus contention can still cause misses. The ≥95% gate remains to be measured on the panel. [R2 stall fixture](results/r3-base-clean/live-candidate.log) · [R3 pacing-only fixture](results/r3-no-press/live-candidate.log) · [Computed comparison](results/r3-final/analysis.json)

### Verification and panel handoff

The final host replay animated **32/32** taps. Press feedback preceded release in every case and first-pixel p95 was **13.42 ms**. All five touch-down-to-settled medians were between **128.77 and 134.07 ms**. All 19 animated RGB probes matched fresh full renders, including the hidden Controls 23°→86° change, width changes and hide/show. Steady standby completed **10/10 fades** with no cache misses or watchdog cuts. The command, hold cancellation, native touch-grab logging, transition, KMS ownership, repair, cache-key and adaptive policy checks passed. The ARM helper compiled and all four QEMU comparison arms matched 100/100 full RGB frames. Review was local. [Host suite](results/r3-final/unit.log) · [ARM build and QEMU](results/r3-final/arm.log) · [Full RGB replay](results/r3-final/live-candidate.log) · [Fades](results/r3-final/fade-static.log)

The constant-temperature host idle check measured **0.175%** process CPU on r2 and **0.180%** on r3, one 20-second warm window each. R3 adds no periodic hidden projection. Its physical standby CPU remains unmeasured. L17.7's last physical result was **0.90%**. [R2 idle](results/r3-base-clean/idle-static.log) · [R3 idle](results/r3/idle-static.log)

The old phase fields retain their release-path meaning. The `rail prep` line adds `press_result`, `press_total_ms`, press phase timings and projection thread CPU for the press and release paths. Press preparation uses the configured dirty budget. If the committed release needs fresh work, it gets its own budget with retries counted against it. Use the same tap ID and CRTC events as L17.7. Compare wall with thread CPU to identify time spent outside the UI thread, and record DRM queue-to-confirmation intervals before assigning a cause to residual pacing gaps. Keep seven slots for the panel comparison. Six would remove one 13.12 ms interval, but smoothness at six slots has not been evaluated.

The panel remains untouched in this work. Run the local replay under WSL from this directory.

```bash
export FX_REPAIR_REVISION=r3 FX_REPAIR_RESULTS=results/r3-final
bash reproduce.sh unit
bash reproduce.sh arm
FX_REPAIR_DRAG=1 FX_REPAIR_STALL=1 bash reproduce.sh candidate 4
bash reproduce.sh fades
bash reproduce.sh idle-static 20
python3 summarize-r2.py results/r3-final/live-candidate-prep.log
```

The attribution arms use an injected timer stall and skip the extra RGB probes.

```bash
FX_REPAIR_REVISION=r2 FX_REPAIR_RESULTS=results/r3-base-clean \
  FX_REPAIR_PROFILE=1 FX_REPAIR_STALL=1 FX_REPAIR_NO_ORACLE=1 bash reproduce.sh candidate 3
FX_REPAIR_REVISION=r3 FX_REPAIR_RESULTS=results/r3-no-press \
  FX_REPAIR_PROFILE=1 FX_REPAIR_NO_PRESS=1 FX_REPAIR_STALL=1 FX_REPAIR_NO_ORACLE=1 bash reproduce.sh candidate 3
```

## Historical evidence

Frozen L17.6 completed one of 30 slides on the physical panel. The other 29 taps hit the full-render budget. Live Home idle averaged 3.07% of the ARM core. [Physical baseline](../../../integ/evidence/panel-design-live-tabs-l176/SUMMARY.md)

## R2

Apply `PATCH-DIRTY-REPAIR-r2.diff` directly to frozen L17.6. It contains all dirty-repair changes and supersedes the original dirty-repair patch. The idle patch still applies independently. The companion build command is unchanged. [R2 patch](PATCH-DIRTY-REPAIR-r2.diff) · [SHA-256](PATCH-DIRTY-REPAIR-r2.sha256)

The clipped-repair deadline defaults to **30 ms**. Set `KOBRA_DIRTY_PREP_MS` in the app environment to override it with a positive number of milliseconds. Full-snapshot preparation still uses **25 ms**. The deadline counts preparation across deferred attempts, including an attempt that overruns. Thirty milliseconds plus seven vblanks leaves roughly 28 ms before the 150 ms mark measured from release. A 45 ms held contact puts that upper estimate at about 167 ms from touch-down, so the panel still needs the separate touch-down-to-settled measurement.

The r1 diagnostic replay reproduced 5 full-recapture cuts in 32 timed taps. All five had an untracked revision, with small header damage and stable keys and stamps. The four Home failures all followed Controls. A second replay traced the Home cuts to four rebuilt spool tiles while the Controls projection lacked `gate_material`. It traced a Files cut to five rebuilt file-plan chips. Files plans depend on `ttg_map`, which some rail subscriptions dropped while Files was hidden. R2 keeps the Home and Files MMU fields subscribed across the rail and Move, while preserving the extra Filament and Move fields. It also records the old and new bounds of the Home status dot and label when their colors change. Genuine layout changes still take the full-recapture path. [R1 decisions](results/r1-debug/live-candidate-prep.log) · [R1 widget trace](results/r1-projection/live-candidate.log)

Every accepted rail request emits a `rail prep` record when it commits or is cancelled. It includes the effect, decision reason, fallback trigger, monotonic tap ID, projection time, clipped native render and rotation time, summed start/end DMA-BUF ioctl time, full snapshot time, and total snapshot preparation time. The legacy `rail nav` format remains available to the existing panel trace reader. Zero means a stage was skipped or below log resolution. Normal LVGL drawing after a cut sits outside this total. Host DMA-BUF sync is mocked. Use the original app log from the authorized panel run for physical sync timings. [Log parser](summarize-r2.py)

The r2 host replay completed **32/32 timed slides** with seven confirmed vblanks each. First-pixel p95 was **13.36 ms** with press feedback on all 32 taps. Per-tab settled medians ranged from **127.40 to 134.62 ms**. Total preparation was **1.01/2.04 ms p50/p95** across the timed taps. All 19 additional animated endpoints matched fresh full RGB renders, including the hidden Controls 23°→86° change, width growth and shrink, and hide/show.

| Host timing across 51 logged taps | Nonzero samples | p50 | p95 |
| --- | ---: | ---: | ---: |
| Projection | 49 | 0.256 ms | 0.675 ms |
| Clipped render and rotation | 47 | 0.496 ms | 1.741 ms |
| DMA-BUF sync wrapper on the host | 47 | 0.003 ms | 0.003 ms |
| Total snapshot preparation | 51 | 1.024 ms | 2.331 ms |

The local fault test forced a clipped render over the deadline and verified the `render-budget` result, projection measurement and both sync measurements. It also checked the distinct revision, layout, key, stamp and damage-limit reasons. The transition, ownership, repair, command, adaptive and hold-gate checks passed. The steady-standby fade replay completed 10/10 with no misses, skipped slots or watchdog cuts. The final helper built for ARM EABI5 hard float and passed every QEMU RGB comparison. [Host replay](results/r2/live-candidate.log) · [Per-tap timings](results/r2/prep.json) · [Host tests](results/r2/unit.log) · [Fault cases](results/r2/repair-diagnostics.log) · [Fades](results/r2/fade-static.log) · [ARM tests](results/r2/arm.log)

The idle patch and its checksum remain the same. The lead observed constant integer standby temperatures of 24° and 21° over 21 seconds. The earlier 3.07% figure came from the changing-temperature fixture and should be read as a heating/cooling workload. No idle tests were rerun in r2.

Run the r2 checks from this directory under WSL. For a separately authorized panel run, use the 30 ms default and feed the resulting app log to the same parser to measure budget cuts and driver sync.

```bash
export FX_REPAIR_REVISION=r2 FX_REPAIR_RESULTS=results/r2
bash reproduce.sh unit
bash reproduce.sh arm
bash reproduce.sh candidate 4
bash reproduce.sh fades
python3 summarize-r2.py results/r2/live-candidate-prep.log
```

## R1 reference

The following measurements and original 10 ms deadline describe r1.

## Patches

- **Dirty repair** adds clipped LVGL rendering for stale slide destinations. Apply to frozen L17.6 and build the companion `artifacts/snapshot_repair.so` using the pinned LVGL source and stock configuration. [Patch](PATCH-DIRTY-REPAIR.diff) · [SHA-256](PATCH-DIRTY-REPAIR.sha256)
- **Idle telemetry** mirrors only confirmed KMS damage into fb0 after the existing 500 ms quiescence window. It applies independently to the same frozen layer. [Patch](PATCH-IDLE-TELEMETRY.diff) · [SHA-256](PATCH-IDLE-TELEMETRY.sha256)

Both patches were checked with GNU patch `--fuzz=0` against L17.6 manifest `b695bc8c4ef8d15e7b1c9655142c714a9aa1c66edab483c3663ecb8700f1d01d`. Source edits went into a copy. This work used native host LVGL, an emulated DRM device and local fixtures. Physical validation remains pending. [Frozen manifest](../../../integ/stack/L17.6/SHA256SUMS)

## Snapshot lifecycle

Each reserved slide page records the first old bounds of every tracked widget mutation and the display invalidation rectangles accumulated while its tab was visible. The app updates the destination layout after projecting current state, then includes the new bounds. Tracking both bounds covers shorter or longer text, and a hidden widget contributes an empty rectangle. Rail press damage in the static rail strip is omitted once the destination's existing press guard admits it.

The ARM helper redraws the retained root through LVGL with each dirty clip. That restores backgrounds and overlying widgets as well as the new glyphs. It rotates only the resulting pixels into the matching offsets in the existing CMA page. Overlapping rectangles are merged. The existing draw scratch and snapshot page are reused. No pixel buffer or CMA page is added. The page ownership check, DMA-BUF write synchronization and post-render freshness checks still guard publication. A failed write invalidates the entry.

Untracked revisions, layout-managed widget positions, a changed view key or stamp, and damage exceeding eight rectangles or 42,000 pixels take the normal LVGL cut. The next eligible idle capture prioritizes that tab for a full recapture. The full capture path still warms cold caches. Fades retain their full-render path. The FX subscription key, RICH/LEAN admission, adaptive memory checks, seven-slot producer and touch gates keep their existing code paths.

The slide preparation deadline is **10 ms** from the first attempt, including projection and retries. The physical 13.12 ms vblank period leaves about 3 ms of margin in the vblank reserved for preparation. The prior physical full-render median of 48.26 ms is too large for a foreground full-render fallback. LVGL rasterization is synchronous, so a clip that crosses the deadline finishes its write and the app cuts for that tap. An unavailable companion uses L17.6's original path. [L17.6 panel evidence](../../../integ/evidence/panel-design-live-tabs-l176/SUMMARY.md)

## Timing and RGB verification

The matched native host replay used a local 1.5 Hz temperature fixture, 45 ms contacts and 2.2 s gaps after confirmed endpoints. The candidate slid **26/32** times after clipped repair. The remaining six taps took the full-recapture cut path. All 26 slides had seven confirmed slots at 76.22 Hz. All 32 observed press feedback before release. First-pixel p95 was 12.54 ms versus 12.44 ms on L17.6. Full preparation on L17.6 took 3.52/11.38 ms p50/p95 among 30 full renders. The candidate's 26 clipped repairs took **1.15/2.08 ms**.

| Destination | L17.6 settled median | Candidate settled median | Candidate slides |
| --- | ---: | ---: | ---: |
| Home | 133.64 ms | 127.90 ms | 12/16 |
| Filament | 131.15 ms | 130.11 ms | 4/4 |
| Files | 141.03 ms | 97.76 ms | 2/4 |
| Controls | 137.43 ms | 131.80 ms | 4/4 |
| Settings | 138.61 ms | 133.46 ms | 4/4 |

The baseline slid 32/32 times on this host, confirming the host still hides the old ARM deadline problem. The settled medians include cuts. [L17.6 host replay](results/live-base.log) · [Candidate decisions](results/live-candidate-prep.log)

All 13 animated oracle endpoints matched every RGB channel across all 384,000 pixels. The oracle compares the first confirmed slide endpoint with a separate full LVGL snapshot of the same committed state. The fixture verifies the real hidden Controls readout was 23° before switching it to 86° and repairing the cache. The readout widened from 98 to 122 pixels at 186° and shrank to 62 pixels at 9°. Hiding and showing it also produced pixel-exact slides. [Host replay](results/live-candidate.log)

## ARM estimate

| ARM code under QEMU | Full p50 / p95 | Clipped p50 / p95 | Panel projection p50 / p95 from native ratio |
| --- | ---: | ---: | ---: |
| Two header labels | 4.66 / 7.24 ms | 0.41 / 0.65 ms | 4.23 / 8.85 ms |
| Two header and two large Controls labels | 4.74 / 6.04 ms | 1.25 / 1.89 ms | 12.72 / 30.78 ms |

The two-label estimate is **8.85–10.1 ms p95 for native work** across two QEMU runs after scaling. The **end-to-end 10 ms gate remains unproven**. The alternate end-to-end scaling of repaired non-Controls taps gives about **15–24 ms p95**. Its 8.64× and 13.74× factors come from the physical and matched host full-render p95 and p50 respectively. The physical baseline uses the 29 actual full renders, which took 48.41/98.30 ms. Controls carries the most risk because its large temperature readouts increase the work per clip. [Second ARM run](results/arm-final.log)

QEMU runs the Cortex-A7 binary and deployed uClibc/LVGL code, so it checks the actual ARM renderer, layout and rotation. The synthetic two-label case models typical upper-bar telemetry. The four-label case adds two large Controls-style readouts. The ratio of clipped to full native work is scaled against the L17.6 physical full-prepare quantiles. This estimate omits the candidate's Python projection, the driver's whole-allocation DMA-BUF sync and RV1106 scheduling. The companion estimate uses the same L17.6 software and telemetry pattern for the host-to-panel ratio. The host replay interleaves Home returns and the physical run sampled all five tabs equally. That estimate retains host projection overhead and assumes the speed ratio transfers to the clipped workload. Treat the estimates as sensitivity checks. [ARM probe](arm-probe.c) · [ARM run](results/arm.log) · [Physical samples](../../../integ/evidence/panel-design-live-tabs-l176/production-samples.jsonl)

## Idle telemetry

The top bar already skips setters when the displayed value is unchanged. The fake telemetry usually crosses a whole-degree boundary each update. On L17.6, a completed small flip can still trigger a 1,536,000-byte fb0 mirror because 500 ms is shorter than the 1.5 Hz interval.

The idle patch adds a bounded damage ledger for that mirror. The first confirmed image, full updates and external frames retain whole-frame mirroring. If graceful shutdown has an unpresented page ahead of the confirmed front in shadow, the mirror copies the confirmed front. The KMS test checks byte equality for boot, two disjoint partial flips and that shutdown case. [Mirror test](verify-mirror.py)

Four 15-second RICH Home windows ran in baseline, combined candidate, combined candidate, baseline order. Median mirror payload fell from **1,536,000 to 17,918 bytes per operation**. Median host mirror CPU fell from **0.0136% to 0.0033%** of one core. Whole-process CPU was **0.373% baseline and 0.419% combined**. These short windows show a reduction in mirror work and leave the net idle CPU benefit uncertain. [Baseline 1](results/idle-base-1.log) · [Candidate 1](results/idle-candidate-1.log) · [Candidate 2](results/idle-candidate-2.log) · [Baseline 2](results/idle-base-2.log)

Scaling the measured mirror CPU savings by the full-prepare host-to-panel factors lowers the original 3.07% panel result to **about 2.93–2.98%** if other costs stay constant. The ratio is a software timing proxy for a memory-mapped copy and the paired host run used both patches. The **1.5% gate remains out of reach in this projection**.

## Tests

- Passed 12 transition tests, 10 KMS ownership tests and 7 existing repair tests. The new checks cover partial-path refusal on incomplete, replaced, structural and oversized endpoints, plus damage tracking before a visible progress step. The console-mirror regression also passed. [Host suite log](results/unit.log)
- Passed the deferred-render retry, wall-clock stamp, motion, filament and hold-gate tests. They verified drag cancellation for Stop, Delete and Reboot, and routed command checks to the local fake. [Command and hold output](results/unit.log)
- Verified the Home/Files FX subscription including `ttg_map`, LEAN slide and coast gates, and slide admission under pressure. The five-minute adaptive growth model reached a 47,152 KiB minimum. [Policy output](results/unit.log)
- Cross-compiled the helper and existing transition code for Cortex-A7, ARM EABI5 hard float. Verified the helper's required symbols against the stock LVGL library. The final ARM QEMU renderer matched 100/100 full-frame RGB comparisons in each of four cases. [ARM compilation and replay](results/arm-final.log)
- The steady-standby host fade arm completed 10/10 with all 17 slots confirmed and zero misses or watchdog cuts. This uses the existing fade keeper fixture with adaptive scheduling disabled. The live slide replay ran with adaptive scheduling enabled. [Fade replay](results/fade-static.log)

The implementation received a local code and ownership review. This implementation sub-agent ran the checks directly and has no delegated Sol verdict.

## Proposed panel acceptance

1. Run on a separately authorized panel session using only the local fake fixture. Use the L17.6 baseline, dirty repair alone and both patches with the same standby workload, nice level, 45 ms contacts and warm caches.
2. Repeat at least six taps per tab under 1.5 Hz live changes. Check ≤40 ms p95 to the first scanout change, ≤150 ms median settled time on each tab and ≤10 ms p95 preparation for telemetry-only taps. Record the reason and DRM slot for every cut or slide. Time projection, clipped rendering and DMA-BUF sync separately.
3. Compare the first confirmed endpoint against full RGB references for hidden Controls at 23°→86°, text growth, text shrink and visibility changes. Exercise a layout change and confirm a clean cut followed by a full idle recapture. Require 10 of 10 clean standby fades.
4. Run 60-second matched warm Home idle windows at 1.5 Hz. Require ≤1.5% process CPU and report the main thread, worker and fb0 mirror subtotals. Repeat the memory pressure and PRINTMODE transitions and verify no slide or Files coast in LEAN. Repeat drag cancellation in the fake command fixture and verify every existing hold gate.

## Reproduction

From this directory under WSL, run the host check, ARM compile and QEMU check, A/B live replay, fade gate and idle A/B below. The replay stages temporary input FIFOs and copies on the WSL filesystem under `~/scratch/fx60-dirty-repair`. It writes evidence to `results/`. Use `FX_REPAIR_TEST_SCRATCH` to select a Linux filesystem scratch directory. The scripts use the existing local LVGL, ARM sysroot, stock library and fixture archives. [Reproducer](reproduce.sh) · [Analysis script](analyze.py) · [Computed results](results/analysis.json)

```bash
bash reproduce.sh unit
bash reproduce.sh arm
bash reproduce.sh live 4
bash reproduce.sh fades
bash reproduce.sh idle 15
python3 analyze.py
```
