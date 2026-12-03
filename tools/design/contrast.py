def lum(h):
    c = [((h >> s) & 255) / 255 for s in (16, 8, 0)]
    c = [x / 12.92 if x <= 0.03928 else ((x + .055) / 1.055) ** 2.4 for x in c]
    return .2126 * c[0] + .7152 * c[1] + .0722 * c[2]
def cr(a, b):
    la, lb = sorted((lum(a), lum(b)), reverse=True)
    return (la + .05) / (lb + .05)
bgs = {'bg': 0x000000, 'surface': 0x1c1f24, 'surface_hi': 0x2a2e35, 'surface_top': 0x363b43, 'well': 0x111316, 'disabled': 0x101215, 'err_surface': 0x2b1419, 'primary': 0xf2f3f5}
fgs = {'text': 0xffffff, 'text2': 0xb9bec6, 'text3': 0x8a9099, 'text_off': 0x5c626b, 'ok': 0x4fd88a, 'warn': 0xffc35a, 'err': 0xff4d64, 'on_primary': 0x000000, 'on_primary_sub': 0x4a4f57, 'silver': 0xc9ced6}
print('%-14s' % '', ' '.join('%11s' % k for k in bgs))
for fk, f in fgs.items():
    print('%-14s' % fk, ' '.join('%11.2f' % cr(f, b) for b in bgs.values()))
