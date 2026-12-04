# Architecture

The app is one Python process (`app/main.py`) running under a small shell supervisor (`app/kobra-ui.sh`). Native
helpers handle boot art, transitions and frame codecs. The app talks to Klipper only through Moonraker
and draws straight to the display controller with DRM/KMS.

```mermaid
flowchart TB
  subgraph SVC[Printer services]
    K[Klipper / gklib<br/>nice −5]
    MR[Moonraker :7125]
    K3[K3SysUi<br/>stock UI, paused]
  end

  subgraph KUI["90-kobra-ui (Rinkhals app)"]
    SUP[kobra-ui.sh<br/>supervisor]
    BP[boot-player<br/>native Wi-Fi wait]
    subgraph APP["main.py (Python 3.11 + LVGL 9)"]
      IN[queued_pointer<br/>ordered evdev]
      MC[moon.py<br/>WS subscriptions + HTTP commands]
      ST[UI state]
      PM[printmode<br/>RICH / LEAN]
      MB[memory_budget<br/>adaptive RAM]
      VW[retained views<br/>Home · Filament · Files · Controls · Settings]
      IN2[instant_nav<br/>CMA snapshots]
      TR[ui_transition<br/>NEON compositor .so]
      KD[kms_display<br/>atomic flips]
      H3[hero3d<br/>turntable + tint]
    end
    TW[hero_tint_worker<br/>nice +19]
  end

  MR <-- WebSocket / HTTP --> MC
  MC --> ST --> VW
  ST --> PM
  PM --> VW & IN2 & H3 & MB
  MB --> IN2 & H3
  IN --> VW
  VW --> IN2 --> TR --> KD
  VW --> KD
  H3 --> VW
  TW -. tinted frame cache .-> H3
  KD --> PANEL[(800×480 panel<br/>DRM/KMS)]
  SUP -- SIGSTOP --> K3
  SUP --> BP -- handoff receipt --> KD
  SUP --> APP
```

## Process model

| Piece | Role |
|---|---|
| `kobra-ui.sh` | Supervisor started by the Rinkhals app manager. It waits for the Wi-Fi gate, pauses `K3SysUi` (stock starts `wpa_supplicant`/`udhcpc`, so it has to run first on setups that retain stock), starts the boot player on a cold takeover, then runs `main.py` and restarts it if it exits. Exports `UI_NICE=10`, appends the vendor library dir for the Python child, and restores fbcon and brightness on exit via `kms_restore.py`. |
| `main.py` | The UI: views, state machine, command flows. |
| `boot-player` | Static C binary that draws the boot and Wi-Fi-wait screen on fb0 from packed `boot-assets/` before Python is up. |
| `hero_tint_worker` | Static C binary that pre-bakes filament-tinted hero frames into `cache/hero/` at nice +19. It exits when the app exits or when `MemAvailable` drops below its floor. |
| `artifacts/ui_transition.so` | NEON row compositor loaded with `ctypes` for slide and fade transitions. |

**Crash policy.** The supervisor treats "can't reach Moonraker" as "printing". During a print it only restarts the
UI. After three crashes in 60 s *with a confirmed idle state*, it writes `.skip-once` and reboots once into the
stock screen. That's needed because K3SysUi can't repaint after being paused.

## Display path

- **KMS first.** `kms_display.py` submits asynchronous atomic flips of XRGB8888 pages, three pages when available.
  The panel is mounted upside down, so damaged regions are rotated 180° in software before they reach a page. If
  KMS isn't available, it falls back to a fused, rotated fbdev path (`fbdev_180.py`). While idle, KMS mirrors
  confirmed shadow damage to fb0 after 500 ms of quiet, capped at 2 s from the first unmirrored update. A
  mirror that comes due during a transition waits for the next usable confirmed shadow. Graceful shutdown
  can read back the final confirmed scanout if needed.
  [#35](https://github.com/Maximus-Regent/kobra-s1-touchscreen/pull/35)
- **Retained views.** The five rail views (Home, Filament, Files, Controls, Settings) keep their widget trees.
  Updates mutate them in place, and a view rebuilds only when its signature changes.
- **Instant navigation.** During idle time, `instant_nav.py` captures fresh snapshots of rail pages into
  CMA-backed scanout buffers. A tap on a cached destination can present at once (a "cut") or supply the endpoint
  for an animated transition. Destination repair or a bounded full recapture can supply a fresh endpoint.
  If preparation exceeds its budget, navigation can fall back to a cut. Freshness checks cover printer status
  and the hero and ACE state. Recent touches, pending drawing and active composites defer capture.
- **Transitions.** `ui_transition.py` + `ui_transition.so` composite the outgoing shadow and cached destination
  with NEON. Slides use seven slots and fades use seventeen. With three KMS buffers the native loop prepares the
  next frame while one flip is outstanding. The native loop consumes DRM completions with the GIL released
  and flips directly to the cached destination at the endpoint. A press mid-transition finishes it and
  swallows the contact until lift. LEAN mode uses cuts.
  [#35](https://github.com/Maximus-Regent/kobra-s1-touchscreen/pull/35)

## Input

`queued_pointer.py` reads `/dev/input/event0` in order and queues complete contacts. Stock LVGL evdev polls the
latest state, so it drops a short tap that falls inside a long UI tick. The ordered reader delivers 6/6 taps
across a 300 ms stall where stock delivers 0/6. The reader stops dispatching at each release, so a view change
lands before the next buffered tap. `touch_gesture.py` adds slide-off cancel, drag-vs-tap discrimination and
short flings. The first touch on a dimmed screen only wakes it and is consumed through lift. `reset_touch_axes()`
writes an X/Y = −1 frame at start: the kernel drops repeated ABS values, so without it the first tap at the same
pixel would read as (0, 0).

## Moonraker client

`moon.py` does a bounded HTTP bootstrap before the first frame. After that it subscribes over `/websocket` to
the printer objects it needs and consumes status, file-list, light and history notifications, with keepalive and
reconnect backoff. Fresh status resets that backoff.
[#32](https://github.com/Maximus-Regent/kobra-s1-touchscreen/pull/32)

Moonraker publishes raw state at full resolution. Its `live_notify` callback raises `LIVE_STATUS` for changed
values relevant to the visible view, so the UI can update live regions on its next eligible frame. Unchanged
display values can skip that wake. Structural changes use the normal notification path and refresh the view
state. Attention changes bypass ordinary coalescing.
[#30](https://github.com/Maximus-Regent/kobra-s1-touchscreen/pull/30)

`Moon.send()` registers a pending command by key and wakes the UI as soon as the command is queued.
Separate normal, urgent and long-running HTTP queues keep a slow action from blocking every control.
The pending record suppresses identical in-flight requests, tracks the latest intent for controls such as
heaters, and uses completion and readback to update the UI and surface failures.
[#32](https://github.com/Maximus-Regent/kobra-s1-touchscreen/pull/32)

Gotchas the client works around:

- Rinkhals `MMU_*` macros swallow the rest of a multi-line G-code script and report success even when they fail.
  The app sends `M104 S0` and similar commands separately. Load and unload read back both `mmu.gate` and
  `mmu.filament`. If either field is missing, the operation remains unconfirmed and a runout load cannot
  unlock Resume on the strength of that reply. Dryer commands verify dryer status separately.
- Moonraker doesn't list `.gcode.3mf`, so the app scans the gcodes directory itself. Files received while the
  clock read 1970 sort by their `MMDD-HHMM-` name prefix.

## PrintMode

`printmode.py` picks one of two policies and applies it to motion, caches and scheduling:

| | RICH | LEAN |
|---|---|---|
| When | ≥ 10 s of *confirmed* idle | printing, paused, preheating, local commands, pending start, MMU activity, stale or unknown state |
| Priority | nice 0 | nice 0 with confirmed idle telemetry, nice +10 with active or unknown state |
| Transitions | animated slide or fade | cuts |
| Hero | idle spin + drag | frozen idle motion, drag still works |
| General refreshes | full rate | 2 Hz |
| Thumbnails | prefetch neighbouring pages | visible page only |
| Caches | grow into free RAM | speculative work stops, releasable caches shed |

The switch to LEAN drops priority at once. The visual switch and cache release wait for the current gesture or
transition to finish, so nothing tears mid-animation. Attention changes (errors, runout) paint immediately in
both modes. `gklib` runs at nice −5 and the UI never goes below 0.

Both modes coalesce new display values over one LVGL frame. Moonraker keeps raw readings at full resolution.
In LEAN, routine label refreshes run at most twice a second. Print attention and pending command changes can
refresh immediately. While a print is active or Done is visible, awake live views refresh within five seconds
even when the raw sample produces no wake.

## Memory

`memory_budget.py` and `rich_tints.py` implement an adaptive policy based on `MemAvailable`:

- **Grow** above 48 MiB: in order, five rail snapshot pages, the symmetric Files window, tint packs for every
  loaded colour, then extra thumbnail previews.
- **Soft-shed** below 44 MiB: stop speculative admissions, unmap unbound previews and speculative tiles, retire
  unbound snapshots until three remain. The target is to finish within ~2 s once surfaces are idle.
- **Hard-shed** below 40 MiB keeps at most one cached snapshot. The RICH RSS ceiling is ~90 MiB,
  and LEAN aims for ~42 MiB steady.
- After cache shedding or startup warmup, the app queues one `malloc_trim` (uClibc 1.0.44 exports it) at idle.
- The app sets `oom_score_adj=250` so the kernel reclaims it before print services.

Asset caches use `MemoryBudget.register_cache(name, order=..., cost_kib=..., shed=...)`. The UI thread sheds
in ascending order: surface copies (5), thumbnail previews (10), Files grid (11), spool images (12),
glyphs (20), hero frames (30) and rail snapshots (40). Surface copies and spool images shed under memory
pressure. Without pressure, LEAN sheds thumbnails
on entry and after retiring views. It preserves the visible Files page.
Names break ties. Keep footprint reads O(1) and preserve displayed objects in shed callbacks. The glyph cache
reports zero KiB because TinyTTF does not expose its resident footprint, and requests trimming when it clears.
Cache owners use `can_grow(extra_kib)` before speculative allocations.
[#23](https://github.com/Maximus-Regent/kobra-s1-touchscreen/pull/23)

`KOBRA_ADAPTIVE_RAM=0` restores the fixed budget (shed below 66 MiB, resume at 70 MiB, with tint worker
start/stop/abort at 68/66/63 MiB).

## Home hero and Filament

- **Home** reads the dimensions, frame count and angle step from the turntable manifest
  (`hero/kobra_printer/`, light-on and light-off XRGB8888 frames in raw, zlib or LZ4 block format).
  During a drag, the UI thread decodes the latest requested pose on the render tick. A background
  reader handles other requests and prefetches during animation. The two paths share one decoder,
  and the UI thread switches the image and its layers. The decoded cache holds up to four frames
  and 3 MiB. PrintMode and the memory policy shed it while the displayed frame stays pinned.
  `hero_tint_worker` builds the separate on-flash tint cache. Live filament layers cover missing frames.
- **Filament** shows the ACE Pro as one 384×296 still (`assets/ace/`). `ace_widget.py` composites per-slot spool
  tints, empty-bay patches, the selection ring and the bay LED in the same frame.
- Layout constants live in `hero_layout.py` and are shared with the boot player, so boot and Home line up
  pixel for pixel.

## Thumbnails

Moonraker metadata and sliced 3MF archives supply embedded plate images. The app ranks the
decodable previews by pixel area within its 4 MiB decoded-source limit. The Files grid, Start
sheet and active Print screen share one nice +19 worker. It decodes with libpng, composites onto
the destination well before downsampling with the vendor Lanczos scaler, and hands LVGL only
final-size XRGB pixels. Small previews keep their original resolution.

Files keeps the visible page and can read ahead one page in each direction in RICH. Read-ahead starts
after the visible thumbnail batch reaches scanout and the display has been quiet for two seconds.
Input cancels speculative work at decode and conversion checkpoints.
A 16 MiB flash LRU serves final-size grid and preview pixels, with mapped pages faulted in on the
worker. Preview residency is capped at 4 MiB. LEAN or adaptive pressure drops off-page tiles and
unpinned previews. Files, Start and Print show a loading caption after a 200 ms grace period.
A ready preview whose source is at most 32 px on each axis gets a low-resolution caption. The
caption sits outside the subject and the image remains at native size. Absent or failed previews
show the unavailable treatment.

## Boot and handoff

1. The supervisor waits for the WLAN gate. On setups that retain K3SysUi for Wi-Fi, it pauses stock after
   the gate and checks retirement off the render thread.
2. On a cold takeover, `boot-player` draws the hero and Wi-Fi status on fb0 from `boot-assets/`, baked
   from the shipped Home turntable. It can use a static frame if vsync is unavailable.
3. `main.py` builds Home and uses the handoff receipt to preserve the player's last frame through the first
   KMS flip, then reveals Home. A warm restart skips the boot player and presents the first view before
   warming temperature glyphs and starting Moonraker background workers.
4. On wake, the app submits the retained view before fading up the backlight. The first contact is consumed
   through lift, and a late runout can wake an already paused printer.

See the merged wake and boot changes in [#31](https://github.com/Maximus-Regent/kobra-s1-touchscreen/pull/31)
and the shared Home and boot assets in [#41](https://github.com/Maximus-Regent/kobra-s1-touchscreen/pull/41).

### Startup parser budget

At 65,536 parser tokens CPython grows its token array while compiling `app/main.py`. The x86-64
check documents about 4 MiB of extra startup allocation at that step. Cache wiring and shared drawing
helpers now live in `memory_budget.py` and `ui_type.py`. Keep new helpers in separate modules. `scripts/verify.sh` warns below 2,000 tokens of headroom and fails at the limit.
See [#40](https://github.com/Maximus-Regent/kobra-s1-touchscreen/pull/40) and the separate A7 arm in
[PERFORMANCE.md](PERFORMANCE.md#wave-3-panel-results).

## Source map

| File | Responsibility |
|---|---|
| `main.py` | App, views, flows, run loop (`select` on input + DRM, LVGL and flip deadlines) |
| `moon.py`, `moonwire.py` | Moonraker client, minimal RFC 6455 WebSocket |
| `printmode.py`, `ui_priority.py` | RICH/LEAN policy, nice management |
| `memory_budget.py`, `rich_tints.py`, `heap_trim.py` | Adaptive memory policy, tint-pack admission, `malloc_trim` |
| `kms_display.py`, `kms_restore.py`, `kms-tunables.sh`, `fbdev_180.py` | Scanout, recovery, optional kernel tunables (all off by default) |
| `instant_nav.py`, `ui_transition.py`, `ui_motion.py` | Snapshots, transitions, motion tokens |
| `queued_pointer.py`, `touch_gesture.py`, `ui_events.py` | Input |
| `hero3d.py`, `hero_codec.py`, `hero_tint.py`, `hero_layout.py`, `turntable.py`, `ace_widget.py` | 3D assets |
| `thumbs.py`, `thumbs_lv.py`, `thumb_cache.py`, `files_thumb_pixels.py` | Thumbnails |
| `boot_handoff.py`, `waiting_art.py` | Boot player handoff, waiting and offline art |
| `perfmon.py` | Opt-in perf CSV hook (`KOBRA_PERF=1`) |
