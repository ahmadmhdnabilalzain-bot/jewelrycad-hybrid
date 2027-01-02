import sys,numpy as np; sys.path[:0]=['engine','agent/pieces/sunflower']
import build as B
g=B.Gallery(); got=[]; rec=[]; o,tb=B.oval,B.tube
def tube(p,*a,**k): rec.append(np.asarray(p)); return tb(p,*a,**k)
def oval(g,s,h):
    B.tube=tube; n=len(rec); r=o(g,s,h); B.tube=tb; got.append((s,rec[n])); return r
B.oval=oval; B.side_wall(g); head=g.s[11]
def open_(p):
    q=p-p.mean(0); a=np.linspace(0,np.pi,72,endpoint=False); u,_,vt=np.linalg.svd(q,full_matrices=False); f=q@vt[:2].T
    w=[np.ptp(f@[np.cos(t),np.sin(t)]) for t in a]; return min(w)-2*B.OVAL,max(w)-2*B.OVAL
for n,t in (('head',lambda s:abs(s)<head-1e-6),('shank',lambda s:abs(s)>=head-1e-6)):
    v=np.array([open_(p) for s,p in got if t(s)]); print(n,len(v),'short side min/med/max',np.percentile(v[:,0],[0,50,100]).round(2),'long side',np.percentile(v[:,1],[0,50,100]).round(2),'under .30:',(v[:,0]<.3).sum())
    print('  by s',[(round(s,1),round(open_(p)[0],2)) for s,p in sorted((x for x in got if t(x[0]) and x[0]>=0),key=lambda x:x[0])])
