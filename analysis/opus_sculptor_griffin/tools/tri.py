# photo | before | after, one crop, same camera
import sys; from PIL import Image; from side import clay, FILE; from places import C; from see import picture; from core import Field; import numpy as np
def load(n): z=np.load(n); return Field(z['f'],float(z['step']),z['lo'])
A,B=load(sys.argv[1]),load(sys.argv[2]); rows=[]
for a in sys.argv[4:]:
    v,b,s=a.split(':'); b=tuple(map(int,b.split(','))); m=[picture(F,C[v],b,float(s)) for F in (A,B)]; p=Image.open(f'photos/{FILE[v]}.jpg').crop(b).resize(m[0].size,Image.LANCZOS)
    o=Image.new('RGB',(3*p.width+12,p.height),'white'); [o.paste(q,(i*(p.width+6),0)) for i,q in enumerate((p,*m))]; rows.append(o)
o=Image.new('RGB',(max(r.width for r in rows),sum(r.height+6 for r in rows)),'white'); y=0
for r in rows: o.paste(r,(0,y)); y+=r.height+6
o.save(sys.argv[3],quality=86)
