def L(h):
    r,g,b=[((h>>s)&255)/255 for s in (16,8,0)]
    f=lambda c: c/12.92 if c<=0.03928 else ((c+0.055)/1.055)**2.4
    return 0.2126*f(r)+0.7152*f(g)+0.0722*f(b)
def cr(a,b):
    la,lb=L(a),L(b); return (max(la,lb)+0.05)/(min(la,lb)+0.05)
pairs={'TX3 on S':(0x8a9099,0x1c1f24),'TX3 on BG':(0x8a9099,0),'TXOFF on DIM':(0x5c626b,0x101215),'TXOFF on BG':(0x5c626b,0),
'BAD on HOLD_BAD':(0xff4d64,0x5f3641),'TX2 on HOLD_BAD':(0xb9bec6,0x5f3641),'BAD on S':(0xff4d64,0x1c1f24),'WELL vs BG':(0x111316,0),'DIM vs BG':(0x101215,0),
'S vs BG':(0x1c1f24,0),'S3 vs S':(0x363b43,0x1c1f24),'S2 vs BG':(0x2a2e35,0),'SILVER on BG':(0xc9ced6,0),'TX2 on BAD_S':(0xb9bec6,0x2b1419),'S2 vs BAD_S':(0x2a2e35,0x2b1419),
'WARN on BG':(0xffc35a,0),'TX3 on S3':(0x8a9099,0x363b43),'TX on S3':(0xffffff,0x363b43),'TX3 on S2':(0x8a9099,0x2a2e35),'WELL vs S':(0x111316,0x1c1f24),'darkobj #3c3c3c on WELL':(0x3c3c3c,0x111316)}
for k,(a,b) in pairs.items(): print(f'{k:28s} {cr(a,b):5.2f}')
