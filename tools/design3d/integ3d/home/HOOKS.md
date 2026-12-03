# Retained Home turntable hooks

The integ track wires the [Home adapter](hero3d.py) when it ports Design r5. Ship the executable ARM [tint worker](hero_tint_worker) next to `hero3d.py` and `hero_tint.py`. Home draws live filament when the executable is absent. The app checks `MemAvailable` immediately before launch and starts at 68 MiB or above. During a job it cancels below 66 MiB, reaps the child on the next poll that observes exit, and leaves completed frames for resumption after the start gate passes. The native child independently aborts below 63 MiB. Printing and detach also stop the job. Build the host and ARM workers with [build-tint-worker.sh](build-tint-worker.sh).

**Snapshot API target.** §4 and §5 target instant-nav's FRESH + HERO-HOOK deltas as rebased onto integ's NOFLASH tree. At 20:22 that rebase was `scratch/perf/instant-nav/rebased/gate/`, built on `scratch/integ/sprint-stack/L8-kms-idle-noflash-memgate-scaler/app` (`main.py` SHA-256 `0c387b4869fc4b4e558e104c3e1533fefaa1a65611313e07db036bd8229b094a`). The function and attribute names are the contract. Line anchors may move while instant-nav finishes the rebase. FRESH removed `RailSnapshots.hidden_changed()` and `Entry.damage`, so this document no longer uses either.

**Other anchors.** The remaining sections link to `scratch/integ/stack/L8-pre-kms/app` (`main.py` SHA-256 `46b682ece9a929d10b9132c8c7354743e43eaa6614b12b8645e42385ae82f8fc`). The rebased tree doesn't yet carry idle's `PATCH-VIEWDEADLINE-DELTA.diff` or moonclient's `PATCH-MMU-DELTA.diff`, and §4 and §6 depend on both. Bootscreen's rebase owns the NOFLASH form of the §7 boot wiring. Leave `KOBRA_HERO_INTRO` unset in production. Ordinary Home starts at frame 0. A verified boot-player receipt follows the startup handoff in §7.

## 1. Home activation

`App.activate_view()` loads normal destinations with `lv.screen_load(screen.root)`. For a snapshot hit, `App.show_view()` calls `RailSnapshots.activate(screen)`, which also loads the root, with the screen-load invalidation suppressed. Use `lv.screen_active()._pointer == home.root._pointer` for `can_animate`. `App.use_view()` temporarily assigns `self.current`, `self.scr`, `self.upd`, and `self.cache` during `refresh_hidden()` and `prepare_snapshot()`. Those assignments also happen for prebuilt Home.

**Missing** Home-specific suspension on root unload. Register `SCREEN_UNLOADED` on `home.root` with `widget_event()` and call `hero.suspend()` to preserve the presented angle. If a rail transition is in flight, `snapshots.transition is not None` can keep the hero idle until live scanout resumes. [L8 activation](../../../integ/stack/L8-pre-kms/app/main.py#L1358) · [Snapshot activation, rebased](../../../perf/instant-nav/rebased/gate/instant_nav.py#L217)

## 2. Modal open

`App.modal_open()` returns `self.overlay is not None or self.toast_modal`. Include it in `can_animate` and suspend when a modal opens. While the modal freezes Home, defer hero light and tint paints. [L8 modal predicate](../../../integ/stack/L8-pre-kms/app/main.py#L1752)

## 3. Dim and wake

`App.dim()` sets `self.dimmed`. `App.wake()` clears it and sets `self._wake_pending`. Include both flags in `can_animate` and suspend on dim. `wake_on_press()` consumes the press that wakes the panel. `App.run()` clears `_wake_pending` immediately before `show_bright_frame()`, which services the display, refreshes LVGL, waits for KMS presentation when available, and then restores brightness. Home keeps its current angle through that path. [L8 dim and wake](../../../integ/stack/L8-pre-kms/app/main.py#L1189) · [L8 wake loop](../../../integ/stack/L8-pre-kms/app/main.py#L3239)

## 4. Hidden tint and lamp changes

FRESH tracks freshness with a revision on each `View`. There's no damage set and no hidden-change call.

- **Revision.** `View.snapshot_revision` starts at 0. `App.refresh_parts()` increments it when any retained part returns True. The label writers also increment it when they change something: `setx`, `set_formatted`, the top-bar lamp, the Home status dot and print progress.
- **Hidden refresh.** `refresh_hidden()` and `prepare_snapshot()` run `refresh_parts()` under `use_view(screen)`. A change in a hidden part therefore counts against the hidden `View`.
- **Capture record.** Each capture stores four things on the `Entry`:
  - `revision`;
  - `stamp`, from `App.snapshot_stamp(screen)`: the wall-clock minute, the lamp, and the dryer minute;
  - `view_key`, the §5 key;
  - `dirty = False`.

  `RailSnapshots.invalidate()` sets `dirty` on the active root's entry whenever an `INVALIDATE_AREA` arrives.
- **Reuse.** `RailSnapshots.matches(entry, screen, stamp, view_key)` reuses a page only if the screen, revision, stamp and key all match and the entry isn't dirty. `candidate(previous, screen, parts_changed, stamp)` also rejects a busy view, and a view whose `parts_changed()` is true.

For Home, add `hero.update(colour, allow_intro=False)` to `View.parts` and return its result. A tint, lamp or angle change on a hidden Home then bumps Home's revision with no further call.

If the hero ever paints a hidden Home outside `refresh_parts()`, add `home_view.snapshot_revision += 1` at that spot. LVGL raises no `INVALIDATE_AREA` for a root that isn't loaded, so nothing else will mark the page stale. Today the adapter has no such path. `poll_tint()` only swaps live pixels for baked pixels, and the two are identical. The §5 key also catches a lamp or colour change that's published before the part runs. [Rebased revision bump](../../../perf/instant-nav/rebased/gate/main.py#L1489) · [Rebased hidden refresh](../../../perf/instant-nav/rebased/gate/main.py#L1500) · [Rebased match](../../../perf/instant-nav/rebased/gate/instant_nav.py#L182)

**Loaded filament: available.** The moonclient track's delta, `scratch/perf/moonclient/PATCH-MMU-DELTA.diff`, adds `COMMON_FIELDS['mmu'] = ['filament', 'gate', 'gate_status', 'gate_color']`, so the WebSocket carries them on **every** view. Their host test changed the tint blue → bare → red on the retained Home while Files was active. The retained Home part reads the colour from there on each refresh: `colour = loaded_filament_color(self.st().get('mmu'), parse_hex)`, then `return hero.update(colour, allow_intro=False)`. In the active `upd` callback, pass `allow_intro=not self.touching()` instead. Don't cache the colour in the view. The part must read it from `_state` on every refresh, so a hidden change bumps Home's `snapshot_revision`. Unknown filament or gate −1 yields the bare tube. Include `moon.light` in the Home update trigger because it is published separately from `_state`. Run `update()` before `poll_tint()` for the same colour so the retained part observes the change. [L8 status fields](../../../integ/stack/L8-pre-kms/app/moon.py#L30)

## 5. Snapshot freshness

Active hero draws use normal LVGL invalidation. `RailSnapshots.invalidate()` receives `INVALIDATE_AREA` for the loaded root and marks that entry dirty. Keep that path for drag, flick, idle return, light and tint.

**Idle gate and freshness key: available.** The instant-nav track's delta, `scratch/perf/instant-nav/PATCH-HERO-HOOK-DELTA.diff` (registration snippet in `scratch/perf/instant-nav/REPORT.md`), adds two optional providers to each `View`: `snapshot_busy` and `snapshot_key`. Both default to `None`.

- **Capture.** `capture_one()` skips any view whose `snapshot_busy()` is true. It reads the key, runs `prepare_snapshot()`, then reads the key again. If the key moved, or the view became busy, it abandons that capture.
- **Present.** `show_view()` presents a cached page only when `matches()` holds, including the key recorded at capture. Otherwise it takes ordinary activation until the next idle capture.
- **Idle gate.** In the rebased tree, `App.run_idle_work()` also does no idle work at all while the current view's `snapshot_busy()` is true. It waits `IDLE_FRAME_GAP` (600 ms) after the last flush or scanout and `IDLE_TOUCH_GAP` (2 s) after the last touch. It yields to pending input. Their host test used the real `Hero3D`: after an angle change and a colour change while Home was hidden, it rejected the obsolete page. Register on the retained Home `View`, next to `wake_deadline` (§ idle return):

```python
hero_color = lambda: loaded_filament_color(self.st().get('mmu'), parse_hex)   # live, from _state
home_view.snapshot_busy = lambda: hero.boot_frozen or hero.phase != 'idle' or hero.timer is not None
home_view.snapshot_key = lambda: (hero.frame, bool(self.moon.light), hero_color(),
                                  hero.ok and hero.image is not None)
home_view.parts.append(lambda: hero.update(hero_color(), allow_intro=False))
```

- **The key holds the *desired* lamp and colour**, the live `moon.light` and the live `mmu` colour, not what the hero last drew. A page captured before a tint job finishes is therefore never reused once the state has moved on.
- **Live and baked pixels are identical at the same key** (288 exact comparisons), so a cached page stays valid while the tint worker switches the hero from live compositing to the baked cache.
- **`snapshot_busy` covers the frozen boot pose and the hero's own motion**, which `MOTION.tracks` doesn't see:
  - a drag reports `phase == 'drag'` while pressed;
  - flick, settle, idle return and the boot continuation report their motion phase and keep `hero.timer` set until the last frame.

  None of them is captured mid-motion.

[Rebased candidate order](../../../perf/instant-nav/rebased/gate/main.py#L1393) · [Rebased capture, busy, key and match](../../../perf/instant-nav/rebased/gate/instant_nav.py#L112) · [Rebased idle gate](../../../perf/instant-nav/rebased/gate/main.py#L1587) · [Fresh delta](../../../perf/instant-nav/PATCH-FRESH-DELTA.diff) · [Hero hook delta](../../../perf/instant-nav/PATCH-HERO-HOOK-DELTA.diff)

## 6. Ownership, attachment and deletion

**Missing** the Design r5 printer slot in `App.scr_home()`. L8's `hero` Region holds the last-file thumbnail, and `Region.update()` deletes its children on data changes. At construction of the Design r5 retained Home `View`, create one `Hero3D` with `self.disp`, `self.touch`, the state callbacks, `self.guard`, `is_printing=self.printing`, `widget_event` and `delete_widgets`. Set the initial loaded colour and call `attach_home(home.root)` once for that root. The shared placement is `(104, 52)` with a `336 × 428` image. On failure use the Design fallback. Preserve the image across visits and use `suspend()` on leave. [L8 Home](../../../integ/stack/L8-pre-kms/app/main.py#L1947) · [L8 retained containers](../../../integ/stack/L8-pre-kms/app/main.py#L747)

L8's `delete_widgets()` dispatches LVGL `DELETE` during root disposal. The adapter's image handler calls `detach()`, clears the image and layer handles, cancels motion and terminates its owned tint worker. Use the existing deletion helper for the retained root. [L8 lifecycle helpers](../../../integ/stack/L8-pre-kms/app/main.py) · [Adapter lifecycle](hero3d.py#L396)

Use `_down()` and `_up()` on active Home to forward `interaction()` so touches outside the hero cancel motion and restart the idle dwell. Keep `self.printing()` in the animation gate.

**Idle return: available.** The idle track's delta `scratch/perf/idle/PATCH-VIEWDEADLINE-DELTA.diff` adds a per-`View` `wake_deadline` provider. `App.next_update()` consults it only for the current, active view, and only when there's no finger, modal, dim or pending wake. Wire it in the Design r5 Home port with exactly this contract:

1. **Register the adapter's no-argument provider on the retained Home `View`.** It returns `hero.return_due` only when the hero is attached, eligible, idle and away from frame 0. It returns `None` while the boot frame is held, during contact or motion, and at rest.
   ```python
   home_view.wake_deadline = hero.wake_deadline
   ```
2. **Add `hero.update(colour, allow_intro=not self.touching())` to Home's `upd` callbacks.** That's the due work. When the deadline passes, the scheduler wakes, `refresh_labels()` runs the callback, and `update()` starts the return-to-rest animation. Keep the same call in the retained Home part as well, and return its result there. That's how a light or tint change on a hidden Home bumps its `snapshot_revision` (§4). The call is idempotent, so both places may run in one tick.
3. **Call `self.request_update()` from any code that changes eligibility outside a tick.** That includes modal close, `show_bright_frame()` after wake, the end of a print, and Home's activation. Without it the scheduler sleeps past a deadline that has just become valid. A gesture's release already resets `return_due` inside the adapter.

[L8 input hooks](../../../integ/stack/L8-pre-kms/app/main.py#L1063) · [L8 update scheduler](../../../integ/stack/L8-pre-kms/app/main.py#L1609) · [View deadline delta](../../../perf/idle/PATCH-VIEWDEADLINE-DELTA.diff)

## 7. Boot player and first present

1. `kobra-ui.sh:start_boot_screen()` owns the optional player before Python starts. It exports `KOBRA_BOOT_STAGE`, `KOBRA_BOOT_HANDOFF` and `KOBRA_BOOT_PID` when the player assets are available. `show_splash()` supplies the static fallback. [L8 supervisor](../../../integ/stack/L8-pre-kms/app/kobra-ui.sh#L59)
2. `App.__init__()` registers `startup_frame()` for `REFR_READY` and calls `render()`. Build the hero's first frame as part of that Home layout when Home is the selected first view. `App.activate_view()` completes layout, calls `finish_boot_player()` while `boot_player_pending`, stores `boot_frame` and `boot_pack_id`, clears the pending flag, then loads the root and requests a frame. The handoff releases the player's framebuffer ownership before Python builds the display pipeline. Keep the hero's first attachment a composition step without an independent framebuffer present. [L8 boot handoff](../../../integ/stack/L8-pre-kms/app/main.py#L81) · [L8 activation](../../../integ/stack/L8-pre-kms/app/main.py#L1420)
3. After `render()`, `App.__init__()` creates the display pipeline and calls `show_bright_frame()`. `startup_frame()` waits for display completion with `present(wait_all=True)` when a pipeline exists, marks `first_frame_rendered`, and releases `Moon.start_background()`. It keeps the callback until the first successful Home refresh if another view painted first. Hero attach composes frame 0 using the status available at build time. With deferred background work, `Moon._initial_status()` requests the Home fields before the websocket starts. `Moon.light` starts as `None`, which the adapter treats as light off until the light update arrives. Keep first paint independent of tint generation and subsequent lamp or filament updates. [L8 first present](../../../integ/stack/L8-pre-kms/app/main.py#L904) · [L8 initial status](../../../integ/stack/L8-pre-kms/app/moon.py#L417)

The bootscreen track supplies the remaining wiring in its integration delta. In `App.finish_boot_handoff()`, claim the receipt with `BootFrame.claim()` and let `BootReveal` call `hero.adopt_boot_frame(receipt)` before `lv.screen_load()` and the first present. The adapter checks the angle, geometry and SHA-256 of the decoded light-off base. It holds those exact pixels through the reveal. On fade completion, `BootReveal` calls `hero.release_boot_frame(resume=True)` to advance three consecutive angles. The last frame holds for 300 ms, then the hero eases back to frame 0 by the shortest path. Touch cancels the boot return and restarts the regular six-second dwell on release. A missing or invalid receipt leaves the ordinary first Home frame in place. Leave `KOBRA_HERO_INTRO` unset. [Boot integration delta](../../../perf/bootscreen/PATCH-INTEG.diff) · [Merge handoff](BOOT-MERGE.md)

## 8. Status on the printer display

Ship `hero_display.py`, the ARM `libhero_display.so`, and the `status_faces/manifest.json` and `status_faces/faces.bin` beside `hero3d.py`. The printer pack declares its optional display layers in `manifest.json`. The first Home attach uses the base frame. Apply the initial live status after first present, then include it in the normal retained Home refresh.

Use the snapshot already passed through the Moonraker state path. Call `printer_face_status(self.st(), accent=accent(self._feed_color()), target=target, runout=runout)` from `hero_display.py`, where `target` is the existing nozzle target override and `runout` is the app's existing runout classification. Supply the normal nozzle target and pause reason to the Home subscription where the current integration only supplies temperature and print state. Printing progress comes from `virtual_sdcard`, `display_status` or `print_stats`, as available. The selector quantizes progress to integer percentages and heating readouts to whole degrees.

Printing uses the supplied filament accent or SPEC `SILVER`. Heating uses faces-local `HEAT` (`#FF9038`) and returns `None` for the accent. Its progress is the rounded current-to-target percentage, clamped to 0–100. A `None` override uses the snapshot target. An effective target of zero or a missing target leaves the normal state in place. Both faces take their `S` track colour from the status-face manifest.

Call `hero.set_display_status(status)` in Home's `View.parts` and include its returned change in the part result. Use the same setter for a lean Home that skips ordinary animations, so progress or a new status refreshes the static frame. Include the desired `status` tuple in §5's `snapshot_key`, along with the existing lamp, angle and filament values. The setter can run while the boot frame is held. The display paints after the handoff releases the frame. The current `Hero3D.update()` signature and call order also apply to the display pack.

Retain the compact Home top-bar label in its existing status slot. Use `display_status_text(status, compact=True)` and show the label if the hero is hidden by Home layout or `hero.shows_display_status` is false. The one-word copy leaves room for the nozzle reading and the rest of the top bar. Register `hero.on_display_visibility` for the Home widget lifetime to update the fallback when a swipe crosses between visible and invisible display angles. That callback receives the display visibility as a boolean. Refresh the fallback when the app changes the hero's visibility overall, and clear the callback when disposing or replacing the Home widgets. Other views use their existing status labels. [Bake contract](DISPLAY-BAKE.md) · [Mock and measurements](DISPLAY-REPORT.md)

## Scrub pacing

Keep L8's 13 ms `ui_motion.FRAME_MS` pacing for the hero timer and LVGL refresh. `App.run()` already services queued pointer input, `lv.timer_handler()` and the display without waiting for the slower status update. Pointer events update the desired angle. The timer loads a frame only when the latest quantised angle changes. Keep the drag path free of synchronous metadata, thumbnail and snapshot work. [Motion tokens](../../../integ/stack/L8-pre-kms/app/ui_motion.py#L23) · [L8 main loop](../../../integ/stack/L8-pre-kms/app/main.py#L3239)

Use `App.touching()` and the hero's `tracking` flag to defer `Region.update()` and `refresh_parts()` during Home tracking. `App.update_screen()` already skips structural refresh while `finger = self.touching()` is true. Preserve that gate for hero and thumbnail parts, including updates triggered by new Moonraker data. Refresh deferred state after release, keeping the same hero image and descriptors across the drag. [L8 retained refresh gate](../../../integ/stack/L8-pre-kms/app/main.py#L1653)

## Verification

[check-host.sh](check-host.sh) reuses the full-pack pixel, motion and worker checks. [check-retained.py](check-retained.py) exercises the lifecycle helpers from the L8 source with host LVGL. On a bare-tube start the adapter reads only the selected lamp's rest frame. The [runtime report](../../RUNTIME-REPORT.md) records panel measurements from the Design-base hold.
