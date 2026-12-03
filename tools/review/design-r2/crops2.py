from PIL import Image
D='/home/z/kobra/scratch/design/after-proto/'
O='/home/z/kobra/scratch/review/design-r2/crops/'
def crop(f,box,s,name):
    im=Image.open(D+f).convert('RGB').crop(box); im.resize((im.width*s,im.height*s),Image.NEAREST).save(O+name)
crop('r3-02-home.png',(8,88,96,160),4,'rail-filament.png')
crop('r3-07-files-four-dots-no-petg.png',(128,376,330,404),4,'four-dots.png')
crop('r3-02-home.png',(424,72,784,232),2,'home-card.png')
