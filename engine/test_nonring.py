"""Run: uv run python engine/test_nonring.py (offline, synthetic whole-photo scenes like Tripo makes them: a pendant
on its chain, an earring pair with ear wires, a bracelet loop, a cuff, and the builders on them; the non-ring customer
jobs end to end are engine/test_nonring_job_*.py)."""
import math
import sys
from pathlib import Path
from types import SimpleNamespace as NS

import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).parent))
import nonring as N  # noqa: E402
from nonring_scenes import (chain_scene, cuff_scene, grid, loop_scene, pair_scene, repaired,  # noqa: E402
                           spec)

# 1. chain stripped: the kept part is the disc (+ its short bail stub), not the chain
m = chain_scene()
g = grid(m)
mask, rep = N.strip_thin(g.occ)
assert rep['stripped'], rep
ext = np.ptp(g.points(mask), axis=0)
assert ext[0] < 16 and ext[1] < 16, ext  # the 12 mm disc, not the 80 mm chain
cp = N.cast_part(m, spec('necklace', 'pendant.drop', ['chain.cable']), grid=g)
assert cp.report['chain']['stripped'] and cp.hull is not None
e = np.asarray(cp.mesh.extents)
assert abs(max(e) - 30.0) < 2.0 or max(e) <= 30.0 * 1.1, e  # scaled to the necklace class size (30 mm)
hull_ext = np.ptp(np.asarray(cp.hull.to_mesh().vert_properties)[:, :3], axis=0)
assert hull_ext.max() <= 31.5, hull_ext
assert np.ptp(np.asarray(cp.hull.to_mesh().vert_properties)[:, 2]) < hull_ext[:2].min()  # face XY: thin in Z
man, trep = N.trim(repaired(cp), cp.hull)
assert trep['bodies_kept'] >= 1 and man.volume() > 0
# solid, not a shell: the crop cuts the chain wire open, and an unsealed cut let the remesh fill leak (run 1 of the
# non-ring-jobs workflow delivered 0.01-0.13 g pieces: H5 kept 3.2 mm3 of a 29 mm butterfly)
s3 = cp.report['size']['scale_mm_per_unit'] ** 3
assert man.volume() > 0.9 * math.pi * 6.0 ** 2 * 2.0 * s3, (man.volume(), math.pi * 72 * s3)
assert len(man.decompose()) == 1, len(man.decompose())
print('chain', rep, cp.report['size'])

# 1b. the box caps survive the repair's debris pass (open scraps under 1 mm2 are dropped; one quad per cell was,
# and the fill leaked through the cut chain: H5 came back a 3.4 mm3 shell), and a repair that leaks is refused
import repair as R  # noqa: E402
assert cp.report['caps']['sheets'] >= 1, cp.report['caps']
_, drep = R.drop_debris(R.weld(cp.mesh)[0])
assert drep['dropped_open_scraps'] == 0, drep
shell = trimesh.creation.icosphere(subdivisions=3, radius=5.0)
shell.update_faces(shell.triangles_center[:, 2] < 4.0)  # a sphere with its cap open: the fill leaks
try:
    N.repair_part(N.CastPart(shell, None, np.eye(4), {}, 4 / 3 * math.pi * 125), floor=False)
    raise AssertionError('a leaked shell came back as a part')
except RuntimeError as e:
    assert 'lost the piece' in str(e), e
_, rr = N.repair_part(N.CastPart(trimesh.creation.icosphere(subdivisions=3, radius=5.0), None, np.eye(4), {},
                                 4 / 3 * math.pi * 125), floor=False)
assert rr['solid'], rr['volume_mm3']

# 2. a pendant whose reading has no chain is kept whole
cp2 = N.cast_part(m, spec('pendant', 'pendant.charm', ['bail.fixed']), grid=g)
assert cp2.hull is None and 'chain' not in cp2.report

# 3. earring pair: one earring kept, its ear wire stripped, face → XY (Tripo's YZ face turned)
p = pair_scene()
gp = grid(p)
one, prep = N.one_of_pair(gp.occ)
assert prep['pair'] and prep['open_vox'] == 0, prep
assert abs(one.sum() / gp.occ.sum() - 0.5) < 0.05
wire, wrep = N.strip_wire(one)
assert wrep['stripped'], wrep
cpe = N.cast_part(p, spec('earring', 'earring.drop', ['finding.french_hook']), grid=gp)
pts = gp.points(wire)
assert np.ptp(pts[:, 1]) < 15.5, np.ptp(pts[:, 1])  # the 12 mm drop without the 14 mm wire
he = np.ptp(np.asarray(cpe.hull.to_mesh().vert_properties)[:, :3], axis=0)
assert he[2] < he[0] and he[2] < he[1], he  # the drop's face is now XY
assert he.max() <= 25.0 * 1.15, he
print('pair', prep, wrep, cpe.report['size'])

# 4. a bracelet loop: scaled so the centreline is the ordered length, axis → Y
lp = loop_scene()
gl = grid(lp, 200)
cpl = N.cast_part(lp, spec('bracelet', 'bracelet.link'), rec=NS(construction={'length': NS(value=180.0)}), grid=gl)
assert cpl.hull is None
r = N.loop_radii(np.asarray(cpl.mesh.vertices), np.array([0, 1.0, 0]))
assert abs(2 * math.pi * r['mid'] - 180.0) / 180.0 < 0.03, r
assert np.ptp(np.asarray(cpl.mesh.vertices)[:, 1]) < 0.2 * cpl.mesh.extents.max()  # the arm axis is Y
print('loop', cpl.report['size'])

# 5. a cuff (gap at one side): the inner perimeter = the medium oval's (bracelet.oval_for_wrist)
import bracelet as B  # noqa: E402
cuff = cuff_scene()
gc = grid(cuff, 200)
cpc = N.cast_part(cuff, spec('bracelet', 'bracelet.cuff'), grid=gc)
a, b = B.oval_for_wrist()
rc = N.loop_radii(np.asarray(cpc.mesh.vertices), np.array([0, 1.0, 0]))
assert abs(2 * math.pi * rc['inner'] - B.ellipse_perimeter(a / 2, b / 2)) / 175 < 0.04, rc
assert rc['bins_with_metal'] < rc['bins']  # the gap is skipped, not read as a small radius
print('cuff', cpc.report['size'])

# 6. findings choices from the reading
assert N.earring_finding(spec('earring', 'earring.drop', ['finding.french_hook'])) == 'french_hook'
assert N.earring_finding(spec('earring', 'earring.chandelier', ['finding.omega'])) == 'post'
assert N.earring_finding(spec('earring', 'earring.stud')) == 'post'
assert N.earring_finding(spec('earring', 'earring.drop')) == 'drop_eye'
assert N.pendant_bail(spec('pendant', 'pendant.charm', ['bail.fixed'])) == 'none'
assert N.pendant_bail(spec('pendant', 'pendant.charm', ['bail.v_rabbit_ear'])) == 'rabbit_ear'
assert N.pendant_bail(spec('necklace', 'pendant.drop', ['chain.cable'])) == 'drop_eye'
assert N.is_line_bracelet(spec('bracelet', 'bracelet.tennis')) and not N.is_line_bracelet(spec('bracelet', 'bracelet.cuff'))

# 7. builders: an earring pair (2 bodies, bought hooks x2), a pendant with its eye, a tennis bracelet of links
man, _ = N.trim(repaired(cpe), cpe.hull)
metal, bought, brep, skin = N.build(man, spec('earring', 'earring.drop', ['finding.french_hook']), 18)
assert len(metal.decompose()) >= 2 and brep['pair'] in ('mirror', 'copy'), brep
assert abs(skin.volume() - 2 * man.volume()) < 0.01 * man.volume()  # the AI form of both earrings: both are finished
assert np.allclose(np.asarray(skin.bounding_box())[[0, 3]], np.asarray(metal.bounding_box())[[0, 3]], atol=0.5)
assert any('ear wire' in b['item'].lower() and b['qty'] == 2 for b in bought), bought
pm, _ = N.trim(repaired(cp), cp.hull)
metal_p, bought_p, prep_, _ = N.build(pm, spec('necklace', 'pendant.drop', ['chain.cable']), 22)
assert metal_p.volume() > pm.volume() and any('chain' in b['item'] for b in bought_p)
metal_l, _, lrep = N.line_bracelet(spec('bracelet', 'bracelet.tennis', stones=[('station', 'princess', 28, 5.0)]),
                                   NS(construction={'length': NS(value=165.0)}), 18)
assert lrep['links'] == 28 and abs(lrep['length_mm'] - 165) < 5.4, lrep  # GLBR-0031: 28 links for 165 mm
print('builders ok', brep['pair'], prep_['bail'], lrep['links'])


print('test_nonring: all checks passed')
