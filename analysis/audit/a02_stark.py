"""Claims: size label = ID in 0.1 mm (Stark x5, +-0.03); Stark resized by uniform scale;
cm units. Own method: bore = max inscribed circle of the axial projection raster;
scale = least-squares similarity (scale + translation, no rotation) on the
vertex arrays, which share face order across sizes."""
import numpy as np
from alib import EX, read_tris, ring_frame

base = EX + "dog-necklet20230301-31845-fk9jao/enbo/dog-necklet/Ring_StarkHouse_%d.stl"
sizes = [175, 185, 195, 205, 215]
T = {s: read_tris(base % s).astype(np.float64) * 10.0 for s in sizes}  # cm -> mm
ref = T[175].reshape(-1, 3)
print("size  axis  ID_mm   label_mm  ID-label  k_ls      k_ID     k_label   resid_p50  p99    max   affine_sv")
for s in sizes:
    ax, c, r = ring_frame(T[s], res=0.01)
    X = T[s].reshape(-1, 3)
    a = ref - ref.mean(0); b = X - X.mean(0)
    k = (a * b).sum() / (a * a).sum()
    res = np.linalg.norm(b - k * a, axis=1)
    A, *_ = np.linalg.lstsq(np.c_[a, np.ones(len(a))], b, rcond=None)
    sv = np.linalg.svd(A[:3])[1]
    ID = 2 * r
    if s == 175: ID175 = ID
    print(f"{s}  {ax}   {ID:7.3f}  {s/10:7.2f}  {ID - s/10:+7.3f}  {k:.5f}  {ID/ID175:.5f}  {s/175:.5f}  "
          f"{np.percentile(res,50):.4f}  {np.percentile(res,99):.4f}  {res.max():.3f}  {np.round(sv,5)}")
