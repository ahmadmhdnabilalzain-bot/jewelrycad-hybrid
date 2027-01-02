# the bowl's own wall: from every point of its inner skin straight out to the next skin; outside the stones' channels and reliefs
import sys,pickle,numpy as np,trimesh
R='/home/user/jewelrycad-hybrid'; sys.path[:0]=[R+'/engine',R+'/agent/pieces/met238030']
import build as b,traced,rays,final_check as fc
m=pickle.load(open(sys.argv[1],'rb')).metal if sys.argv[1].endswith('pkl') else trimesh.load(sys.argv[1]); wall=b.WALLS[sys.argv[2]]
man,P,N,each=fc._surface(m)
inner=b.seats.manifold_to_trimesh(b.union([b.dome_solid(wall),b.bowl_dip(wall)]))
on=np.flatnonzero((N[:,2]<-.2)&(P[:,2]>1.5)); d=np.abs(trimesh.proximity.signed_distance(inner,P[on][::1])) if len(on)<1 else None
h=b.seats.trimesh_to_manifold(inner); near=np.array([bool(h.ray_cast(tuple(p-.02*n),tuple(p+.02*n))) for p,n in zip(P[on],N[on])]); on=on[near]
for px in traced.EYES:
    e=b.Eye.on(px); u=(P[on]-e.at)@np.array(e.axes).T; on=on[np.hypot(u[:,0],u[:,1])>5.15]
t=rays.first_hit(m,P[on]-1e-4*N[on],-N[on])[0]
print(sys.argv[2],'bowl skin read',round(len(on)*each),'mm2; thinnest',t.min().round(3),'1 %',np.percentile(t,1).round(3),'median',np.median(t).round(3))
for i in np.argsort(t)[:12]: print('  ',t[i].round(3),P[on[i]].round(2).tolist())
