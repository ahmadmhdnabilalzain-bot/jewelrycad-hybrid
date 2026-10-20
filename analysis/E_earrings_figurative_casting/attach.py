"""Local model thickness at each support touch point vs model distribution. usage: attach.py supported.stl supports.json"""
import json,sys
import numpy as np, trimesh
from scipy.spatial import cKDTree
m=trimesh.load(sys.argv[1],force='mesh')
parts=m.split(only_watertight=False)
model=[c for c in parts if c.is_watertight and (2-c.euler_number)//2>=5]
d=json.load(open(sys.argv[2]))
def thick(c, pts, nrm):
    o=pts-nrm*1e-3
    loc,ri,_=c.ray.intersects_location(o,-nrm,multiple_hits=False)
    t=np.full(len(pts),np.nan); t[ri]=np.linalg.norm(loc-o[ri],axis=1); return t
for k,c in enumerate(model):
    p,fi=trimesh.sample.sample_surface(c,4000,seed=1); n=c.face_normals[fi]
    tt=thick(c,p,n); c._p=p; c._t=tt; c._tree=cKDTree(p)
    print('model',k,'ext',c.extents.round(2),'bounds',c.bounds.round(2).tolist(),'thick p10/50/90/max',np.nanpercentile(tt,[10,50,90,99]).round(2))
rows=[]
for r in d['supports']:
    if not r['touch_pts']: continue
    q=np.array(r['touch_pts'])
    best=min(range(len(model)),key=lambda k:model[k]._tree.query(q)[0])
    c=model[best]; idx=c._tree.query_ball_point(q,1.5)
    loc=np.nanmedian(c._t[idx]) if idx else np.nan
    pct=float((c._t[~np.isnan(c._t)]<loc).mean())
    dp=[x for x in r['d_profile'] if x]
    kind='sprue' if max(dp)>1.3 and r['zmin']>1 else ('branch' if r['zmin']>1 else 'pin')
    rows.append((kind,best,round(float(loc),2),round(pct,2),dp[-1],r['tilt_from_z'],q.tolist()))
for kind in ('sprue','branch','pin'):
    R=[x for x in rows if x[0]==kind]
    print(kind,len(R),'local thick median',np.median([x[2] for x in R]),'pctile median',np.median([x[3] for x in R]))
    for x in R: print('  ',x)
