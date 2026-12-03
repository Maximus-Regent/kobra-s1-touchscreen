"""Offline fake Moonraker replay for the host renderer.

App requests stop at moon._req. The fixture serves synthetic JSON using the
host proxy's conventions: fixed responses to GET and local logs for writes.
"""
import json
import struct
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
import zlib

EPOCH = 1_790_000_000
NAMES = tuple(f"Calibration bracket {i + 1:02d}.gcode" for i in range(12))


def write_png(path, size, variant):
    def chunk(kind, data):
        return (struct.pack(">I", len(data)) + kind + data
                + struct.pack(">I", zlib.crc32(kind + data)))

    rows = []
    for y in range(size):
        row = bytearray(b"\0")
        for x in range(size):
            light = 70 + (2 * x + y + 7 * variant) % 150
            if (x - size // 2) ** 2 + (y - size // 2) ** 2 < (size // 3) ** 2:
                row.extend((light, 130, 170, 255))
            else:
                row.extend((30, 36, 44, 255))
        rows.append(row)
    shape = struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", shape)
                     + chunk(b"IDAT", zlib.compress(b"".join(rows))) + chunk(b"IEND", b""))


def prepare(root):
    gcodes = Path(root) / "gcodes"
    gcodes.mkdir()
    for i in range(len(NAMES)):
        for size in (128, 256):
            write_png(gcodes / f"plate-{i:02d}-{size}.png", size, i)


class Replay:
    def __init__(self):
        self.printing = False
        self.step = 0
        self.posts = []
        self.files = [{"path": name, "modified": EPOCH - i * 3600, "size": 1_240_000}
                      for i, name in enumerate(NAMES)]

    def status(self):
        step = self.step
        progress = .38 + .025 * step if self.printing else 0
        return {
            "webhooks": {"state": "ready"},
            "print_stats": {
                "state": "printing" if self.printing else "standby",
                "filename": NAMES[0] if self.printing else "",
                "print_duration": 2400 + 75 * step if self.printing else 0,
                "info": {"current_layer": 48 + step if self.printing else 0, "total_layer": 119},
                "message": "",
            },
            "display_status": {"progress": progress},
            "virtual_sdcard": {"progress": progress},
            "extruder": {"temperature": 218 + step if self.printing else 23, "target": 220 if self.printing else 0},
            "heater_bed": {"temperature": 59 + step if self.printing else 24, "target": 60 if self.printing else 0},
            "gcode_move": {"speed_factor": 1.0},
            "toolhead": {"homed_axes": ""},
            "mmu": {"num_gates": 4, "gate": 0, "ttg_map": [0, 1, 2, 3],
                    "gate_status": [1, 1, 1, 0], "gate_material": ["PLA", "PLA", "PETG", "PLA"],
                    "gate_color": ["5479e6", "f5f5f5", "949aa2", "343434"]},
            "mmu_machine": {"unit_0": {"dryer_status": "stop"}},
        }

    def request(self, path, method="GET", params=None, timeout=6):
        url = urlsplit(path)
        if url.scheme or url.netloc:
            raise RuntimeError(f"offline fixture rejected absolute URL: {path}")
        if method in ("POST", "DELETE"):
            self.posts.append((method, url.path, params))
            result = "ok"
        elif method != "GET":
            raise RuntimeError(f"offline fixture rejected method: {method}")
        elif url.path == "/printer/objects/query":
            result = {"status": self.status()}
        elif url.path == "/server/files/list":
            result = self.files
        elif url.path == "/server/history/list":
            result = {"jobs": []}
        elif url.path == "/machine/device_power/devices":
            result = {"devices": [{"device": "chamber_light", "status": "off"}]}
        elif url.path == "/server/files/metadata":
            name = (params or {k: v[0] for k, v in parse_qs(url.query).items()})["filename"]
            i = NAMES.index(name)
            result = {"estimated_time": 3923 + i * 60, "filament_weight_total": 27, "layer_count": 119,
                      "filament_type": "PLA", "filament_colors": ["5479e6"], "referenced_tools": [0],
                      "thumbnails": [{"width": size, "height": size, "relative_path": f"plate-{i:02d}-{size}.png"}
                                     for size in (128, 256)]}
        else:
            raise RuntimeError(f"offline fixture has no response for {url.path}")
        return json.loads(json.dumps({"result": result}))
