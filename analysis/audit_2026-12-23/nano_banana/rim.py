from PIL import Image,ImageDraw
import numpy as np
from scipy.ndimage import distance_transform_edt as edt
for n in('rg193','rg230','neck','cat','mermaid','dome'):
    g=np.asarray(Image.open(f'normal_{n}.img').convert('RGB').resize((1024,1024),Image.LANCZOS),float); v=g/255*2-1; v[...,0]*=-1; v/=np.linalg.norm(v,axis=-1)[...,None]+1e-9
    e=edt(g.max(-1)>60); gy,gx=np.gradient(e); r=(e<4)&(e>1); r[:8]=r[-8:]=0; r[:,:8]=r[:,-8:]=0
    print(n,'left-right',round(float((v[r][:,0]*-gx[r]).mean()),2),'up-down',round(float((v[r][:,1]*gy[r]).mean()),2))
# rg193 with left-right corrected
a=np.asarray(Image.open('normal_rg193.img').convert('RGB')).copy(); fg=a.max(-1)>60; a[...,0]=np.where(fg,255-a[...,0],a[...,0]); Image.fromarray(a).save('normal_rg193_fixed.png')
rows=[('rg193','normal_rg193_fixed.png','truth_rg193.png',(.22,.07,.68,.53)),('rg230','normal_rg230.img','truth_rg230.png',(.22,.13,.68,.59))]
s=Image.new('RGB',(2130,1520),'white'); d=ImageDraw.Draw(s)
for i,t in enumerate(('Your photo','Nano Banana 3: shape read from the photo','Your designer\'s real STL')): d.text((i*715+10,8),t,fill='black',font_size=30)
for j,(n,p,t,b) in enumerate(rows):
    for i,f in enumerate((f'in_{n}.png',p,t)):
        im=Image.open(f).convert('RGB'); w=im.size[0]; s.paste(im.crop([int(q*w) for q in b]).resize((700,700),Image.LANCZOS),(i*715,55+j*730))
s.save('shape_vs_stl.jpg',quality=90)
h=Image.new('RGB',(1510,2240),'white'); d=ImageDraw.Draw(h); d.text((10,6),'Your photo',fill='black',font_size=30); d.text((765,6),'Nano Banana 3: shape read from the photo',fill='black',font_size=30)
for j,(n,b) in enumerate((('cat',(0,0,.62,.62*730/750*1.2)),('mermaid',(.13,.08,.87,.08+.74*730/750)),('dome',(.13,.12,.87,.12+.74*730/750)))):
    for i,f in enumerate((f'in_{n}.png',f'normal_{n}.img')):
        im=Image.open(f).convert('RGB'); w=im.size[0]; c=im.crop([int(q*w) for q in b]); c.thumbnail((750,725),Image.LANCZOS); h.paste(c,(i*760,50+j*730))
h.save('hard_pieces.jpg',quality=90)
