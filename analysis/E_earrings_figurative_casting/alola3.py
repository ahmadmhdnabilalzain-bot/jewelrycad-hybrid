import numpy as np, trimesh
from scipy.spatial import cKDTree
a=trimesh.load('alola_removed.stl'); b=trimesh.load('alola_added.stl')
for m in (a,b): m.apply_scale(10)
# added faces whose centroid is far (>0.02mm) from removed surface vertices
ta=cKDTree(a.triangles_center); tb=cKDTree(b.triangles_center)
db,_=ta.query(b.triangles_center); da,_=tb.query(a.triangles_center)
for tol in (0.005,0.02,0.05):
    print(tol,'new in with',(db>tol).sum(),'gone from without',(da>tol).sum())
new=b.submesh([np.where(db>0.02)[0]],append=True); gone=a.submesh([np.where(da>0.02)[0]],append=True)
new.export('alola_new.stl')
for nm,m in (('NEW',new),):
    print(nm,'faces',len(m.faces),'area %.2f'%m.area,'bounds',m.bounds.round(2).tolist())
    for c in sorted(m.split(only_watertight=False),key=lambda x:-x.area)[:12]:
        print('   area %.2f faces %d ext %s ctr %s'%(c.area,len(c.faces),c.extents.round(2),c.bounds.mean(0).round(2)))
# full model context (low mem: use 'with' file via memmap -> only to get bounds per axis & local thickness near attachments)
for c in sorted(new.split(only_watertight=False),key=lambda x:-x.area):
    v=c.vertices; ctr=v.mean(0); _,s,vt=np.linalg.svd(v-ctr,full_matrices=False); ax=vt[0]; t=(v-ctr)@ax
    rad=np.linalg.norm((v-ctr)-np.outer(t,ax),axis=1); L=t.max()-t.min()
    bins=np.linspace(t.min(),t.max(),6)
    prof=[round(2*float(rad[(t>=x)&(t<=y)].max()),2) for x,y in zip(bins[:-1],bins[1:]) if ((t>=x)&(t<=y)).any()]
    print('piece wt',c.is_watertight,'len %.2f'%L,'axis',ax.round(2),'d_profile',prof,'ends',(ctr+ax*t.min()).round(2),(ctr+ax*t.max()).round(2))
