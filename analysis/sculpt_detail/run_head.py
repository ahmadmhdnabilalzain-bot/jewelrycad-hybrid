import sys, json, time, resource
sys.path.insert(0, 'tools'); sys.path.insert(0, 'engine')
from pathlib import Path
import multipart_bench as M
cid, work, out = sys.argv[1], Path(sys.argv[2]), sys.argv[3]
log = {}
t = time.time()
head, copies, segs, stones = M.sculpted_part(cid, work, M.part_readings()[cid], log)
log['seconds'] = round(time.time() - t)
log['peak_gb'] = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2**20, 2)
log['head_faces'] = head.num_tri()
log['stones'] = len(stones)
Path(out).write_text(json.dumps(log, indent=1, default=str))
d = log['detail']
print(json.dumps({k: log.get(k) for k in ('seconds', 'peak_gb', 'head_faces', 'stones', 'repair')}))
for r in ('sculpt', 'changed'):
    print(r, json.dumps(d['regions'][r]))
print('whole', json.dumps({k: d[k] for k in ('faces', 'faces_per_mm2', 'chord_um', 'detail_edge_mm', 'turn_wide_deg')}))
print('printer', d['printer_ready'], 'floor_sculpt', d['floor_sculpt'])
