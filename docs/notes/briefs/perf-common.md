# Kobra S1 screen app — "make it feel like an iPhone" performance push (common brief)

## MACHINE (read first): the Windows workstation, Windows 11 + WSL
This work moved from the owner's Mac to the Windows workstation (192.0.2.156, on the printer's LAN). Everything runs
inside **WSL Ubuntu-24.04** (user `z`): `ssh kobra`, `scp`, bash scripts, python3 (+Pillow) all work there.
- Files: WSL `/home/z/kobra/` == Windows `C:\Users\<user>\kobra-s1\` (same folder; `~/kobra` is a symlink
  to `/mnt/c/Users/<user>/kobra-s1`). `scratch/` below = `/home/z/kobra/scratch`, project = `/home/z/kobra/project`.
- From a Windows/PowerShell tool shell, run commands as `wsl -d Ubuntu-24.04 --cd ~ -- bash -lc '<command>'`.
  Multi-line or heavily quoted commands: write a .sh file under your track folder and run `wsl ... -- bash <file>`.
  Windows `ssh.exe` has NO key for the printer — always use WSL's ssh.
- Screenshots land as PNG in `scratch/shots-app/` (view them via the Windows path).

Read this whole file before starting. Your track-specific task is in the message that sent you here.

## Goal
The owner wants the custom touchscreen UI on their Anycubic Kobra S1 3D printer to feel as smooth as an
iPhone: as close to 60 FPS as the hardware allows during every interaction (press feedback, screen changes,
dialogs, scrolling, live numbers), and near-instant touch response. Be honest with numbers: measure before and
after on the real panel. Don't claim FPS you didn't measure.

## The system
- Hardware: single-core ARMv7 (Cortex-A7 class, `nproc`=1, BogoMIPS 48), 218 MB RAM (~90 MB free), no GPU.
  Panel 800x480, `/dev/fb0` 32 bpp, mounted upside down: the app renders with
  `disp.set_rotation(lv.DISPLAY_ROTATION._180)` (software rotation). Capacitive touch `fts_ts` on
  `/dev/input/event0` (MT protocol B), read via LVGL's evdev driver with an exclusive grab.
- Stock firmware (GoKlipper + Anycubic's own UI `K3SysUi`, which is SIGSTOPped while our app runs) + Rinkhals
  (custom firmware layer) which provides Moonraker on 127.0.0.1:7125 and a Python LVGL 9 binding (cffi) at
  `/useremain/rinkhals/.current/opt/rinkhals/ui/lvgl/` (`__init__.py` + `lvgl-arm-linux-uclibc.so`).
  Python 3.11 on the printer. BusyBox userland (no pkill/pidof; integer `sleep` only).
- Local reference copies of Rinkhals sources (binding, `lv_conf.h`, docs, Moonraker plugin):
  `/home/z/kobra/scratch/rk/`.
  Upstream project: github.com/jbatonnet/Rinkhals.
- The app (v2, freshly reviewed and fixed): **baseline snapshot** in
  `/home/z/kobra/scratch/perf/baseline/`
  (`main.py` ~1750 lines UI, `moon.py` Moonraker client with all I/O on threads, `kobra-ui.sh` supervisor,
  `app.sh`). Fonts (Inter TTFs, loaded with `lv.tiny_ttf_create_file`) live only on the printer at
  `/useremain/home/rinkhals/apps/90-kobra-ui/fonts/`.
  Architecture notes: screens are rebuilt from scratch on navigation and on "signature" changes (`render()`),
  live values update in place via `self.upd` callbacks from a 400 ms `tick` timer; the main loop is
  `run()` (lv.tick_inc + lv.timer_handler + sleep 10–50 ms). Read `main.py` top to bottom before changing it.
  Design spec: `/home/z/kobra/project/DESIGN.md`
  (dark UI, Bambu-Lab-like; rules: text ≥18 px, buttons ≥64 px, filled = tappable). Keep the look; improve the feel.
- A 3D-printer turntable image (pre-rendered frames) may later be added to the Home screen; keep image
  decoding/caching in mind.

## Where you work (strict)
- **Never edit** `/home/z/kobra/project/app/`
  and **never modify** the deployed app dir on the printer `/useremain/home/rinkhals/apps/90-kobra-ui/`
  (read it, and run its `app.sh start` to restore, only). The lead engineer integrates.
- Work only in your own folder `/home/z/kobra/scratch/perf/<your-track>/` (copy the baseline there first). On the printer use
  only `/tmp/<your-track>/` (+ `/useremain/tmp/<your-track>/` if you need more space; clean up after).
- Deliverables in `/home/z/kobra/scratch/perf/<your-track>/`: changed files, `PATCH.diff` (unified diff vs `perf/baseline/`),
  `REPORT.md` (what you changed and why, measured before/after numbers with method, anything you couldn't do,
  risks), and any tools you built.

## The panel is shared: lock it
Several agents work in parallel (this is a resumed run: an earlier attempt on the Mac was stopped mid-way; your track folder may already contain partial work, tools and notes — read them first and continue rather than restart; stale `/tmp/<track>` copies on the printer were deleted), but there is one physical screen. Before stopping the normal app or running
anything that draws or injects touches:
```
ssh kobra 'mkdir /tmp/panel.lock 2>/dev/null && echo "<your-track> $(date +%s)" > /tmp/panel.lock/owner && echo GOT || cat /tmp/panel.lock/owner'
```
If you didn't get it, wait (`sleep 30` locally, then retry); don't break someone else's lock unless its
timestamp is >15 min old. Hold it for ≤10 minutes per session; do all prep (copying files, building) before
taking it. To release: kill your own processes, restore the normal app, then `ssh kobra 'rm -rf /tmp/panel.lock'`.

### Running your copy on the panel (while holding the lock)
1. Stop the normal app: `ssh kobra 'cd /useremain/home/rinkhals/apps/90-kobra-ui && sh app.sh stop'`
   (K3SysUi stays paused; leave it alone, never kill or CONT it).
2. Start the fake Moonraker proxy (forwards reads to the real printer, swallows every POST/DELETE so no command
   reaches the machine; logs them to `/tmp/fake-posts.log`; overlay print state via `/tmp/fake.json` =
   `{"status": {...}}`): `scp /home/z/kobra/scratch/fakemoon.py kobra:/tmp/fakemoon.py` once, then
   `ssh kobra 'nohup python /tmp/fakemoon.py >/tmp/fakemoon.out 2>&1 </dev/null &'`. Read `/home/z/kobra/scratch/kfake.sh`
   for an example (it runs the *deployed* copy; you run yours instead).
3. Run your copy: `ssh kobra 'cd /tmp/<track> && ln -sfn /useremain/home/rinkhals/apps/90-kobra-ui/fonts fonts;
   KOBRA_MOONRAKER=http://127.0.0.1:7199 TZ="EST5EDT,M3.2.0,M11.1.0" nohup nice -n 10 python main.py >/tmp/<track>.out 2>&1 </dev/null &'`
   Example print-state overlay: see `/home/z/kobra/scratch/kfake.sh` usage in its header and `fakemoon.py`.
4. Restore when done (always, even on failure): kill your python + fakemoon (`ps | grep ... | awk '{print $1}'`),
   `rm -f /tmp/fake.json`, `ssh kobra 'cd /useremain/home/rinkhals/apps/90-kobra-ui && sh app.sh start'`, wait
   ~15 s and confirm `python main.py` (from the deployed dir) is running; then release the lock.

### Tools (in `/home/z/kobra/scratch/`)
- Screenshot: `bash /home/z/kobra/scratch/kdev.sh shot NAME` → PNG path (prefix names with your track). **Don't use
  `kdev.sh deploy`** (it overwrites the deployed app).
- Touch injection: `ssh kobra 'python /tmp/ktouch.py X Y [hold_s] [X2 Y2 slide_at_s]'` (logical on-screen
  coordinates as screenshots show them). If missing (reboot), `scp /home/z/kobra/scratch/ktouch.py kobra:/tmp/`. Read it: you
  may write richer gesture/injection tools (e.g. swipes with many intermediate points) in your own folder.
- `/home/z/kobra/scratch/perf/bench/` will gain shared measurement tools from the bench track during the day; use them if
  present, but don't wait for them.

## Hard safety rules (real machine)
- Never start a print, cancel, heat, move axes, home, load/unload filament, start the dryer, delete files, reboot,
  or send any G-code/POST to the real Moonraker (:7125). Test interactions only against the fake proxy (:7199).
  Light toggle against :7125 is the only exception (toggle it back).
- Don't touch Wi-Fi, K3SysUi, Rinkhals files, or anything outside your `/tmp/<track>` dirs. Don't fill the disk
  or RAM (check `free -m`; the printer has ~90 MB headroom).
- If the printer becomes unreachable or the screen stays broken, stop and say so in your report.
- No secrets in files or reports.

### Panel queue (lead rule, current version — supersedes earlier wording)
`/tmp/panel.next` on the printer is a FIFO queue, one line per waiting track: `<track> <unix-ts>`.
- Before taking the lock: `ssh kobra 'cat /tmp/panel.next 2>/dev/null'`. If the file exists and its FIRST line is not
  your track, don't take the lock — wait. If the first line is yours (or the file is absent) and the lock is free, take
  the lock, then remove only your line: `sed -i 1d /tmp/panel.next` (rm the file if it is now empty).
- To get in line, append your OWN line: `echo "<track> $(date +%s)" >> /tmp/panel.next` (one line per track at a time;
  never reorder or remove others' lines). Queue lines don't expire with age; the lead removes stale ones.
- When your turn comes, take the lock within ~3 min or the lead may drop your line.

### Printer memory (lead rule, after an OOM kill of K3SysUi at ~15:00 EST)
`/tmp` on the printer is tmpfs = RAM. Anything bigger than ~1 MB (frame sets, .so builds, captures, screenshot BMPs)
goes in `/useremain/tmp/<track>/` (flash); keep `/tmp/<track>/` small and delete leftovers. Before a session check
`grep MemAvailable /proc/meminfo`; keep it above 60 MB during runs; never hold more than ~10–15 MB of decoded images;
bound any RSS growth. If K3SysUi is missing from `ps`, stop and tell the lead (don't wait on `app.sh start`).

### Test copies must not impersonate the deployed app (lead rule, ~15:25 EST)
`main.py` writes `/tmp/kobra-ui-app.pid` (line ~1793) and logs to `/tmp/kobra-ui.log`. A test copy that writes the
same pid file makes `app.sh stop` kill the wrong process and leaves an orphaned deployed app running (happened:
two apps on the panel, −27 MB RAM). In EVERY copy you run on the printer, change those two paths to
`/tmp/<track>/app.pid` and `/tmp/<track>/app.log` (sed it in your run script). After `app.sh start`, verify
exactly ONE `python main.py` whose cwd (`readlink /proc/<pid>/cwd`) is the deployed dir.

### Quoting numbers (lead rule, after the bench review)
Run-to-run noise on this printer is large (same code: 10–75 % differences between sessions; background daemons
compete for the single core). Do NOT compare your numbers to BASELINE.md. Quote before/after only from runs done
back to back in the same panel slot (baseline copy, then your copy, ideally interleaved), with the same sampler
settings and warm caches, and report the spread. The bench track is adding an A/B mode + compare.py for this.

### Panel time is the bottleneck (lead rule, ~17:15 EST)
The queue is ~1 h deep. Use the panel ONLY for what needs real hardware (timing, touch, DRM/RGA, memory on the
printer). Do layout/functional/visual checks on the headless host renderer that matches the panel:
/home/z/kobra/scratch/design/host/README.md. Batch everything you need into one prepared session; hold ≤8 min.

## Kernel-crash hazard (added by the lead after two oopses)
- Reading `/proc/rknpu/volt` oopses the kernel on this firmware (NULL deref in rknpu_volt_show).
- Never glob, cat, find or grep -r across `/proc/rk*`, `/proc/rknpu`, `/sys/kernel/debug`, `/sys/class/*` or the device-tree. Read only specific, named files you know are safe.
- No writes to `/proc` or `/sys`, except your own process's settings.
- If you see "Oops" or "Internal error" in dmesg, stop and tell the lead.

## Stale-head rule (lead janitor, from 18:20)
- When your entry reaches the head of `/tmp/panel.next` and no lock is held, your waiter must take the lock within 3 minutes.
- Otherwise the lead's janitor drops your entry; it logs this to `scratch/lead/janitor.log`. Re-enqueue when you're actually ready.
- Only enqueue when your candidate is staged and your waiter is running.

## Queue polling budget (lead, 18:25; MANDATORY)
About 17 tracks polling the printer pushed its load to 17, spawned ~10 dropbear sessions plus Python processes (5–7 MB each), and caused SSH refusals and memory dips to 61 MB.
- **Never start Python on the printer to check the queue.** No `panel_queue.py peek` on the printer. Use one shell one-liner per check, e.g. `ssh kobra 'cat /tmp/panel.lock/owner 2>/dev/null; head -1 /tmp/panel.next'`, and parse it on the host.
- **Poll at most once every 45 s** while waiting. You have 3 min to take the lock once you're the head.
- **One SSH connection per check.** No parallel SSH from one track. Reuse a ControlMaster connection if you can.
- Don't stage files to the printer until you're the head and hold the lock.

## Don't kill other people's processes (lead, 18:20)
The lead's watchdog and janitor (`scratch/lead/*.sh`) were killed at 18:16. Never use `pkill -f` or `killall`, and never kill by broad pattern, on the WSL host or on the printer. Kill only PIDs you started and recorded yourself.

## Printer BusyBox gotchas (these caused failed holds on 12-02)
- `timeout` takes `-t N`: write `timeout -t 40 cmd`, never `timeout 40 cmd`.
- There's no `rmdir`, `pidof` or `pkill`. Release the lock with `rm -rf /tmp/panel.lock` in ONE step, after checking that the owner file is yours.
- An empty `/tmp/panel.lock` dir with no owner file blocks EVERYONE. If you see one, tell the lead; don't remove it yourself unless it's yours.
