"""A real preview render of a designer STL with its pavé stones SET (girdle 0.5 x d below each pit's rim point).
usage (#348): cd engine && PYTHONPATH=. uv run python -P ../analysis/render_step/seat_match_348/render_set_pave.py <stl> <out dir> hero,front"""
import dataclasses, json, sys, time
from pathlib import Path
import numpy as np, trimesh
import render as R, seat_stones as SS
f, out = Path(sys.argv[1]), Path(sys.argv[2])
m = trimesh.load(f, force='mesh')
seats = SS.detect_seats(m)
gems = []
for s in seats:
    st = s.stone()
    if st.setting == 'pave':
        n = np.asarray(s.normal) / np.linalg.norm(s.normal)
        st = dataclasses.replace(st, position=tuple(map(float, np.asarray(st.position) - 0.5 * s.d * n)))
    gems.append(st)
t = time.time()
files = R.render_job(m, gems, out, metal='yellow', karat=18, preset='preview', name=f.stem, seats=seats,
                     views=sys.argv[3].split(','), invent_stones=False)
print('files', [str(p.relative_to(out)) for p in files], 'seconds', round(time.time() - t))
