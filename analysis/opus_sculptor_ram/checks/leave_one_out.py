import numpy as np, sys, json
sys.path.insert(0,'.')
import cams
from marks import MARKS
from scipy.spatial.transform import Rotation as Ro
np.set_printoptions(precision=2,suppress=True)
now=cams.load()
def ang(A,B): return np.degrees(np.linalg.norm(Ro.from_matrix(A.R@B.R.T).as_rotvec()))
def rel(c,v): return c[v].R@c['F'].R.T
def angle(c,d,v): return np.degrees(np.linalg.norm(Ro.from_matrix(rel(c,v)@rel(d,v).T).as_rotvec()))
base,p,r,x=cams.fit(MARKS)
print('settled vs marks only, deg:',{v:round(angle(now,base,v),2) for v in 'LRQ'})
sp={v:[] for v in 'LRQ'}
for n in MARKS:
    if n.startswith('ear tip'): continue
    c=cams.fit({k:m for k,m in MARKS.items() if k!=n})[0]
    a={v:angle(c,base,v) for v in 'LRQ'}
    [sp[v].append(a[v]) for v in a]
    print(f'  without {n:14}', {v:round(a[v],1) for v in a})
print('marks per view',{v:sum(v in m for m in MARKS.values()) for v in 'FLRQ'},'seen in both L and R:',[n for n,m in MARKS.items() if 'L' in m and 'R' in m])
