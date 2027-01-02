import sys,pickle,numpy as np,manifold3d as m3; R='/home/user/jewelrycad-hybrid'; sys.path[:0]=[R+'/engine',R+'/agent/pieces/met238030']
import castability as c, build as b,traced
p=pickle.load(open(sys.argv[1],'rb')); m=p.metal; M=m3.Manifold(m3.Mesh(np.asarray(m.vertices,np.float32),np.asarray(m.faces,np.uint32))); B=sorted(M.decompose(),key=lambda x:-x.volume())
got=c.read_walls(B,.45); W,across,f=got
for a,mm,sel in c.true_walls(*got,thr=.45)[:14]:
    at=c.patch_place(W,sel,mm); r=[round(float(np.hypot(*((at-e.at)@np.array(e.axes).T)[:2])),2) for e in map(b.Eye.on,traced.EYES)]; print(round(a,2),'mm2 median',round(mm,3),'least',across[sel].min().round(3),at.round(2).tolist(),'r',min(r))
