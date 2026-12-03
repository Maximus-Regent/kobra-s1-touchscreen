import sys
from PIL import Image
D='/home/z/kobra/scratch/design/after-proto/'
# usage: px.py file x,y x,y ...
im=Image.open(D+sys.argv[1]).convert('RGB')
for a in sys.argv[2:]:
    x,y=map(int,a.split(','))
    print(a, '#%02x%02x%02x'%im.getpixel((x,y)))
