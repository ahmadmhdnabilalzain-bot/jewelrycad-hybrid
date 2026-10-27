"""Seat match on designer STLs: detected seats, each pavé stone set `depth` x its size below the pit's rim point.
usage (#348): cd engine && PYTHONPATH=. uv run python -P ../analysis/render_step/seat_match_348/seat_match.py <designer dir> <out.json>"""
import dataclasses, json, sys, time
from pathlib import Path
import numpy as np, trimesh
import seat_stones as SS
out = {}
for f in sorted(Path(sys.argv[1]).glob('*.stl')):
    t = time.time()
    m = trimesh.load(f, force='mesh')
    seats = SS.detect_seats(m)
    row = {'seats': len(seats), 'cut': sum(s.kind == 'cut' for s in seats)}
    for depth in (0.0, 0.5):
        stones = []
        for s in seats:
            st = s.stone()
            n = np.asarray(s.normal) / np.linalg.norm(s.normal)
            if st.setting == 'pave':
                st = dataclasses.replace(st, position=tuple(map(float, np.asarray(st.position) - depth * s.d * n)))
            stones.append(st)
        _, rep = SS.fill(m, stones, seats=seats, invent=False) if stones else (None, {'empty_seats': 0})
        row[f'empty@{depth}'] = rep['empty_seats']
    row['s'] = round(time.time() - t)
    out[f.name] = row
    print(f.name, row, flush=True)
Path(sys.argv[2]).write_text(json.dumps(out, indent=1))
