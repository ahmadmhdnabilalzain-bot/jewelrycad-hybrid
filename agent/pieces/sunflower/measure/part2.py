# part2.py name.. : coarse look at single groups, closed as the piece is, beside the photo -> p2_NAME.png
import sys,dataclasses,numpy as np,time; W=__import__('os').environ['SUN_W']+'/'; sys.path[:0]=['engine','agent/pieces/sunflower']
import build as B, seats, manifold3d as m3; from bench import look,valleys; from PIL import Image
d=np.radians(15); az=lambda k:B.polar
def front(ps,f): return [q for q in ps if f(np.array(q.bounding_box()).reshape(2,3).mean(0))]
def shank():
    return B.shank(B.strip_curve())+B.mirrored(B.side_wall(B.Gallery()),[B.MIRRORS[0],B.MIRRORS[2]])
G={'seed':(lambda:front(B.flower(),lambda c:np.hypot(c[0],c[1])<3.2),(790,55,330,230,3)),
   'leaf':(lambda:B.leaf(),(1010,395,210,180,4.5)),
   'petal':(lambda:[B.slurry(B.outer_petal(0.),across=.17).rotate((0,0,(k+.5)*15)) for k in (22,23,0,1,2)],(850,320,230,140,4.5)),
   'rosette':(lambda:B.rosette()+B.leaf()[:6],(1140,500,150,150,5)),
   'bud':(lambda:B.bud(),(1210,290,160,260,3.5)),
   'strip':(lambda:B.mirrored(B.shoulder_strip(B.strip_curve()),B.MIRRORS)+B.bud(),(1130,270,280,300,3)),
   'shank':(shank,(480,400,960,650,1.5)),'grid':(shank,(620,690,420,300,2.6)),'wall':(lambda:B.side_wall(B.Gallery()),(520,390,800,300,1.9))}
for n in sys.argv[1:]:
    t0=time.time(); raw=n.endswith('-'); n=n.rstrip('-'); f,(x,y,w,h,k)=G[n]; m=m3.Manifold.batch_boolean(f(),m3.OpType.Add)
    if not raw:
        m+=B.closed(m)
        for _ in range(2): m=seats.trimesh_to_manifold(seats.manifold_to_trimesh(valleys.floors(m,.14,.155)))
    t=seats.manifold_to_trimesh(m).apply_translation(B.SHIFT); c=B.CAMERA; W_,H_=int(w*k),int(h*k)
    c=dataclasses.replace(c,cx=(c.cx-x)*k,cy=(c.cy-y)*k,focal=c.focal*k,width=W_,height=H_)
    r=look.on_white(look.render(t,[],c,W+f'w/v_2{n}','yellow',views=('photo',),samples=32)['photo']).resize((W_,H_))
    b=Image.open(W+'photos/f1.jpg').convert('RGB').crop((x,y,x+w,y+h)).resize((W_,H_),3); s=Image.new('RGB',(2*W_+6,H_)); s.paste(b,(0,0)); s.paste(r,(W_+6,0)); s.save(W+f'w/p2_{n}.png'); print(n,len(t.faces),round(t.volume,2),round(time.time()-t0),'s',flush=True)
