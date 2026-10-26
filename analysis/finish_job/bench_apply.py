"""Time finish.apply end to end on one mesh, as job.step_finish calls it (local refine, no scoring), and save the
result, so a speed-up can be shown to give the same STL (#312).

    uv run python analysis/finish_job/bench_apply.py <mesh.stl> <out.npz>      # FINISH_THREADS=1 for one core
    uv run python analysis/finish_job/bench_apply.py --compare <a.npz> <b.npz>

The bore stands in for the job's CAD: faces within 0.25 mm of the finger hole (Y axis) are protected.
"""
import json
import resource
import sys
import time
from pathlib import Path

import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'engine'))
import finish as FN  # noqa: E402


def run(src, out):
    mesh = trimesh.load(src, process=True)
    r_bore = float(np.hypot(*np.asarray(mesh.vertices)[:, [0, 2]].T).min())

    def bore(C):
        return np.hypot(C[:, 0], C[:, 2]) < r_bore + 0.25
    t = time.time()
    m, rep = FN.apply(mesh, {"piece_type": "ring", "techniques": []}, protect=bore, measure=False, refine="local")
    res = {"faces_in": len(mesh.faces), "faces": len(m.faces), "threads": FN.THREADS, "apply_s": round(time.time() - t, 1),
           "peak_gb": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6, 2),
           "kept_up_to": rep.get("kept_up_to"), "dropped": rep.get("dropped"),
           "castability": rep.get("castability", {}).get("after")}
    np.savez(out, V=m.vertices, F=m.faces)
    print(json.dumps(res))


def compare(a, b):
    a, b = np.load(a), np.load(b)
    same = a['V'].shape == b['V'].shape and np.array_equal(a['F'], b['F'])
    print(json.dumps({"identical": bool(same and np.array_equal(a['V'], b['V'])),
                      "max_diff": float(np.abs(a['V'] - b['V']).max()) if same else None}))


if __name__ == '__main__':
    compare(*sys.argv[2:4]) if sys.argv[1] == '--compare' else run(*sys.argv[1:3])
