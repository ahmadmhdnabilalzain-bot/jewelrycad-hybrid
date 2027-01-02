"""Narrow air: from points on the skin straight out, the next skin nearer than .08. Then how high the ground between the ornaments stands."""
import sys; S='/tmp/piece8'; sys.path[:0]=['engine','agent/pieces/scrollband']
import build as B,numpy as np,trimesh,rays,seats; from scipy.spatial import cKDTree; from scipy import ndimage
m,_=B.castings('light' in sys.argv,'set' in sys.argv); m.export(S+'/air.ply'); print(round(m.volume*.0155,3),len(m.faces)); np.random.seed(1)
p,f=trimesh.sample.sample_surface(m,900000); n=m.face_normals[f]; r=np.hypot(p[:,0],p[:,2]); k=r>B.R-.05; p,n=p[k],n[k]

class T:
    @staticmethod
    def intersects_location(o,d,multiple_hits=False):
        x=rays.first_hit(m,o,d); x=np.asarray(x[0] if isinstance(x,tuple) else x); i=np.flatnonzero(np.isfinite(x)); return o[i]+d[i]*x[i][:,None],i,None
if T is None: import inspect; print([x for x in dir(rays) if x[0]!='_'])
else:
    loc,i,_=T.intersects_location(p+n*2e-4,n,multiple_hits=False); d=np.linalg.norm(loc-p[i],axis=1); q=p[i][d<.08]; d=d[d<.08]; print('points',len(q))
    if len(q):
        from scipy.sparse.csgraph import connected_components; t=cKDTree(q); g=t.sparse_distance_matrix(t,.12); c=connected_components(g)[1]
        for j in np.argsort(-np.bincount(c))[:400]:
            u=q[c==j]; 
            hh=np.hypot(u[:,0],u[:,2])-B.R
            if len(u)<4 or hh.min()>.12 or np.ptp(hh)<.08: continue
            a=u.mean(0); s=np.radians(np.degrees(np.arctan2(a[0],a[2]))-np.degrees(B.PHOTO_S0/B.R))*B.R; sc=((s-B.CARVED_S+B.PITCH/2)%B.PITCH-B.PITCH/2)/B.K
            h=np.hypot(u[:,0],u[:,2])-B.R; print(len(u),'fleur-s %.2f v %.2f up %.2f..%.2f wide %.3f..%.3f'%(sc,a[1]/B.K,h.min(),h.max(),d[c==j].min(),np.median(d[c==j])))
a,v=np.arange(0,2*np.pi,.02/B.R),np.arange(-B.RAIL_FROM+.03,B.RAIL_FROM-.03,.02); A,V=np.meshgrid(a,v,indexing='ij'); N=np.stack([np.sin(A),0*A,np.cos(A)],-1).reshape(-1,3); O=N*(B.R+3)+np.c_[np.zeros(A.size),V.ravel(),np.zeros(A.size)]
if T is not None:
    loc,i,_=T.intersects_location(O,-N,multiple_hits=False); H=np.full(A.size,-9.); H[i]=np.hypot(loc[:,0],loc[:,2])-B.R; H=H.reshape(A.shape); ch=H<.12
    low=(H>.02)&(H<.12); print('low ground .02-.12: %.2f %% of the channel'%(100*low.sum()/ch.sum())); L,c=ndimage.label(ndimage.binary_opening(low,np.ones((3,3)))); sz=ndimage.sum(low,L,range(1,c+1)) if c else []; print('patches',c,'largest mm2',np.round(sorted(np.array(sz)*.0004)[-6:],3))
