# Tools

| Path | What |
|---|---|
| [`fakemoon/`](fakemoon/) | Fake-Moonraker test harness and touch injector for exercising every screen without touching the printer |
| [`icons/`](icons/) | Pixel-fitted icon pipeline: Lucide SVG sources → A8 and ARGB packs used by the app |
| [`assets/pack_turntable.py`](assets/pack_turntable.py) | Packs turntable frame sets into the app's zlib frame format |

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
`icons*.json` and `icons*.pack` into `app/assets/icons/`.
