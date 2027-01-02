import sys; S='/tmp/piece8'; sys.path[:0]=['engine','agent/pieces/scrollband']
import build as B,carving as C,numpy as np,trimesh,rays,seats; from bench import solids; from scipy.spatial import cKDTree; from scipy.sparse.csgraph import connected_components
def slits(m,name):
    np.random.seed(1); p,f=trimesh.sample.sample_surface(m,900000); n=m.face_normals[f]; r=np.hypot(p[:,0],p[:,2]); k=r>B.R-.02; p,n=p[k],n[k]
    d,_=rays.first_hit(m,p+n*2e-4,n); q=p[d<.05]; out=[]
    if len(q):
        c=connected_components(cKDTree(q).sparse_distance_matrix(cKDTree(q),.12))[1]
        for j in range(c.max()+1):
            u=q[c==j]; h=np.hypot(u[:,0],u[:,2])-B.R
            if len(u)<4 or h.min()>.12 or np.ptp(h)<.08: continue
            a=u.mean(0); s=np.arctan2(a[0],a[2])*B.R-B.PHOTO_S0; sc=((s-B.CARVED_S+B.PITCH/2)%B.PITCH-B.PITCH/2)/B.K; out.append((round(sc,2),round(a[1]/B.K,2),len(u)))
    print(name,len(m.faces),sorted(out),flush=True)
st=B.stations(); one=B.wings(C.WING)+B.fleurs(C.FLEUR); slits(seats.manifold_to_trimesh(B._placed(one)),'carving')



