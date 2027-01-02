import sys; sys.path[:0]=['engine','agent/pieces/scrollband']
import build as B,numpy as np,seats,manifold3d as m3
base=B.rail_band()-B.finger_face(False)
def full(s):
    return seats.apply_settings(B.rail_band(),[B.stations(s)[0]],max_faces=None)-B.finger_face(False)
a,b=full(False),full(True); print('vol',round(a.volume(),4),round(b.volume(),4),'added',round((b-a).volume(),3),'taken',round((a-b).volume(),3))
for s in (0,1): print('pegs over the cut band',[round((p-(base-m3.Manifold.batch_boolean(B.stations()[0].cutters,m3.OpType.Add))).volume(),4) for p in B.stations(bool(s))[0].retainers])
