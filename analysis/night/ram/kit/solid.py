import os,sys,numpy as np; import form,detail; from bench import clay,locks
S=os.environ['S']; n,d=sys.argv[1:]; os.makedirs(f'{S}/{d}',exist_ok=True); g=form.block(detail.STEP)
m,r=locks.finish(clay.Clay(np.load(f'{S}/cache/{n}.npy'),g.lo,g.step))[:2]; print(r,m.is_watertight,m.body_count,round(m.volume,1)); np.savez(f'{S}/{d}/solid.npz',v=m.vertices,f=m.faces,n=m.vertex_normals)
