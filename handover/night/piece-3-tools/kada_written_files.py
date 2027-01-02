import sys,glob; sys.path[:0]=['engine','agent/pieces/met446732']
import trimesh, numpy as np, build as b, opens, manifold3d as m3d
from seats import trimesh_to_manifold as M
for w in ('standard','lightweight'):
    m=trimesh.load(f'data/proof/signed/met446732/{w}/met446732 JOINED - NOT FOR CASTING.stl',force='mesh'); m.merge_vertices()
    P=sorted(M(m).decompose(),key=lambda q:q.volume()); print(w,'bodies',[round(q.volume()*.0155,2) for q in P],flush=True)
    s,l=P[-2],P[-1]
    wire=m3d.Manifold.cylinder(30,.4,.4,64,True).rotate([0,90,0]).transform(b.hinge_frame())
    print(' straight 0.8 wire through the bore meets mm3',round((wire^(s+l)).volume(),5),'| wire 1.0:',round((m3d.Manifold.cylinder(30,.495,.495,64,True).rotate([0,90,0]).transform(b.hinge_frame())^(s+l)).volume(),5))
    print(' ',opens.report(s,l),flush=True)
