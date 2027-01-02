import sys; sys.path[:0]=['engine','agent/pieces/met446732']
import numpy as np, trimesh, build as b, repair
from PIL import Image
from bench import look
from bench.camera import Camera
m=trimesh.load('data/proof/signed/met446732/standard/met446732 JOINED - NOT FOR CASTING.stl',force='mesh'); pins=repair.from_manifold(b.clasp_pin()+b.clasp_ball()+b.hinge_pin())
x,y=b.on_plane(b.CLASP_AT); other=repair.from_manifold((b.clasp_pin()+b.clasp_ball()).translate((-x,-y,-b.CLASP_LOW)).rotate((180,0,0)).translate((x,y,b.CLASP_LOW))+b.hinge_pin())
def crop(c,at,held,box,W,name,room):
    x0,y0,x1,y1=box; k=W/(x1-x0); H=int((y1-y0)*k); cam=Camera(c.rot,c.dist,c.focal*k,(c.cx-x0)*k,(c.cy-y0)*k,W,H)
    B,P=(trimesh.Trimesh(q.vertices-at,q.faces,process=False) for q in (m,held))
    p=look.render(B,[],cam,f'/tmp/met/w/cu_{name}',views=('photo',),size=W,extras=[('yellow',P)],room=room)['photo']; im=look.on_white(p).convert('RGB'); im.save(f'/tmp/met/w/cu_{name}.jpg',quality=92); return im.size
c1,c2=b.view_1(),b.view_2(); z=np.zeros(3)
def px(c,s): 
    q=c.project(np.atleast_2d(s)); q=q[0] if isinstance(q,tuple) else q; return q[0][:2]
cl=px(c1,(x,y,0)); hi=px(c1,tuple(b.hinge_frame()[:,3])); print(cl,hi,c1.W if hasattr(c1,'W') else c1)
s=abs(px(c1,(x+10,y,0))-cl).max()/10; print('px/mm',s)
if __name__=='__main__':
    print(crop(c1,z,pins,(cl[0]-22*s,cl[1]-11*s,cl[0]+22*s,cl[1]+9*s),2200,'clasp','tent'),crop(c1,z,pins,(hi[0]-9*s,hi[1]-9*s,hi[0]+13*s,hi[1]+9*s),1600,'hinge','tent'),flush=True)
    print(crop(c2,b.AT_2,other,(980,1480,2540,2180),2200,'heads2',look.photo_room('/tmp/met/k2.jpg')))
