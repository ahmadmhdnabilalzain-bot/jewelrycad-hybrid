import sys,os; import numpy as np, form, detail; from scipy import ndimage as nd
S=os.environ['S']; a,b=(np.load(f'{S}/cache/{n}.npy',mmap_mode='r') for n in sys.argv[1:3]); lo=form.block(detail.STEP).lo; st=detail.STEP
P=[];D=[]
for i in range(0,a.shape[0],3):
    s=np.array(a[i,::3,::3]); q=np.argwhere(np.abs(s)<.07); d=np.abs(np.array(b[i,::3,::3])[tuple(q.T)]-s[tuple(q.T)]); P.append(np.c_[np.full(len(q),i),q*3]); D.append(d)
P=np.vstack(P)*st+lo; D=np.concatenate(D); print('skin points',len(D),'moved over .1 mm: %.1f %%'%(100*(D>.1).mean()))
far=P[D>.1]; g=np.zeros(((np.ptp(P,0)/.6).astype(int)+2),bool); k=((far-P.min(0))/.6).astype(int); g[tuple(k.T)]=1
lab,n=nd.label(g,np.ones((3,3,3)))
w=lab[tuple(k.T)]; d=D[D>.1]
for m in np.argsort(-np.bincount(w))[:30]:
    if m and (w==m).sum()>6: q=far[w==m]; print((w==m).sum(),'mid',q.mean(0).round(1),'from',q.min(0).round(1),'to',q.max(0).round(1),'most',d[w==m].max().round(2))
