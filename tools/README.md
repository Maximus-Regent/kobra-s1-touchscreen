# Tools

| Path | What |
|---|---|
| [`fakemoon/`](fakemoon/) | Fake-Moonraker test harness and touch injector for exercising every screen without touching the printer |
| [`icons/`](icons/) | Pixel-fitted icon pipeline: Lucide SVG sources → A8 and ARGB packs used by the app |
| [`assets/pack_turntable.py`](assets/pack_turntable.py) | Packs numbered frames for LVGL or transcodes layered Home packs to LZ4 or raw |
| [`tests/`](tests/) | Host regression tests for app behaviour, run against host LVGL |
| [`perf/`](perf/) | Per-track perf harnesses, panel sessions, analyzers and their reports (archived from the build sprint) |
| [`retirement/`](retirement/) | Stock-UI (K3SysUi) retirement kit: panel session, recovery and release verifiers |
| [`design/`](design/), [`design3d/`](design3d/) | Design and 3D host renderers, fixtures, pixel and contrast checks, look-dev sweeps |
| [`integ/`](integ/), [`review/`](review/), [`ux/`](ux/) | Integration panel checks, review and walkthrough harnesses, UX fix-round tests |
| [`dev/`](dev/) | Early dev helper `kdev.sh`: copy the app to the printer and screenshot the panel |

## Fake Moonraker

`fakemoon.py` is an HTTP and WebSocket proxy for port **7199**. GETs are forwarded to the real Moonraker
(`KOBRA_FAKE_REAL`, default `http://127.0.0.1:7125`), with print state overlaid from `/tmp/fake.json`. POSTs and
DELETEs are **swallowed** and logged to `/tmp/fake-posts.log`, so nothing reaches the printer. The overlay can
also simulate an outage (`"down": true`), a WebSocket-only disconnect (`"ws_down": true`) or a silent socket
(`"ws_stall": true`). Use `"post_delay_ms": 600` to hold the next POST replies, `"post_error": "…"` to reject
them, or `"post_disconnect": true` to close connections without replying. Combine these to test delayed
failures. The isolated `"live_print": true` fixture serves synthetic reads, with optional `"status"` and
`"light"` overrides for confirming commands.

```sh
export KOBRA_HOST=root@<printer-ip>
scp tools/fakemoon/{fakemoon.py,fakemoon_ws.py,moonwire.py,ktouch.py} $KOBRA_HOST:/tmp/
tools/fakemoon/kfake.sh start '{"status": {"print_stats": {"state": "printing"}}}'
ssh $KOBRA_HOST python /tmp/ktouch.py 40 96          # tap at logical (40, 96)
tools/fakemoon/kfake.sh set '{"status": {"print_stats": {"state": "paused"}}}'
tools/fakemoon/kfake.sh stop                         # back to the normal app
```

`ktouch.py X Y [hold_s] [X2 Y2 slide_at_s]` writes whole MT-B frames to `/dev/input/event0` in logical
(unrotated) coordinates. `moonwire.py` is the app's own WebSocket transport, copied here so the harness runs
standalone.

## Icons

See [`icons/README.md`](icons/README.md). `bash tools/icons/build.sh` regenerates the packs. It needs NumPy,
Pillow, Cairo and librsvg, and it uses `app/fonts/Inter-SemiBold.ttf` for the preview sheets. Copy the resulting
`icons*.json`, `icons*.pack` and `spools.pack` into `app/assets/icons/`.

## Home hero overlay pack

After re-rendering any Home filament or display overlay, regenerate the grouped pack from the final
layer files and sized manifest. Run from the repository root.

```sh
python3 tools/assets/pack_hero_overlays.py app/hero/kobra_printer
python3 -B tools/tests/check-home-pack.py
bash scripts/verify.sh --update
```

## Host tests

App tests in `tests/` drive the real `App` with in-process fixtures for Moonraker, KMS and memory on Linux
or WSL. From the repository root on x86-64 Ubuntu 24.04, build the pinned [host LVGL binding](../scripts/build-host-lvgl.sh)
and host hero codec, and install the test dependencies.

```sh
sudo apt-get update
sudo apt-get install -y git-lfs curl build-essential clang-18 python3-venv liblz4-1 libswscale7 libavutil58
git lfs install
git lfs pull

host_tests=$(mktemp -d)
python3 -m venv "$host_tests/venv"
export PYTHON="$host_tests/venv/bin/python"
"$PYTHON" -m pip install --only-binary=:all: cffi==2.0.0 Pillow==12.2.0
bash scripts/build-host-lvgl.sh "$host_tests/pylv"
export KOBRA_HOST_LVGL="$host_tests/pylv"
bash native/hero_codec/build.sh --host-only

# The thumbnail fixture uses the printer's library filenames with the host FFmpeg pair.
export KOBRA_HOST_SWSCALE="$host_tests/swscale"
mkdir -p "$KOBRA_HOST_SWSCALE"
ln -s /usr/lib/x86_64-linux-gnu/libswscale.so.7 "$KOBRA_HOST_SWSCALE/libswscale.so.6"
ln -s /usr/lib/x86_64-linux-gnu/libavutil.so.58 "$KOBRA_HOST_SWSCALE/libavutil.so.57"
```

| Setting | Host prerequisite |
|---|---|
| `KOBRA_HOST_LVGL` | Directory containing the importable `lvgl` package from the pinned build above. |
| `KOBRA_HOST_SWSCALE` | Directory containing host FFmpeg libraries available under the filenames `libswscale.so.6` and `libavutil.so.57`. Use an ABI-compatible pair for the native thumbnail scaler check. |
| `KOBRA_HERO_CODEC_LIB` | Optional absolute path to a host `libhero_codec.so`. The suite, screenshot matrix and staged App fixtures default to `native/hero_codec/build/libhero_codec.so` and stop during setup if the selected library cannot be loaded. |

Run the standard suite with a local main ref and its LFS assets in the local cache. The same commands
prepare the baseline in a shallow CI checkout.

```sh
git fetch --no-tags origin main:refs/remotes/origin/main
git lfs fetch --include='app/**' origin origin/main
bash tools/tests/run-host-suite.sh --baseline origin/main
```

The runner covers verify, UX unit tests, growth deadlines, wake and boot handoff, all three command-feedback modes,
Controls layout and lock states, runout/resume, live status, Moonraker reply fuzzing, live type, host print telemetry,
native transitions and press, stock watch, surface motion, hero scrub and Home hero lifecycle, Home and ACE packs,
thumbnails, memory-cache shedding, scrolling, press frames, layout and screenshots.
The Home pack check uses Pillow with Raqm and liblz4. The runner prints elapsed times and a PASS/SKIP/FAIL summary, exits
nonzero on a failed check, and keeps logs, thumbnail results and screenshots in the printed output directory.
The Moonraker fuzz check takes about 50 s with a fixed seed. Run `tools/tests/check-moon-fuzz.py` directly with
`--seed` and `--cases` for longer runs.
The UX tests run here because importing `App` needs host LVGL. `scripts/verify.sh` can still run with plain Python.
With `--baseline`, the screenshot check reports existing layout findings and fails on new or worse ones.
Omit it for a current-checkout audit that fails on every unacknowledged layout finding.
To cover native surface snapshots, have `clang-18`, `build/lv_conf.h` and `lvgl/src/` alongside the
binding directory, or set `KOBRA_HOST_SNAPSHOT` to a compatible host companion library.
The pinned build above stages the binding only, so the runner reports surface motion as SKIP when the
cross-fade assertion cannot run. The other surface-motion assertions still run.

Under WSL, prefer an ext4 checkout under the Linux home directory for routine runs and timing comparisons.
`/mnt/c` works with LF checkout files, but reading fonts and assets across the Windows mount can make render
and suite timings much slower. Compare timings on the same filesystem and keep app manifests in LF.

Run `python3 -B tools/integ/check-startup-pointer.py` with the host LVGL binding to replay queued input.
Set `POINTER_MODE=stock` to replay through the stock reader.

### Host soak

Run from a Linux filesystem with the same host LVGL and hero codec as the other App tests.
The fixture runs the real App, Moonraker subscription and command workers, and queued touch
input against in-process printer responses. It advances the UI clock between interactions and
samples at settled Home after each batch of complete cycles.

```sh
python3 -B tools/tests/soak.py --seconds 3600 --output soak.jsonl > soak-summary.json
python3 -B tools/tests/soak.py --check --output short-soak.jsonl
```

The runner sets its own nice level to +19. The first command opts into a wall-clock hour. Use `--seconds`
and `--every` to choose the duration and sample cadence. The second command measures 150 seconds after
warmup and exits nonzero on growth above the short-run limits. Use a new path for each
`--output`. The JSONL includes RSS and smaps in KiB, allocation diffs against the first
post-warmup sample, GC and LVGL counts, open file descriptors, and OS threads. The JSON
summary includes least-squares slopes per wall hour. It flags a positive slope above three
standard errors and the metric's noise floor. Repeated samples can be correlated, so use
the raw series and allocation diffs to interpret flags.

Host RSS includes Python tracing and the host framebuffer. The fixture exercises cached
Files pixels and adaptive pressure through synthetic headroom. DRM/KMS, native tint
subprocesses, and physical backlight writes are outside this run.

### Startup token budget

`scripts/verify.sh` counts the tokens in `app/main.py` with Python's `tokenize`, excluding comments,
non-terminating newlines and the encoding marker. It warns below 2,000 tokens of headroom and fails
at 65,536 tokens. At that boundary, CPython's PEG parser doubles its token array, adding about 4 MiB
of transient memory on the x86-64 host. Python compiles `main.py` from source each boot. Move
cohesive code into an imported module to leave room for future changes.

### Screenshot matrix

From the repository root in Linux or WSL, run the current checkout and compare it with a local ref such as
`origin/main`. Use the [host test setup](#host-tests), Python with Pillow 10.1 or newer, `cc`, and
Git LFS with the app assets already in the local cache. The baseline checkout uses that cache offline.
WSL falls back to Windows Git and Git LFS when its own Git or Git LFS cannot serve the checkout. The fallback
stages the baseline in Windows `%TEMP%`. Baseline runs clean up abandoned screenshot worktrees at startup.

```sh
"${PYTHON:-python3}" -B tools/tests/screens.py --baseline origin/main
```

The command prints a report directory. Open `contact-sheet.html` for baseline, current and diff panels with
the changed pixel count and percentage for each case. Magenta marks any RGB difference. The PNG sheets use
4× nearest-neighbour tiles for changed cases. The `baseline/` and `current/` directories keep the 800×480
originals, layout audits, renderer logs and app logs. Pass `--output PATH` to choose a new directory.

Omit `--baseline` to audit only the current checkout. The matrix uses a fixed clock, synthetic thumbnails and
printer telemetry, and the same headless LVGL build for both refs. Set `KOBRA_HERO_CODEC_LIB` to the same
host codec for both refs when comparing LZ4 packs. It uses the Error, Offline and Startup
views when those states take over from Home. Each Home browse state is captured with both lamp settings.

The audit checks text fit and truncation, 18 px text, 64×64 px touch targets and 16 px top-bar gaps.
Overlap checks cover glyph ink, active hit boxes, images and decorative boxes. The audit uses alpha
for untransformed A8 and ARGB8888 images with source-sized bounds and widget bounds for other images.
It compares the top layer's own paint, descendant paint and hit boxes with active screen controls.
A non-modal toast may cover decoration but must leave unrelated targets clear. A modal may cover
the screen because it blocks background touches, and the audit still checks layout inside the modal.
Declare intentional overlaps between specific widgets with `Layout.allow_overlap` and a one-line reason.
The Files metadata chip may intersect its own well and art only inside the reserved footer.
App compositions are registered in `tests/screens_composition.py`. Missing hooks fail during setup.

`audit.json` records layout findings, fixture labels, tracebacks and unexpected network attempts.
`metrics.json` records peak host RSS, which can vary between runs. A baseline run exits 1 on new or worse
findings or on a traceback. Without a baseline it exits 1 on any unacknowledged finding or traceback.
The known Arabic and Hebrew title clips remain visible in the log and audit JSON, scoped to individual fixture
labels and their measured edge loss. Pixel
changes are reported for review. Add `--max-diff-percent 0` to require pixel-identical frames or
`--max-rss-mib N` to enforce a host RSS budget. Render and setup failures exit 2. Host RSS does not measure
printer memory or scanout performance.

Inter covers Latin, Greek and Cyrillic. The framebuffer fixtures check vertical clipping with the
bundled Arabic and Hebrew filename fallback faces. Pass the printer's Noto Sans Hans for Han, Kana and
mixed CJK filenames. Thai has no shipped fallback face. The app replaces unsupported characters in
filenames, so the original glyphs are outside the clipping check.
The fixtures also cover wrapped text across label widths and clipping edges, overlaps, and a Controls
minute change. Host replays can use `tests/replay_pixels.py` to ignore the clock when measuring settle
or stale pixels.

```sh
"${PYTHON:-python3}" -B tools/tests/check-screens-layout.py --sweep --cjk-font /path/to/NotoSansHans-Medium.otf
```

Set the optional KOBRA_HOST_CJK_FONT environment variable to the path of the vendor Noto Sans Hans
font for the CJK filename arm. Without it, the matrix checks the diamond placeholder for unsupported
characters. Both arms check the bundled Arabic and Hebrew fallback fonts. Arabic vowel marks are
not positioned by TinyTTF, and letters without Unicode presentation forms (including some Pashto
and Sindhi letters) render unjoined.

## Documentation media

Run `python3 tools/publish-renders.py --masters /path/to/4k-stills` to publish native Cycles PNGs and the README's
native-size WebP and ACE JPEG previews.
Supply `--hero-still` or `--ace` to use a separate master. The publisher requires Pillow and strips PNG metadata
without changing the encoded pixels. For a loop, use `--turntable --masters /path/to/4k-frames` with 36 numbered
`turntable-000.png` through `turntable-035.png` at 3840 × 2160. The loop uses the WebP tools `cwebp` and
`webpmux`. Use `--cwebp` and `--webpmux` for executables outside PATH.

Refresh the README's 800×480 and exact 4× screen pairs in one command from the checkout you want to capture.
Use the screenshot matrix prerequisites above, set `KOBRA_HOST_LVGL`, and build the host hero codec first.
The Wi-Fi capture also needs `arm-linux-gnueabihf-gcc` and `qemu-arm` for the file-backed native boot player.

```sh
python3 -B tools/tests/publish-readme-screens.py
```

Run `python3 tools/image-privacy.py docs/media` to audit PNG, JPEG and WebP metadata. Add `--strip-png` to
remove PNG text, EXIF and XMP chunks in place. The same audit runs in `scripts/verify.sh` using standard Python.

## Archived sprint tooling

`perf/`, `retirement/`, `design/`, `design3d/`, `integ/`, `review/`, `ux/` and `dev/` hold the scripts the tracks
used during the build sprint, with each track's `REPORT.md`. They're kept as reference and as a starting point for
new measurements. They aren't maintained: many assume the original workspace layout (`/home/<user>/kobra/scratch/…`
in WSL), an `ssh kobra` alias for the printer, and the panel lease in `/tmp/panel.lock`. Read a script before running
it, and follow the hardware rules in [docs/RUNBOOK.md](../docs/RUNBOOK.md#testing-on-the-hardware). The notes that go
with them are indexed in [docs/notes/](../docs/notes/README.md).

The r4.1 and UX-fix2 Home checks depended on sprint paths, pre-#34 Ready captions and outdated hero fixtures.
Use `tests/screens.py` for current Home and ACE captures and `tests/check-hero-scrub.py` for hero motion.
Host coverage follow-ups are tint following the active gate colour, retaining the rear hero frame across dim
and wake, and keeping the hero frozen while printing.
Use `tests/check-growth-deadline.py` in place of the original reproducer in `integ/bugs/`.
Run other archived fixtures that patch app internals against their original app revision. Current fonts
load from `ui_type.HERE`, and `main.HERE` still controls the main module's app asset paths.
