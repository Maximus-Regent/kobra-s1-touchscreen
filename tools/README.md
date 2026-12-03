# Tools

| Path | What |
|---|---|
| [`fakemoon/`](fakemoon/) | Fake-Moonraker test harness and touch injector for exercising every screen without touching the printer |
| [`icons/`](icons/) | Pixel-fitted icon pipeline: Lucide SVG sources → A8 and ARGB packs used by the app |
| [`assets/pack_turntable.py`](assets/pack_turntable.py) | Packs turntable frame sets into the app's zlib frame format |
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
also simulate an outage (`"down": true`) or a failing command (`"post_error": "…"`).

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

## Host tests

App tests in `tests/` drive the real `App` with in-process fixtures for Moonraker, KMS and memory, so they never
touch a printer. They need a host (x86-64) build of the printer's LVGL with the stock Python binding, built from the
same LVGL commit and `lv_conf.h`. Point `KOBRA_HOST_LVGL` at the directory that contains its `lvgl` package.

```sh
KOBRA_HOST_LVGL=/path/to/pylv python3 -B tools/tests/check-growth-deadline.py all
```

## Archived sprint tooling

`perf/`, `retirement/`, `design/`, `design3d/`, `integ/`, `review/`, `ux/` and `dev/` hold the scripts the tracks
used during the build sprint, with each track's `REPORT.md`. They're kept as reference and as a starting point for
new measurements. They aren't maintained: many assume the original workspace layout (`/home/<user>/kobra/scratch/…`
in WSL), an `ssh kobra` alias for the printer, and the panel lease in `/tmp/panel.lock`. Read a script before running
it, and follow the hardware rules in [docs/RUNBOOK.md](../docs/RUNBOOK.md#testing-on-the-hardware). The notes that go
with them are indexed in [docs/notes/](../docs/notes/README.md).
