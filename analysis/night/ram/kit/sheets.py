import sys,os; sys.path[:0]=['.','checks/kit']
import stage,look,form,numpy as np
from PIL import Image,ImageDraw,ImageFont
S=os.environ['S']; R='../night/ram/'; cap=np.load(stage.CACHE/'cap.npz')
def st(n,metal):
    c=form.block(.1); c.f=np.load(stage.CACHE/n); z=np.load(f'{S}/{metal}/solid.npz'); m=(z['v'],z['f'],z['n']); c.mesh=lambda blur=0:m; return c
d=st(sys.argv[1]+'.npy',sys.argv[2])
for v,n in zip('FLRQ',('front','left_profile','right_profile','three_quarter')): stage.sheet([d],[(v,0,0,*look.BOX[v])],R+n+'.jpg',cap,wide=1100,marks=False)
stage.sheet([d],[(v,0,0,*look.BOX[v]) for v in 'FLRQ'],R+'customer_size.jpg',cap,wide=340,marks=False)
stage.sheet([d],[('Q',860,880,1680,1500),('F',900,420,1380,780),('F',0,680,360,920),('F',540,280,900,600),('R',820,1000,1240,1360)],R+'detail.jpg',cap,wide=800,marks=False)
def stamp(n,text):
    im=Image.open(R+n).convert('RGB'); h=max(26,im.width//70); o=Image.new('RGB',(im.width,im.height+h+10),'white'); o.paste(im,(0,h+10))
    ImageDraw.Draw(o).text((8,4),text,fill='black',font=ImageFont.load_default(h-2)); o.save(R+n,quality=88)
for n in ('front','left_profile','right_profile','three_quarter','customer_size','detail'): stamp(n+'.jpg','SOLID, finished metal: photo | clay grey | gold   (the hollow one has the same skin; its own pictures: hollow_inside.jpg)')
