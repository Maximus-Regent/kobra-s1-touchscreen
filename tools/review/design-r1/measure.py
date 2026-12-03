from PIL import Image
import sys
def bbox(im, x0,y0,x1,y1, thr=60, bg=None):
    xs=[];ys=[]
    for y in range(y0,y1):
        for x in range(x0,x1):
            p=im.getpixel((x,y))
            ref = bg if bg else (0,0,0)
            if sum(abs(p[i]-ref[i]) for i in range(3))>thr: xs.append(x); ys.append(y)
    return (min(xs),min(ys),max(xs),max(ys)) if xs else None
im=Image.open('design/after-proto/r2-p01-home-first.png').convert('RGB')
print('title', bbox(im,118,8,226,56))
print('dot+ready', bbox(im,230,8,330,56))
print('nozzle glyph', bbox(im,350,8,384,56))
print('nozzle val', bbox(im,384,8,430,56))
print('bed glyph', bbox(im,440,8,478,56))
print('bed val', bbox(im,478,8,530,56))
print('clock', bbox(im,560,8,660,56))
print('light pill', bbox(im,664,0,800,64,thr=20))
print('light label', bbox(im,700,10,780,54,bg=im.getpixel((700,12)),thr=120))
print('rail home sel', bbox(im,0,0,104,90,thr=20))
print('hero', bbox(im,104,52,424,480,thr=18))
print('card', bbox(im,420,60,800,236,thr=20))
print('primary', bbox(im,420,236,800,316,thr=20))
for name,f in [('files','design/after-proto/r2-p03-files.png'),('start','design/after-proto/r2-p06-start.png'),('print','design/after-proto/r2-q07-tune.png'),('done','design/after-proto/r2-q14-done.png')]:
    im=Image.open(f).convert('RGB')
    print(name,'title/pill', bbox(im,16,8,350,56,thr=20), 'clock',bbox(im,560,8,660,56))
