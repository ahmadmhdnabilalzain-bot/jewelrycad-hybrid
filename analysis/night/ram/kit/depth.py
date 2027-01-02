# how deep a cut lies under the skin beside it, along lines square to it: the fine field's own numbers
import sys,os,numpy as np; sys.path.insert(0,'.'); import form
from scipy.ndimage import map_coordinates,gaussian_filter1d
S=os.environ['S']; g=form.block(.045); f=np.load(f'{S}/cache/{sys.argv[1]}.npy',mmap_mode='r'); co=form.block(.1); co.f=np.load(f'{S}/cache/{sys.argv[2]}.npy')
def val(p): 
    lo=np.floor((p.min(0)-g.lo)/.045).astype(int)-2; hi=np.ceil((p.max(0)-g.lo)/.045).astype(int)+3
    return map_coordinates(np.array(f[tuple(slice(a,b) for a,b in zip(lo,hi))]),((p-g.lo)/.045-lo).T,order=1)
def height(p,n):
    h=np.arange(-.9,.9,.01); q=p[:,None]+n[:,None]*h[None,:,None]; v=val(q.reshape(-1,3)).reshape(len(p),-1); return h[(v<0).cumprod(1).sum(1).clip(1)-1]
def cut(name,p,n,half=.45):
    d=np.gradient(p,axis=0); o=np.cross(d,n); o/=np.linalg.norm(o,axis=1,keepdims=True); s=np.arange(-half,half+.01,.02)
    R=np.array([height(p[i]+o[i]*s[:,None],np.repeat(n[i][None],len(s),0)) for i in range(0,len(p),max(len(p)//12,1))])
    dep=[]
    for r in R:
        k=8+np.argmin(r[8:-8]); a,b=r[:k+1].argmax(),k+r[k:].argmax(); chord=np.interp(s[k],[s[a],s[b]],[r[a],r[b]]); dep.append(chord-r[k])
    print(name,'deep mm along it',np.round(dep,2))
for who,px in (('mouth middle',[(780,1337),(742,1345),(705,1348),(668,1343),(642,1333)]),):
    p,n,t=form.run(*form.at(co,'F',px),60,3); cut(who,p,n)
for v,lo in (('L',slice(8,16)),('R',slice(10,19))):
    import form as F
    B=np.array(F.BALL[v][(8 if v=='L' else 7):(17 if v=='L' else 17)],float); c0=np.array(F.BALL[v],float).mean(0); B=B+ (B-c0)/np.linalg.norm(B-c0,axis=1,keepdims=True)*5
    p,n,t=form.run(*form.at(co,v,B),60,3); cut('cheek side of eye '+v,p,n,.5)
