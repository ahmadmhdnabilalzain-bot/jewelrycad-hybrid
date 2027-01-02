import os,sys,gc,json,numpy as np,trimesh
from pathlib import Path
import metal as M, form, detail
from bench import clay, locks
S=os.environ['S']; F,G,N=sys.argv[1:]; os.makedirs(S+'/'+N,exist_ok=True); D=Path(S)/N
q=form.block(.1); f=np.load(S+'/cache/'+F+'.npy'); plain=clay.Clay(M.gaussian_filter(f,M.BLUR/q.step).astype(np.float32),q.lo,q.step)
room,mm3=M.hollowed(plain); print('room',round(mm3),flush=True)
g=form.block(detail.STEP); solid=clay.Clay(np.load(S+'/cache/'+G+'.npy'),g.lo,g.step)
sm,sr=locks.finish(solid)[:2]; print('solid',sr,sm.is_watertight,round(sm.volume,1),'bodies',sm.body_count,flush=True); np.savez(D/'solid.npz',v=sm.vertices,f=sm.faces,n=sm.vertex_normals); del sm; gc.collect()
sol=M.taken_out(solid,room,plain.step); del solid; gc.collect()
m,r=locks.finish(sol)[:2]; print(r,m.is_watertight,round(m.volume,1),'bodies',m.body_count,flush=True); del sol; gc.collect()
np.savez(D/'hollow.npz',v=m.vertices,f=m.faces,n=m.vertex_normals); del room; gc.collect()
for n in ('hollow','hollow_fed','solid','solid_fed'):
    z=np.load(D/(n.split('_')[0]+'.npz')); w=trimesh.Trimesh(z['v'],z['f'],process=False)
    if 'fed' in n: w=M.fed(w,n.split('_')[0])[0]
    r=M.checked(w,n,D)[0]; fl=r['checks']['flow']; print(n,r['verdict'],fl['verdict'],fl['hot_spot_grid']['counts'],[(x['centre'],x['mass_volume_mm3'],x['porosity_risk']) for x in fl['isolated_masses']],r['risky'],flush=True)
