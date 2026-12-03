"""Track-local variant of scratch/fakemoon.py. Only allowlisted reads are forwarded."""
import json
import os
import sys
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

try:
    from fakemoon_ws import FakeSocket, synthetic_result
except ModuleNotFoundError as e:
    if e.name != 'fakemoon_ws':
        raise
    scratch = Path(__file__).resolve().parents[2]
    if (scratch / 'fakemoon_ws.py').is_file():
        sys.path.insert(0, str(scratch))
        from fakemoon_ws import FakeSocket, synthetic_result
    else:
        FakeSocket = None

REAL = "http://127.0.0.1:7125"
READ_PATHS = {
    "/printer/objects/query", "/machine/device_power/devices", "/server/files/list",
    "/server/history/list", "/server/files/metadata",
}


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())


class FakeMoonraker(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass

    def job_file(self, name):
        return getattr(self.server, "job_dir", Path.cwd()) / name

    def reply(self, code, data):
        body = json.dumps(data).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def config(self):
        try:
            return json.loads(self.job_file("fake.json").read_text())
        except (FileNotFoundError, ValueError):
            return {}

    def do_GET(self):
        path = urlsplit(self.path).path
        config = self.config()
        if self.path == "/bench-ready":
            self.reply(200, {"fake": True})
            return
        if FakeSocket is None and (os.environ.get('KOBRA_FAKE_LIVE_PRINT') == '1' or config.get('live_print')):
            return self.reply(503, {"error": {"message": "Isolated fixture helper is missing"}})
        if path == "/websocket" and FakeSocket is not None:
            return FakeSocket(self, REAL, self.config).serve()
        if FakeSocket is not None:
            result = synthetic_result(self.path, config)
            if result is not None:
                return self.reply(*result)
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
            overlay = config.get("status", {})
            status = data["result"]["status"]
            for key, value in overlay.items():
                status[key] = {**(status.get(key) or {}), **value}
        self.reply(200, data)

    def do_POST(self):
        with self.job_file("fake-posts.log").open("a") as log:
            log.write(f"{self.command} {urlsplit(self.path).path}\n")
        self.reply(200, {"result": "ok"})

    do_DELETE = do_POST


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", 7199), FakeMoonraker).serve_forever()
