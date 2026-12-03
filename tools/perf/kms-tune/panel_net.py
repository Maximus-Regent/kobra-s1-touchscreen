"""Sample authorized read-only :7125 RTT and the camera from the WSL LAN peer."""
import json
from pathlib import Path
import sys
import threading
import time
import urllib.request


host, output = sys.argv[1:]
output = Path(output)
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
rtt_ready = threading.Event()
camera_ready = threading.Event()


def rtt():
    address = f'http://{host}:7125/printer/objects/query?print_stats=state'
    with (output / 'rtt.jsonl').open('w', buffering=1) as log:
        while True:
            start = time.monotonic()
            try:
                with opener.open(address, timeout=1) as result:
                    state = json.load(result)['result']['status']['print_stats']['state']
                print(json.dumps(dict(ts=time.time(), rtt_ms=(time.monotonic() - start) * 1000,
                                      state=state)), file=log)
                rtt_ready.set()
            except Exception as error:
                print(json.dumps(dict(ts=time.time(), error=str(error))), file=log)
            time.sleep(.35)


def camera():
    address = f'http://{host}:8080/?action=stream'
    with (output / 'camera.jsonl').open('w', buffering=1) as log:
        try:
            with opener.open(address, timeout=3) as stream:
                if 'multipart/' not in stream.headers.get('Content-Type', ''):
                    raise RuntimeError('Camera did not return multipart frames')
                started = time.monotonic()
                size = frames = 0
                tail = b''
                while chunk := stream.read1(65536):
                    size += len(chunk)
                    frames += (tail + chunk).count(b'\xff\xd9')
                    tail = chunk[-1:]
                    now = time.monotonic()
                    if now - started >= 1:
                        print(json.dumps(dict(ts=time.time(), seconds=now - started,
                                              bytes=size, frames=frames)), file=log)
                        if frames:
                            camera_ready.set()
                        started, size, frames = now, 0, 0
        except Exception as error:
            print(json.dumps(dict(ts=time.time(), error=str(error))), file=log)


threading.Thread(target=rtt, daemon=True).start()
threading.Thread(target=camera, daemon=True).start()
if rtt_ready.wait(5) and camera_ready.wait(5):
    (output / 'net.ready').touch()
threading.Event().wait()
