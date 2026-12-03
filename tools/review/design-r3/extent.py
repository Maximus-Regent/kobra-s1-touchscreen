import sys
from PIL import Image
D='/home/z/kobra/scratch/design/after-proto/'
# extent.py file x0 y0 x1 y1 [thresh]: ink columns runs where any pixel luma>thresh
f=sys.argv[1]; x0,y0,x1,y1=map(int,sys.argv[2:6]); t=int(sys.argv[6]) if len(sys.argv)>6 else 60
im=Image.open(D+f).convert('L')
cols=[x for x in range(x0,x1) if any(im.getpixel((x,y))>t for y in range(y0,y1))]
rows=[y for y in range(y0,y1) if any(im.getpixel((x,y))>t for x in range(x0,x1))]
runs=[];s=p=None
for x in cols:
    if s is None: s=p=x
    elif x==p+1: p=x
    else: runs.append((s,p)); s=p=x
if s is not None: runs.append((s,p))
gaps=[(a[1],b[0],b[0]-a[1]-1) for a,b in zip(runs,runs[1:]) if b[0]-a[1]-1>=6]
print(f,'x',cols[:1],cols[-1:],'y',rows[:1],rows[-1:],'wide gaps',gaps)
