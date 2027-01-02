"""Where two blades that do not touch there stand nearer than SLIT (bridges), and the forks."""
import sys; S='/tmp/piece8'; sys.path[:0]=['engine','agent/pieces/scrollband']
import build as B, carving as C, numpy as np; from shapely.ops import unary_union; from PIL import Image, ImageDraw, ImageFont
w=C.plan(C.WING); names=[]; L=[]
for side in (1,-1):
    for up in (1,-1):
        for n,x in zip(C.WING,C.moved(w,(side,up),(-side*B.FLEUR_AT,B.WING_V/B.K))): names.append(f'{n}{"" if up>0 else "_"}{"" if side>0 else "L"}'); L.append(x)
L+=B.fleur_plan(C.FLEUR); names+=list(C.FLEUR)+[n+'L' for n,b in C.FLEUR.items() if not getattr(b,'half',False)]
sh=[x[0] for x in L]; whole=unary_union([s.buffer(.01) for s in sh]); fill=C.forks(L)
k=170; x0,x1,y0,y1=-.3,9.4,-3.2,3.2; im=Image.new('RGB',(int((x1-x0)*k),int((y1-y0)*k)),'white'); d=ImageDraw.Draw(im); f=ImageFont.load_default(20)
to=lambda q:[((a-x0)*k,(y1-b)*k) for a,b in np.asarray(q)[:,:2]]
for s in sh: d.polygon(to(s.exterior.coords),outline='black',fill=(225,225,225))
for s in sh: d.line(to(s.exterior.coords),fill='black',width=2)
bad=0; i=0
for p in fill:
    c=p.representative_point()
    if c.x<-.02 : continue
    open_=p.difference(whole)
    if open_.area<.001: continue
    near=whole.intersection(p.buffer(.05)); parts=[g for g in getattr(near,'geoms',[near]) if g.area>.002]; br=len(parts)>1
    nn=[n for s,n in zip(sh,names) if s.distance(open_)<.02]; col='red' if br else 'green'; d.polygon(to(p.exterior.coords),fill=col)
    if br: bad+=1; d.text(((c.x-x0)*k+6,(y1-c.y)*k-10),str(i),'blue',f); print(i,'BRIDGE fleur-s %.2f v %.2f area %.3f'%(c.x,c.y,open_.area),nn)
    i+=1
im.save(S+'/gaps.png'); print('bridges',bad,'rail from',B.RAIL_FROM/B.K,'field half',B.WIDTH/2/B.K)
