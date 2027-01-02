import sys; sys.path[:0]=['engine','agent/pieces/scrollband']
import build as B,numpy as np,rays; from scipy import ndimage
for l in ((False,True) if 'both' in sys.argv else (False,)):
    m,_=B.castings(l)
    a,v=np.meshgrid(np.arange(0,2*np.pi,.02/B.R),np.arange(.03-B.RAIL_FROM,B.RAIL_FROM-.03,.02),indexing='ij'); d=-np.stack([np.sin(a),0*a,np.cos(a)],-1).reshape(-1,3)
    far,_=rays.first_hit(m,-d*(B.R+3)+np.c_[0*a.ravel(),v.ravel(),0*a.ravel()],d); h=(3-far).reshape(a.shape)
    low=ndimage.binary_opening((h>.02)&(h<.15),np.ones((3,3))); L,n=ndimage.label(low); print(l,'total',round(low.sum()*4e-4,4),'patches',n)
    for j in range(1,n+1):
        k=L==j; A=a[k].mean(); V=v[k].mean(); s=A*B.R-B.PHOTO_S0; ds=[((s-((q+.5)*B.PITCH)+np.pi*B.R)%(2*np.pi*B.R))-np.pi*B.R for q in range(B.REPEATS)]; q=min(ds,key=abs)
        print('  mm2 %.4f high %.2f..%.2f from nearest stone s %.2f v %.2f (r %.2f; peg at r %.2f)'%(k.sum()*4e-4,h[k].min(),h[k].max(),q,V,np.hypot(q,V),B.PEG_AT))
