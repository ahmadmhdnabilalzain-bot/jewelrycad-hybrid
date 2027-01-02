import sys; S='/tmp/piece8'; sys.path[:0]=['engine','agent/pieces/scrollband']
import build as B,numpy as np,seats,export,manifold3d as m3
from scipy.spatial import cKDTree
g=B.stones(B.stations())[0]; gm=seats.trimesh_to_manifold(export.gem_mesh(g)); c,n=np.array(g.position),np.array(g.direction)
v=export.gem_mesh(g).vertices; print('girdle over field',round(np.hypot(c[0],c[2])-B.R,3),'culet r - bore',round(np.hypot(v[:,0],v[:,2]).min()-B.ORDERED/2,3))
for s in (False,True):
    st=B.stations(s)[0]
    for p in st.retainers:
        p=B._placed(p); ov=(p^gm).volume(); way=m3.Manifold.cylinder(3,1.1,1.1,128); z=n; y=np.array([0,1.,0]); x=np.cross(y,z); T=np.stack([x,y,z,c],1)
        above=p^way.transform(T); q=np.asarray(above.to_mesh().vert_properties)[:,:3] if above.volume()>1e-6 else np.zeros((0,3))
        h=(q-c)@n; r=np.linalg.norm((q-c)-h[:,None]*n,axis=1); up=(h>.02)&(h<.15) if len(q) else []
        print('set' if s else 'cast','volume',round(p.volume(),4),'in stone',round(ov,5),'over the stone',round(above.volume(),4),'hold within .15 of the girdle',round(1.1-r[up].min(),3) if len(q) and up.any() else 0,'top inner r',round(r.min(),3) if len(q) else '-')
