"""Run: uv run python engine/test_scale_guard.py

The launch gate's CB04/CB08 MemoryError (run 39500670191): the repaired solid closed the bore, canonicalise fell back
to a 0.018 mm rough hole, the ring was scaled x962 to 20 m and shank._mic_2d built a 27484 x 27168 grid. Now
step_canonicalise refuses an out-of-range scale (the attempt fails in seconds as a missed bore) and _mic_2d keeps its
seed grid bounded on any input.

5. (#209) A ring whose AI mesh has no finger hole at all, a signet face over an open scoop seen from the top (the
gate's CB08): with the photo, step_canonicalise completes the hidden shank (hidden_sides) and frames the ring."""
import resource
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).parent))
import job  # noqa: E402
import shank as S  # noqa: E402
import test_hidden_sides as TH  # noqa: E402

ID7 = 11.63 + 0.8128 * 7  # 17.32

# 1. a bore-less solid at the nominal size (a closed bore, like the repaired CB08): fail fast, never scale it
blob = trimesh.creation.icosphere(subdivisions=4, radius=job.NOMINAL_MM / 2)
blob.apply_scale([1.0, 0.7, 0.85])
t = time.time()
try:
    job.step_canonicalise(blob, ID7)
    raise AssertionError('a bore-less solid must not be canonicalised to a ring size')
except ValueError as e:
    msg = str(e)
print(f'bore-less solid: {msg} ({time.time() - t:.1f} s)')
assert msg.startswith('no finger hole found'), msg  # the retry ladder and the gate group it with the bore misses
assert time.time() - t < 120

# 2. a real band still canonicalises to the ordered ID with a sane scale
band = trimesh.creation.annulus(r_min=8.0, r_max=9.8, height=3.0, sections=192)
band.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
out, rep = job.step_canonicalise(band, ID7)
print('band:', rep['source'], rep['id_mm'], 'x', rep['scale'], '->', rep['id_after_scale_mm'])
assert job.SCALE_RANGE[0] <= rep['scale'] <= job.SCALE_RANGE[1]
assert abs(rep['id_after_scale_mm'] - ID7) < 1e-3
assert abs(S.measure_id(out) - ID7) < 0.1

# 3. _mic_2d on points 20 m across (the x962 CB08 ring) stays under a 3 GB address-space cap
rng = np.random.default_rng(0)
ang = rng.uniform(0, 2 * np.pi, 80_000)
rad = rng.uniform(8000.0, 10000.0, 80_000)  # an annulus 20 m across with an 16 m hole, in mm
P = np.c_[rad * np.cos(ang), rad * np.sin(ang)]
soft, hard = resource.getrlimit(resource.RLIMIT_AS)
resource.setrlimit(resource.RLIMIT_AS, (3 * 2 ** 30, hard))
try:
    r = S._mic_2d(P, id_range=None)
finally:
    resource.setrlimit(resource.RLIMIT_AS, (soft, hard))
print('20 m annulus: hole', None if r is None else round(2 * r[1]))
assert r is not None and abs(np.linalg.norm(r[0])) < 500 and 2 * r[1] > 15000

# 4. a ring-sized point set keeps the 0.5 mm seed grid (same result as before the bound)
ang = rng.uniform(0, 2 * np.pi, 20_000)
rad = rng.uniform(ID7 / 2, ID7 / 2 + 1.8, 20_000)
c, r = S._mic_2d(np.c_[rad * np.cos(ang), rad * np.sin(ang)])
assert np.linalg.norm(c) < 0.2 and abs(2 * r - ID7) < 0.2, (c, r)

# 5. a signet face over an open scoop (no finger hole), with its top-view photo: the hidden shank is completed
from types import SimpleNamespace  # noqa: E402
from PIL import Image  # noqa: E402
face_only = TH.scooped_signet()
spec_d = {"piece": {"category": "ring", "type": "ring.signet"}, "view": {"angle": "top"}, "symmetry": "none"}  # as
# test_hidden_sides 1b: the flat section (a D-section's fuller sides cost this synthetic face > PHOTO_TOL of outline)
spec = SimpleNamespace(piece=SimpleNamespace(category='ring'), shank=None, to_dict=lambda: spec_d)
# without the photo it fails as case 1 does ('no finger hole found', rough 0.13 mm); hidden_sides' own hole search is
# skipped as in test_hidden_sides 1b (≈ 1 min, nothing to find)
measure, TH.H._hole = TH.H._hole, lambda m: None
try:
    with tempfile.TemporaryDirectory() as td:
        photo = Path(td) / 'top.png'
        Image.fromarray((TH.photo(face_only, (2.0, 3.0, 0.0)) * 255).astype(np.uint8)).save(photo)
        t = time.time()
        out, rep = job.step_canonicalise(face_only, ID7, spec, photo)
finally:
    TH.H._hole = measure
print('scooped signet:', rep['source'], rep['id_mm'], 'x', rep['scale'], [i['rule'] for i in rep['hidden_sides']['inferred']],
      f'({time.time() - t:.0f} s)')
assert rep['source'].startswith('shank') and abs(rep['id_after_scale_mm'] - ID7) < 1e-3, rep
assert any(i['rule'].startswith('face without a shank') for i in rep['hidden_sides']['inferred'])
assert len(out.split(only_watertight=False)) == 1 and out.is_watertight
assert abs(S.measure_id(out) - ID7) < 0.2
print('test_scale_guard OK')
