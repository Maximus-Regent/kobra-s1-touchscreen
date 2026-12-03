import sys
from PIL import Image
# usage: crop.py src out x y w h scale
src,out,x,y,w,h,s=sys.argv[1:8]
x,y,w,h,s=map(int,(x,y,w,h,s))
im=Image.open(src).convert('RGB').crop((x,y,x+w,y+h))
im=im.resize((w*s,h*s),Image.NEAREST)
im.save(out)
