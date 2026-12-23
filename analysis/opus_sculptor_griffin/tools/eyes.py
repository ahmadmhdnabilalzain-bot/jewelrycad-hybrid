# eye rings as they show in the front photo, px and mm: photo read by hand on the enlargement; clay = the built ring's own points projected
import sys, numpy as np
from places import C, lines
from core import *
import compose
k=C['F'].px_mm; print('front px/mm %.1f'%k)
PH={'R':dict(outer=(1679,1278,1806,1443),inner=(1696,1290,1797,1420)),'L':dict(outer=(2334,1264,2474,1453),inner=(2341,1285,2458,1437))}
L={n:p for n,(q,p) in lines(['ring R','ring L']).items()}
w=lambda b:(round((b[2]-b[0])/k,2),round((b[3]-b[1])/k,2))
r={'R':float(sys.argv[1]),'L':float(sys.argv[2])}
for s in 'RL':
    c,n,p=compose.eye(s,.1,L,None); ang=np.linspace(0,2*np.pi,24); out=[]
    P=[]
    for i in range(len(p)):
        t=unit(p[(i+1)%len(p)]-p[i-1]); a=unit(np.cross(t,n)); b=np.cross(a,t); P+= [(p[i]+unit(p[i]-c)*compose.OUT[s]+n*0.)+r[s]*(np.cos(q)*a+np.sin(q)*b) for q in ang]
    q=np.asarray(C['F'].project(np.array(P))[0]); print(s,'photo outer w,h mm',w(PH[s]['outer']),'inner',w(PH[s]['inner']),'ring width about',[round((a-b)/2/k,2) for a,b in zip(((PH[s]['outer'][2]-PH[s]['outer'][0]),(PH[s]['outer'][3]-PH[s]['outer'][1])),((PH[s]['inner'][2]-PH[s]['inner'][0]),(PH[s]['inner'][3]-PH[s]['inner'][1])))],' clay outer',w((*q.min(0),*q.max(0))),'ring',2*r[s])
