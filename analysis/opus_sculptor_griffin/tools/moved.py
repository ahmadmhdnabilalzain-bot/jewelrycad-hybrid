import sys, numpy as np
from skimage.measure import marching_cubes
from scipy.spatial import cKDTree
def sk(p): d=np.load(p); s=float(d['step']); return marching_cubes(np.pad(d['f'],1,constant_values=1.),0.)[0]*s-s+d['lo']
A,B=sk(sys.argv[1]),sk(sys.argv[2]); P=np.r_[A,B]; d=np.r_[cKDTree(B).query(A)[0],cKDTree(A).query(B)[0]]; x,y,z=P.T
rest=~(((x>-1.5)&(y<-1.8))|((y>5)&(abs(z)<4)&(x<0)&(x>-12))|((abs(z)>3.2)&(y>1.8)&(x<4)&(x>-11)))
fwd=rest&(x>-1.5)
for n,m in (('rest',rest),('  of it front of the brows',fwd),('  of it behind them',rest&~fwd)): print(n,'median %.3f p95 %.3f p99 %.3f max %.2f over .1: %.1f%%'%(np.median(d[m]),*np.percentile(d[m],[95,99]),d[m].max(),100*(d[m]>.1).mean()))
