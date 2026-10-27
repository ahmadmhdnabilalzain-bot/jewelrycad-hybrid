"""Dump finish.apply's crisp-detail and repeated-elements stages on a job's work meshes (diagnosis, #312)."""
import json, sys, time, pickle
from pathlib import Path
sys.path.insert(0, str(__import__('pathlib').Path(__file__).resolve().parents[2] / 'engine'))
import numpy as np, trimesh
import job, finish as Fi

jd, key, out = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3]); out.mkdir(exist_ok=True)
mesh = trimesh.load(jd / 'work/gallery.stl', process=True)
base = trimesh.load(jd / 'work/shank.stl', process=True)
rj = json.loads((jd / 'job_report.json').read_text())
spec, _ = job.step_understand(jd / 'input' / rj['photo'], key, None)
target = rj['order']['target_id_mm']
if not mesh.is_watertight:
    mesh = job._trimesh(job._manifold(mesh))
skin = job.on_skin(base); R = target / 2
prot = lambda C: (~skin(C)) | (np.hypot(C[:, 0], C[:, 2]) <= R + 0.05)
m, rounds = Fi.refine_local(mesh, job.FINISH_MAX_EDGE, protect=prot)
frozen = Fi.protect_mask(m, prot)
wall = Fi.wall_thickness(m)
t = time.time()
m, _ = Fi.polish(m, frozen=frozen, wall=wall)
m, _ = Fi.sharpen(m, frozen=frozen, wall=wall); m, _ = Fi.unsharp(m, frozen=frozen, wall=wall)
print('polish+sharp', time.time() - t)
m.export(out / 'crisp.stl'); np.save(out / 'frozen.npy', frozen); np.save(out / 'wall.npy', wall)
t = time.time()
r, rep = Fi.regularise(m, frozen=frozen, wall=wall)
print('regularise', time.time() - t)
r.export(out / 'reg.stl'); (out / 'reg.json').write_text(json.dumps(rep, indent=1, default=str))
