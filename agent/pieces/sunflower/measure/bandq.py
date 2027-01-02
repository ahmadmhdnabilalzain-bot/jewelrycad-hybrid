import sys; W=__import__('os').environ['SUN_W']+'/w/'; sys.path[:0]=['engine','agent/pieces/sunflower']
import build as B, final_check as F, seats, manifold3d as m3, numpy as np
from bench import wires
p=B.mirrored(B.side_wall(B.Gallery()),[B.MIRRORS[0],B.MIRRORS[2]])+([] if "wall" in sys.argv else B.shank(B.strip_curve())+B.mirrored(B.shoulder_strip(B.strip_curve()),B.MIRRORS))
m=m3.Manifold.batch_boolean(p,m3.OpType.Add)-wires.finger_hole(B.BORE); m=seats.manifold_to_trimesh(m)
b=F.measure_band(m)
for v,n in ((b.width,'width'),(b.per_angle,'thick')):
    g=(np.degrees(b.theta)-90+180)%360-180; print(n,[(int(a),round(float(v[np.argmin(abs(g-a))]),2)) for a in list(range(0,75,4))+list(range(80,181,10))])
for x in F.check_band(m,F.Expected('ring',1,inner_diameter_mm=17.35)): print(x.name,x.status,x.value,x.limit,str(x.reason)[:200],str(x.where)[:160] if hasattr(x,'where') else '')
