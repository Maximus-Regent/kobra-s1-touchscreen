import sys, json, numpy as np
from PIL import Image
M, out = sys.argv[1], sys.argv[2]
col = int(sys.argv[3], 16) if len(sys.argv) > 3 else 0xE53935
man = json.load(open(M + '/manifest.json'))
def mix(src, dst, m):
    o = (src * m + dst * (255 - m)) >> 8
    return np.where(m == 0, dst, np.where(m >= 253, src, o))
tiles = []
for f in man['frames']:
    for v in ('light_on',):
        base = np.asarray(Image.open(M + '/' + f[v]).convert('RGB')).astype(np.int64)
        o = base.copy()
        e = f.get('filament', {}).get(v, {})
        if 'patch' in e:
            p = e['patch']; px = np.asarray(Image.open(M + '/' + p['file']).convert('RGBA')).astype(np.int64)
            y, x, h, w = p['y'], p['x'], p['h'], p['w']
            o[y:y+h, x:x+w] = mix(px[..., :3], o[y:y+h, x:x+w], px[..., 3:4])
        if 'mask' in e:
            p = e['mask']; a = np.asarray(Image.open(M + '/' + p['file']).convert('L')).astype(np.int64)[..., None]
            c = np.array([(col >> k) & 255 for k in (16, 8, 0)])[None, None]
            y, x, h, w = p['y'], p['x'], p['h'], p['w']
            d = o[y:y+h, x:x+w]
            o[y:y+h, x:x+w] = mix(np.minimum(255, d + c), d, (a * 255) >> 8)
        row = np.concatenate([base, np.zeros((base.shape[0], 6, 3), np.int64), o], 1)
        tiles.append(row)
img = np.concatenate(tiles, 0).astype(np.uint8)
Image.fromarray(img).save(out)
z = Image.fromarray(img)
print(img.shape)
