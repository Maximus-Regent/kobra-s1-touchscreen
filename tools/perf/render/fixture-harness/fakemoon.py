"""Track-local variant of scratch/fakemoon.py. Only allowlisted reads are forwarded."""
import json
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

REAL = "http://127.0.0.1:7125"
READ_PATHS = {
    "/printer/objects/query", "/machine/device_power/devices", "/server/files/list",
    "/server/history/list", "/server/files/metadata",
}
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))


class FakeMoonraker(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, code, data):
        body = json.dumps(data).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = urlsplit(self.path).path
        if self.path == "/bench-ready":
            self.reply(200, {"fake": True})
            return
        if not self.path.startswith("/") or path not in READ_PATHS:
            self.reply(404, {"error": {"message": "not an allowlisted read"}})
            return
        try:
            with opener.open(REAL + self.path, timeout=6) as response:
                data = json.load(response)
        except urllib.error.HTTPError as error:
            self.reply(error.code, {"error": {"message": error.reason}})
            return
        except (OSError, ValueError):
            self.reply(502, {"error": {"message": "read backend unavailable"}})
            return
        if path == "/printer/objects/query":
            try:
                overlay = json.loads(Path("fake.json").read_text())["status"]
            except FileNotFoundError:
                overlay = {}
            status = data["result"]["status"]
            for key, value in overlay.items():
                status[key] = {**(status.get(key) or {}), **value}
        self.reply(200, data)

    def do_POST(self):
        with open("fake-posts.log", "a") as log:
            log.write(f"{self.command} {urlsplit(self.path).path}\n")
        self.reply(200, {"result": "ok"})

    do_DELETE = do_POST


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", 7199), FakeMoonraker).serve_forever()
