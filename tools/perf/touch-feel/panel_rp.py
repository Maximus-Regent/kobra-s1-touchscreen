"""Run rp.py's injected latency probe against the actual scanout buffer."""
import sys


args = sys.argv[1:]
sys.argv[1:] = ['import-only']
import rp

map_fb = rp.Drm.map


def scanned_map(self, fb):
    if fb in self.maps:
        return self.maps[fb]
    if rp.fbid()[:2] == (fb, '[fbcon]'):
        return map_fb(self, fb)
    # Do not time the /dev/fb0 shadow when the CRTC scans a different KMS page.
    return self._map(fb)


rp.Drm.map = scanned_map
sys.argv[1:] = ['lat', *args]
rp.main()
