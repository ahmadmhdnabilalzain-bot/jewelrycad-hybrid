"""Do the cut edges survive into the delivered file? Section across one crest hair and one brow ridge, sculpt (detail.npz) against STL, both at the final size.   section.py <work> <stl> <out.png>"""
import sys,numpy as np,trimesh; sys.path.insert(0,'.')
from skimage.measure import marching_cubes
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
S,stl,out=sys.argv[1:4]; z=np.load(S+'/marks.npz'); d=np.load(S+'/detail.npz'); m=trimesh.load(stl)
f,st,lo=d['f'],float(d['step']),d['lo']
def field_cut(c,a,n):
    from scipy import ndimage as nd
    u=np.arange(-.9,.9,.01); w=np.arange(-.45,.45,.005); P=c+u[:,None,None]*a+w[None,:,None]*n; v=nd.map_coordinates(f,((P/.982-lo)/st).reshape(-1,3).T,order=1).reshape(len(u),len(w)); i=(v<0)[:,::-1].argmax(1); return u,w[::-1][i]
def mesh_cut(c,a,n,t):
    s=trimesh.intersections.mesh_plane(m,t,c)-c; x,y=(s@a),(s@n); k=(np.abs(x).max(1)<1)&(np.abs(y).max(1)<.5); u=np.arange(-.9,.9,.01); o=np.full(len(u),-np.inf)
    for (x0,x1),(y0,y1) in zip(x[k],y[k]):
        if x0>x1: x0,x1,y0,y1=x1,x0,y1,y0
        j=(u>=x0)&(u<=x1); o[j]=np.maximum(o[j],y0+(y1-y0)*(u[j]-x0)/max(x1-x0,1e-9))
    return u,np.where(np.isfinite(o),o,np.nan)
def turn(u,h):
    q=np.abs(u)<.4; u,h=u[q],h[q]   # sharpest turn over .1 mm, and radius there
    k=8; s=(h[k:]-h[:-k])/(u[k:]-u[:-k]); g=np.degrees(np.arctan(s)); j=5; t=g[j+k//2:]-g[:-(j+k//2)]; i=np.nanargmin(t); return float(-t[i]),float(u[i+k//2])
fig,ax=plt.subplots(1,2,figsize=(14,5)); kinds=z['kinds']; ways=z['ways']
hair=[i for i,k in enumerate(kinds) if k=='hair' and ways[i][:,2].mean()>0]; i=hair[len(hair)//2]
edge=[j for j,k in enumerate(kinds) if k=='edge' and ways[j][:,0].mean()>0 and abs(ways[j][:,2].mean())<8 and ways[j][:,1].mean()>-1]; print('stroke',i,'edges to choose',[(j,ways[j][24,:3].round(1).tolist()) for j in edge])
e=int(sys.argv[4]) if len(sys.argv)>4 else edge[0]
for q,(name,w) in enumerate((('crest stroke',ways[i]),('brow ridge',ways[e]))):
    c=w[24,:3]*.982; n=w[24,3:6]; t=w[26,:3]-w[22,:3]; t/=np.linalg.norm(t); a=np.cross(n,t); a/=np.linalg.norm(a); n=np.cross(t,a); A=field_cut(c,a,n); B=mesh_cut(c,a,n,t); k=np.isfinite(B[1])&(np.abs(A[0])<.45); g=(B[1]-A[1])[k]
    ax[q].plot(*A,'k',label='sculpt'); ax[q].plot(*B,'r',label='18k STL'); ax[q].set_aspect('equal'); ax[q].legend(); ax[q].grid(alpha=.3)
    def depth(h): h=h[k]; v=u_[k]; l=np.interp(v,[v[0],v[-1]],[h[0],h[-1]]); return np.ptp(h-l)
    u_=A[0]; txt='%s at %s: relief sculpt %.3f, STL %.3f mm; sharpest edge turns %.0f deg / %.0f deg within .1 mm; largest gap between the two lines %.3f mm'%(name,c.round(2).tolist(),depth(A[1]),depth(B[1]),turn(*A)[0],turn(*B)[0],np.abs(g-np.median(g)).max()); print(txt); ax[q].set_title(name+', section, mm'); ax[q].set_xlim(-.9, .38)      # past it the brow's window ends
plt.tight_layout(); plt.savefig(out,dpi=90)
