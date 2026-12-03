from PIL import Image
def L(c):
    r,g,b=[((x/255)/12.92 if x/255<=0.03928 else ((x/255+0.055)/1.055)**2.4) for x in c]
    return 0.2126*r+0.7152*g+0.0722*b
def cr(a,b):
    a,b=L(a),L(b); return (max(a,b)+0.05)/(min(a,b)+0.05)
h=lambda s:tuple(int(s[i:i+2],16) for i in (0,2,4))
pairs=[('TXOFF on DIM','5c626b','15171b'),('TX3 on S','8a9099','1c1f24'),('TX2 on S','b9bec6','1c1f24'),('BAD on S','ff4d64','1c1f24'),('BAD on BAD_S','ff4d64','2b1419'),('TX3 on BG','8a9099','000000'),('S2 on BG','2a2e35','000000'),('S3 on S','363b43','1c1f24'),('SILVER vs TX','c9ced6','ffffff'),('TX2 on DIM','b9bec6','15171b'),('DIM on BG','15171b','000000'),('TX3 on BAD_S','8a9099','2b1419'),('S2 on BAD_S','2a2e35','2b1419'),('WARN on BG','ffc35a','000000'),('TXOFF on S','5c626b','1c1f24'),('black spool 0b0b0b on S','0b0b0b','1c1f24'),('black spool on BG','0b0b0b','000000')]
for n,a,b in pairs: print('%-26s %.2f'%(n,cr(h(a),h(b))))
D='/home/z/kobra/scratch/design/after-proto/'
im=Image.open(D+'r3-54-home-pending-start.png').convert('RGB')
print('pending btn fill',im.getpixel((440,250)))
from collections import Counter
c=Counter(im.crop((500,255,710,300)).getdata()); print('pending text colours',c.most_common(4))
im=Image.open(D+'r3-22-dryer.png').convert('RGB')
c=Counter(im.crop((528,315,552,340)).getdata()); print('flame',c.most_common(3))
# dryer text extents
def ext(f,box,bg_thresh=60):
    im=Image.open(D+f).convert('RGB').crop(box); W,H=im.size
    xs=[x for x in range(W) for y in range(H) if sum(im.getpixel((x,y)))>bg_thresh*3]
    ys=[y for x in range(W) for y in range(H) if sum(im.getpixel((x,y)))>bg_thresh*3]
    return (box[0]+min(xs),box[1]+min(ys),box[0]+max(xs),box[1]+max(ys)) if xs else None
print('dryer off ext',ext('r3-19-filament.png',(500,312,800,345)))
print('drying ext',ext('r3-22-dryer.png',(500,312,800,345)))
print('reconnecting ext',ext('r3-48-offline.png',(540,10,800,55)))
print('clock ext home',ext('r3-02-home.png',(540,10,670,55)))
print('banner2 bottom', ext('r3-34-banner-two-line.png',(300,40,600,90),40))
print('printing overline',ext('r3-34-banner-two-line.png',(16,60,120,100)))
print('done thumb',ext('r3-42-done.png',(520,60,800,320),12))
print('done bed line',ext('r3-42-done.png',(16,295,500,340)))
print('start head meta',ext('r3-10-start-normal.png',(392,60,784,240)))
print('cjk line2',ext('r3-52-files-cjk.png',(580,436,784,464)))
print('latin line2',ext('r3-52-files-cjk.png',(356,436,560,464)))
print('files tile title 1 ', ext('r3-04-files.png',(132,240,330,290)))
print('heat deg',ext('r3-29-print-heating.png',(170,120,220,200)))
print('heat digits',ext('r3-29-print-heating.png',(10,100,170,215)))
print('status dot printing', Image.open(D+'r3-35-home-printing.png').convert('RGB').getpixel((245,32)))
print('feeding outline', Image.open(D+'r3-35-home-printing.png').convert('RGB').getpixel((609,360)))
print('filament sel outline', Image.open(D+'r3-19-filament.png').convert('RGB').getpixel((121,180)))
print('fil printing outline', Image.open(D+'r3-36-filament-printing.png').convert('RGB').getpixel((289,180)))
