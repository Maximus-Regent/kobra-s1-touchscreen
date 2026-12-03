from PIL import Image
import os
D='/home/z/kobra/scratch/design/after-proto/'
O='/home/z/kobra/scratch/review/design-r2/crops/'
def crop(f,box,s,name):
    im=Image.open(D+f).convert('RGB').crop(box)
    im=im.resize((im.width*s,im.height*s),Image.NEAREST)
    im.save(O+name)
crop('r3-29-print-heating.png',(0,90,260,230),3,'heat-hero.png')
crop('r3-31-printing.png',(520,64,784,170),3,'print-fil.png')
crop('r3-19-filament.png',(120,72,620,300),2,'fil-tiles.png')
crop('r3-02-home.png',(424,320,784,464),3,'home-chips.png')
crop('r3-07-files-four-dots-no-petg.png',(120,200,560,300),3,'files-chips.png')
crop('r3-04-files.png',(120,370,560,464),3,'files-chips2.png')
crop('r3-10-start-normal.png',(120,312,784,376),2,'start-row.png')
crop('r3-54-home-pending-start.png',(424,240,784,312),3,'home-pending.png')
crop('r3-34-banner-two-line.png',(140,0,700,100),3,'banner2.png')
crop('r3-24-controls-move.png',(216,232,784,304),2,'jog.png')
crop('r3-35-home-printing.png',(424,72,784,320),2,'home-printcard.png')
crop('r3-52-files-cjk.png',(344,410,784,464),3,'cjk.png')
crop('r3-02-home.png',(104,8,800,56),2,'topbar.png')
crop('r3-22-dryer.png',(520,310,784,350),3,'dryer.png')
crop('r3-48-offline.png',(340,8,800,56),2,'offline-top.png')
crop('r3-30-print-starting.png',(260,400,440,460),4,'fil-btn.png')
