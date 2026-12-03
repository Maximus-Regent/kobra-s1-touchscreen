| Metric | Before | After | How measured |
| --- | --- | --- | --- |
| Home↔Files slide missed vblanks | Unmeasured | Unmeasured | L8 pre-KMS vs L8 + KMS was planned at nice 0 with the LAN camera stream active. The baseline timed out during imports. |
| Touch-down → first pixel | Unmeasured | Unmeasured | The Pipeline `rp.py` rail-pixel sampler never started on the panel. |
| Flip-path CPU, panel | Unmeasured | Unmeasured | Neither arm accumulated panel flush/flip timings. |
| MemAvailable / CmaReleased, panel under paired load | Unmeasured | Unmeasured | Final preflight read 83,372 / 32,564 KiB before the staged app started. |
| Full-frame scanout software CPU | 193.12 µs/frame (175.46–204.84) | 101.44 µs/frame (99.41–106.39) | Host only, pinned 18:47 READY, scripted DRM, median and range over 7 × 200 frames |
| 96×72 scanout software CPU | 50.69 µs/frame (48.82–55.10) | 41.66 µs/frame (40.48–46.39) | Host only, same model, three rotating damage positions |
| Full-frame scanout software instructions | 530,021/frame | 362,777/frame (−31.6%) | Host only, perf-lab Callgrind markers around 200 scripted-DRM frames |
| 96×72 scanout software instructions | 1,020,651/frame | 769,912/frame (−24.6%) | Host only, same markers over 200 partial frames |
| Files navigation PARTIAL instructions / flushed pixels | 25,668,660 / 390,992 | 25,679,186 / 390,992 | Host only, perf-lab Callgrind on 18:47 READY vs candidate, one measurement per arm. The stock headless harness stubs KMS. |
| Files navigation PARTIAL instructions / flushed pixels, final stack | 6,612,018 / 390,992 | 6,615,463 / 390,992 | Host only, L8 pre-KMS vs final export, single Callgrind run with Startup's deterministic Moonclient/thumbnail fixture |
| Startup to first present / Home present, no boot player | 394 ms / 1.61 s | 354 ms / 1.09 s | Host diagnostic, one startup per arm using native headless LVGL and emulated DRM. Timing begins at the app constructor. |
| Page ownership and recovery | Two-page serial path | 10 host tests passed on L8 + KMS | Scripted DRM rejects writes into front, pending and prepared pages. Coverage includes Instant-nav cached cuts and both Startup first-flip checks. |
| Kernel A/B, Moonraker RTT and LAN camera throughput | Unmeasured | Unmeasured | LAN preflight succeeded. The baseline import timeout preceded all knob arms. |

## Implementation

- KMS allocates a third packed dumb page when `CmaReleased` can cover all three pages plus a 4 MiB reserve. The extra page is 1,536,000 bytes (1.465 MiB). The existing available-memory checks still apply. A missing or low released CMA reading, or resource exhaustion on the third allocation, selects two pages.
- A writable, prepared, pending and front page have distinct ownership. The driver gets one pending page. When the KMS completion arrives, the ready path consumes it without a second `select()`, updates ownership and immediately submits a prepared page. LVGL partial flushes repair only the selected writable page from the rotated shadow. Damage lists are bounded and collapse to a full synchronization for heavily stale pages.
- fb0 is mirrored after 500 ms without a pending flip and during graceful close, including the existing TERM shutdown path. The boot pixels stay intact until a confirmed flip. On abrupt exit, recovery can restore the last mirrored image or the boot image. The console mirror can lag while animation remains active.
- The opt-in supervisor flags are `KOBRA_VM_COMPACTION_OFF`, `KOBRA_DRM_VBLANK_200`, `KOBRA_NETDEV_BUDGET_USECS_2000` and `KOBRA_NETDEV_BUDGET_64`. Each accepts `1`. The shell saves the observed original values under `/tmp/kobra-ui-kms-tunables` and restores them on exit or from `app.sh` after a forced stop. All four default to off.

## Transition interface and integration

The caller drains and pauses LVGL, captures or reuses immutable rotated XRGB8888 endpoints, and stages the final endpoint in `shadow_ptr()` before calling `start_transition(producer, on_finished)`. A producer has `slots` and `next_frame(t)`. Each call starts by reserving a writable page through `begin_frame()`, then finishes all CPU or RGA writes before returning that page. The slot values run from `1 / slots` to exactly `1.0`. The event loop gives DRM completion priority when both DRM and input are ready, while input can still request `finish_transition()`. That request discards an unqueued intermediate frame and schedules the final. The existing pending frame can still complete.

The callback fires once on final DRM completion or when the operation fails or is retired. On success with a matching final shadow, call `resume_flushes(redraw=False)`. Callers that need an LVGL repaint can use the default redraw behavior. Producers run on the UI thread, so an individual slow producer call still delays input dispatch. A late DRM event can still delay the next ioctl on the single core.

The 18:47 READY app has neither `orient_incoming` nor a seed flip. Those are in the FX60 RGA prototype. The test-only trace uses already rotated Home and Files scanout captures and starts on the next flip in both arms. The shipped transition implementation and its endpoint capture belong to FX60 and Instant-nav.

## Cross-track hunks

- The final `PATCH-INTEG.diff` is based on frozen `L8-pre-kms`, whose `main.py` and `kms_display.py` hashes begin `46b682ec` and `c5df3b17`. All six patched files replayed at zero fuzz and matched the candidate byte for byte. `PATCH-READY.diff` reproduces the earlier 18:47:32 host comparison and also dry-runs on L1, L3, L4 and L4b.
- This rebase supersedes Startup's first-mirror hunk. The original fixture passed on L8 after initializing the Instant-nav fields that its private fake omitted. The updated test on L8 + KMS checks all fb0 bytes before and during the first completion, then verifies the idle mirror matches Home. The supervisor keeps Startup's boot hooks and nice settings.
- Instant-nav retains its cached cut and serial effect hooks, along with synchronous startup presentation. Cached snapshots share the same front and pending identities as normal pages, stay immutable until retired, and can hand off directly to a prepared LVGL correction. The separate FX60 producer can use the new API without a dummy flip.
- No independent Sol review was run in this implementation-subagent task. Host verification covers ownership, first-event timeout, allocation fallback, interruption and callback retirement.
- Early acquisitions stopped at dispatch or proxy preflight. The first waiter was edited while it was running, and the READY proxy archive omitted the optional WebSocket sidecar's `moonwire.py` dependency. These attempts ended before stopping the deployed app, injecting input, or writing a tunable. Where the session reached preflight, it reread the four original knobs before release. The final L8 archive passed isolated imports from a fresh extraction and a full mocked session using the actual proxy with a six-second bind delay. The abort fixture also verified exact restore after a simulated failure with a knob active.

## Startup diagnostic

The first L8 hardware attempt passed fake Moonraker preflight, then timed out at the baseline readiness gate. That gate watched for any DRM completion plus a later tick reporting Home. It also discarded `tick()`’s numeric deadline. The L8 update timer subtracts the current monotonic time from that value, so the wrapper could raise a `TypeError`. The empty launcher output and missing failed-arm app log leave the exact hardware timeout cause undetermined. The saved tunable values matched on both reads. When the initial cleanup check timed out, a follow-up verified one matching deployed app with K3SysUi paused and released the lock. The reported SSH reset by another track occurred in a hold that never changed a network knob. [Session log](evidence/pair-Du1LMO/session.log) · [Restore verification](evidence/pair-Du1LMO/restored.log)

Without `KOBRA_BOOT_STAGE` and `KOBRA_SPLASH_SHOWN`, the constructor skips the optional 350 ms status wait and `activate_view()` skips the boot-player claim. KMS attaches immediately after the initial retained screen render. The archived Python files matched the L8 manifest once the two test-local log and PID path substitutions were reversed. The shell sets the baseline cwd to `base/` and uses `exec nice -n 0 python -B panel_app.py`, so the recorded child PID becomes the Python process. The dry run verified that PID handoff.

The corrected gate preserves both Idle return contracts and observes a new DRM completion while Startup handles Home's `REFR_READY` event. The no-player host run presented Offline first and Home later on both arms. The archived launcher also logs its entry, imports, first update and first completed flips, and the shell preserves the application log on failure. [Exact archive validation](archive-l8-check.log)

On the final panel attempt, the baseline printed its runner entry at nice 0 in `/useremain/tmp/kms-tune/base`. Its next marker, which runs after importing `main` and `kms_display`, never appeared. The staged app log was absent. The timeout therefore occurred before construction, Idle callbacks and KMS attachment. The same L8 source reached active KMS in Integration’s separate 6.30 s diagnostic arm, which points to the launch environment. Camera streaming and live read-only Moonraker RTT were already active in the kms-tune import window. The final cleanup verified exactly one deployed app (PID 1595) and released the lock. [Entry trace](evidence/pair-E0q8Qh/A1.app) · [Session](evidence/pair-E0q8Qh/session.log)

Integration uses `nice … <sys.executable> -B main.py` in its arm directory. Kms-tune uses `exec nice -n 0 python -B panel_app.py` in the verified arm directory and imports `main` there. Both hardware launches capture stderr with stdout, and neither uses isolated mode. Python `-I` was used only for the host archive audit. Both select stock LVGL through the source’s explicit Rinkhals binding path. Integration uses a fixture catalog and checks that the camera process is alive. Kms-tune also pulls the LAN MJPEG stream and sends repeated read-only RTT requests starting before app launch. Extra live network and camera load during an uncached wrapper import is the leading explanation from these differences. The evidence does not identify an individual blocking import or isolate camera load, and there was no import exception in the captured stderr.

The printer runs CPython 3.11.6. The deployed app contains `main.cpython-311.pyc` and `moon.cpython-311.pyc`, and stock LVGL contains `__init__.cpython-311.pyc`. The test archive carried source and ran with `-B`. In seven interleaved host CPython 3.12 samples, cached L8 imports took 43.7 ms median CPU versus 94.9 ms without cache. Instrumented source compilation accounted for 50.6 ms in L8 and 37.6 ms in READY. The new L8 modules did not call CFFI `cdef`, `verify`, or `compile` during import. The stock LVGL binding evaluates a generated 223,886-byte ABI expression even when its Python module is cached. That expression took 5.81 ms host CPU, including parsing, and is shared across both arms. Host imports succeeded with socket connect and file locking blocked, and source inspection places the DRM open in `Display.__init__`. Bytecode reduces host import CPU, but the effect on the printer’s timeout remains unmeasured. [Import trace](importtime.log) · [Cold and warm import profile](import-profile.log)

## Tunable readback

| Runtime setting | Requested opt-in value | Before and after final panel attempt |
| --- | ---: | ---: |
| `vm.compaction_proactiveness` | 0 | 20 |
| `drm.vblankoffdelay` | 200 | 5000 |
| `netdev_budget_usecs` | 2000 | 6666 |
| `netdev_budget` | 64 | 300 |

All four remain off by default in the export. The successful and forced-abort save/restore tests used local files. The hardware attempts completed no tunable arm, including either network budget. [Original values](evidence/pair-E0q8Qh/tunables.before) · [Readback](evidence/pair-E0q8Qh/tunables.after)
