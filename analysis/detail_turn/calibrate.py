"""turn_surface_deg (DETAIL_RESULTS.md section 9, #312) on a set of STLs: the turn numbers, the feature lines found and
the printer bar. usage: uv run python analysis/detail_turn/calibrate.py OUT.json MESH [MESH ...]
(the designer STLs: training-data-v1/training_designer_stl.zip; H6's raw-skin STL: phase3-jobs-v2/H6_job.zip; the
pave dome: analysis/detail_crops/pave_dome.py's build, exported)"""
import json, resource, sys, time
sys.path.insert(0, str(__import__('pathlib').Path(__file__).resolve().parents[2] / 'engine'))
import trimesh
import detail_metrics as D

res = {}
for p in sys.argv[2:]:
    m = trimesh.load(p, force='mesh')
    t0 = time.time()
    d = D.measure(m)
    r = {k: d[k] for k in ('faces', 'turn_deg', 'turn_wide_deg', 'turn_surface_deg', 'features')}
    r['printer'] = D.printer_ready(d)['fails']
    r['s'] = round(time.time() - t0, 1)
    res[p.split('/')[-1]] = r
    print(p.split('/')[-1], json.dumps(r), flush=True)
json.dump(res, open(sys.argv[1], 'w'), indent=1)
print('peak GB', resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6)
