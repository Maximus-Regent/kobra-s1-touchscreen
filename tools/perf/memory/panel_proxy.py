"""Start the panel fixture and publish readiness after a real HTTP 200."""
import http.server
import os
from pathlib import Path
import threading
import time
from urllib.error import URLError
from urllib.request import urlopen


class ReadyServer(http.server.ThreadingHTTPServer):
    def serve_forever(self, *args, **kwargs):
        def verify():
            deadline = time.monotonic() + 20
            url = os.environ['KOBRA_MOONRAKER'] + '/printer/objects/query'
            while time.monotonic() < deadline:
                start = time.monotonic()
                try:
                    with urlopen(url, timeout=.15) as response:
                        if response.status == 200:
                            Path(os.environ['MEMORY_PROXY_READY']).write_text(str(os.getpid()))
                            return
                except (OSError, URLError):
                    pass
                time.sleep(max(0, .20 - (time.monotonic() - start)))

        threading.Thread(target=verify, daemon=True).start()
        super().serve_forever(*args, **kwargs)


http.server.ThreadingHTTPServer = ReadyServer
import panel_fixture

panel_fixture.serve()
