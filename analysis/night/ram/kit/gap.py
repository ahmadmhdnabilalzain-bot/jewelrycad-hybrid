# rays outwards from the skin, marched through the fine field: where they meet metal again within .4 mm
import os,sys,numpy as np; sys.path.insert(0,'.'); import form
from scipy.ndimage import map_coordinates; from skimage.measure import marching_cubes
S=os.environ['S']; g=form.block(.045); lo=np.array([-9.5,-16,-3]);hi=np.array([9.5,7,15]); a=((lo-g.lo)/.045).astype(int); b=np.minimum(((hi-g.lo)/.045).astype(int),g.shape)
for m in sys.argv[1:]:
    f=np.array(np.load(f'{S}/cache/{m}.npy',mmap_mode='r')[tuple(slice(i,j) for i,j in zip(a,b))]); v,_,n,_=marching_cubes(f,0,step_size=2)
    G=np.stack(np.gradient(f)); n=np.stack([map_coordinates(q,v.T,order=1) for q in G],1); n/=np.linalg.norm(n,axis=1,keepdims=True)+1e-9
    best=np.full(len(v),9.)
    out=np.zeros(len(v),bool)
    for h in np.arange(.04,.42,.02):
        w=map_coordinates(f,(v+n*h/.045).T,order=1); out|=w>.01; hit=out&(w<0)&(best>8); best[hit]=h
    k=best<.4; p=(v[k]+a)*.045+g.lo; u,i=np.unique(np.round(p/1.5)*1.5,axis=0,return_inverse=True); i=i.ravel()
    print(m,k.sum(),sorted([(u[j].tolist(),int((i==j).sum()),round(float(best[k][i==j].min()),2)) for j in range(len(u))],key=lambda s:-s[1])[:9])
