from PIL import Image
D='/home/z/kobra/scratch/design/after-proto/'
O='/home/z/kobra/scratch/review/design-r3/crops/'
def crop(name,f,box,s=4):
    im=Image.open(D+f).convert('RGB').crop(box)
    im=im.resize((im.width*s,im.height*s),Image.NEAREST); im.save(O+name+'.png')
def sheet(name,items,s=4,pad=8):
    ims=[Image.open(D+f).convert('RGB').crop(b) for f,b in items]
    ims=[i.resize((i.width*s,i.height*s),Image.NEAREST) for i in ims]
    W=sum(i.width for i in ims)+pad*(len(ims)+1); H=max(i.height for i in ims)+2*pad
    out=Image.new('RGB',(W,H),(255,0,255)); x=pad
    for i in ims: out.paste(i,(x,pad)); x+=i.width+pad
    out.save(O+name+'.png')
# black spool vs empty, every size
sheet('spool-home-chips',[('r4-02-home.png',(428,324,600,388)),('r4-02-home.png',(612,324,784,388)),('r4-02-home.png',(612,400,784,464))],s=3)
sheet('spool-start-row',[('r4-10-start-normal.png',(128,320,240,368)),('r4-10-start-normal.png',(464,320,576,368)),('r4-13-start-problem.png',(128,320,240,368))],s=4)
sheet('spool-print',[('r4-31-printing.png',(520,96,592,168)),('r4-57-paused-runout.png',(520,96,592,168))],s=4)
sheet('spool-tiles',[('r4-19-filament.png',(296,96,440,200)),('r4-19-filament.png',(632,96,776,200)),('r4-11-slot-picker.png',(280,156,370,222))],s=3)
sheet('files-dots',[('r4-04-files.png',(136,206,300,232)),('r4-07-files-four-dots-no-petg.png',(136,378,330,404))],s=5)
crop('topbar-glyphs','r4-02-home.png',(352,14,540,50),5)
crop('fil-btn-glyph','r4-31-printing.png',(268,404,310,452),6)
sheet('ellipsis',[('r4-21-filament-loading.png',(320,260,420,286)),('r4-21-filament-loading.png',(200,404,380,430)),('r4-01-first-frame.png',(420,200,500,240)),('r4-54-home-pending-start.png',(490,252,600,278))],s=4)
crop('offline-topbar','r4-48-offline.png',(352,12,672,52),4)
sheet('overlines',[('r4-29-print-heating.png',(8,66,380,96)),('r4-30-print-starting.png',(8,66,380,96)),('r4-31-printing.png',(8,66,380,96)),('r4-41-paused.png',(8,66,380,96)),('r4-42-done.png',(8,66,380,96)),('r4-44-stopped.png',(8,66,380,96))],s=2)
crop('heat-hero','r4-29-print-heating.png',(8,100,240,220),3)
crop('mismatch-note','r4-14-start-anyway.png',(380,110,800,170),3)
crop('busy-face','r4-21-filament-loading.png',(112,384,568,472),2)
crop('thumb-start','r4-10-start-normal.png',(120,72,376,296),3)
crop('thumb-done','r4-42-done.png',(528,72,784,304),2)
crop('qr','r4-45-print-failed.png',(660,130,780,250),3)
crop('rail-filament','r4-19-filament.png',(30,90,76,130),6)
