"""sec.py stl x,y,z ...: three sections through each place"""
import sys;sys.path[:0]=['engine'];import numpy as np,trimesh,seats,matplotlib;matplotlib.use('Agg');import matplotlib.pyplot as plt
import os;S=os.environ['SCRATCH'].rstrip('/')+'/';M=seats.trimesh_to_manifold(trimesh.load(sys.argv[1]));at=[np.array([float(v) for v in a.split(',')]) for a in sys.argv[2:]]
F,A=plt.subplots(len(at),3,figsize=(21,7*len(at)),squeeze=False)
for row,c in zip(A,at):
    for a,(k,(i,j)) in zip(row,[(0,(2,1)),(2,(0,1)),(1,(0,2))]):
        R=np.zeros((3,4));R[0,i]=R[1,j]=R[2,k]=1
        if np.linalg.det(R[:,:3])<0:R[2]*=-1
        for l in M.transform(R).slice((R[:,:3]@c)[2]).to_polygons():a.fill(*np.array(l).T,alpha=.15);a.plot(*np.r_[l,l[:1]].T,'k',lw=1)
        a.plot(c[i],c[j],'r+',ms=25);a.set_xlim(c[i]-1.5,c[i]+1.5);a.set_ylim(c[j]-1.5,c[j]+1.5);a.set_aspect('equal');a.grid();a.set_title('xyz'[k]+f'={c[k]}')
plt.savefig(S+'sec.png',dpi=60,bbox_inches='tight')
