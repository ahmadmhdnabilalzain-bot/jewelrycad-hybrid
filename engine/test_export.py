"""Run: uv run python engine/test_export.py (offline; synthetic ring + 3 round stones)"""
import sys
import tempfile
from collections import Counter
from pathlib import Path

import numpy as np
import rhino3dm
import trimesh

sys.path.insert(0, str(Path(__file__).parent))
from export import DENSITY, Stone, deliver, gem_mesh, ring_sizes


class FakeBrep:
    """Stand-in for a CadQuery Shape: tessellate() + exportStep(), so the B-Rep path runs without CadQuery."""
    def __init__(self, mesh):
        self.m = mesh

    def tessellate(self, tol, ang):
        return [tuple(v) for v in self.m.vertices], [tuple(f) for f in self.m.faces]

    def exportStep(self, path):
        Path(path).write_text('ISO-10303-21;\n')


# US 7 band (ID 17.32), 2.8 W x 1.7 T, finger axis Y, with a 9 x 2.8 x 1.2 bar on top (+Z)
r_in = 17.32 / 2
band = trimesh.creation.annulus(r_min=r_in, r_max=r_in + 1.7, height=2.8, sections=256)
band.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
bar = trimesh.creation.box([9.0, 2.8, 1.2])
bar.apply_translation([0, 0, r_in + 1.5])
ring = trimesh.boolean.union([band, bar], engine='manifold')
assert ring.is_watertight

stones = [Stone('round', (1.5,), (x, 0, r_in + 2.1 + 0.03), (0, 0, 1), 'bead') for x in (-1.9, 0, 1.9)]
loop = trimesh.creation.torus(0.8, 0.25)
loop.apply_translation([0, 0, -r_in - 2.5])
meta = {'design': 'synthetic bar ring', 'metal': 'gold_14k_yellow', 'ring_size_us': 7}

with tempfile.TemporaryDirectory() as d:
    out = deliver(d, ring, stones, meta, findings=[('jump ring 1.6', loop)],
                  brep_parts=[('bar', FakeBrep(bar))])

    # STL
    stl = trimesh.load(out['stl'])
    assert stl.is_watertight and abs(stl.volume - ring.volume) < 1e-3 * ring.volume

    # 3DM read back
    f = rhino3dm.File3dm.Read(str(out['3dm']))
    assert f.Settings.ModelUnitSystem == rhino3dm.UnitSystem.Millimeters
    names = {lay.Index: lay.FullPath for lay in f.Layers}
    assert {'Metal', 'Stones', 'Findings', 'Reference', 'Metal::Exact parts'} <= set(names.values()), names
    count = Counter(names[o.Attributes.LayerIndex] for o in f.Objects)
    assert count == {'Metal': 1, 'Stones': 3, 'Findings': 1, 'Metal::Exact parts': 1}, count
    metal = next(o for o in f.Objects if names[o.Attributes.LayerIndex] == 'Metal')
    assert isinstance(metal.Geometry, rhino3dm.Mesh) and metal.Geometry.Faces.Count == len(ring.faces)
    assert metal.Attributes.GetUserString('ring_size_us') == '7.0'
    w14 = float(metal.Attributes.GetUserString('weight_g_gold_14k_yellow'))
    assert abs(w14 - ring.volume * DENSITY['gold_14k_yellow'] / 1000) < 0.01, w14
    gems = [o for o in f.Objects if names[o.Attributes.LayerIndex] == 'Stones']
    assert all(isinstance(o.Geometry, rhino3dm.Brep) and o.Geometry.IsSolid for o in gems)
    assert {o.Attributes.Name for o in gems} == {'round 1.50 mm'}
    assert gems[0].Attributes.GetUserString('setting') == 'bead'
    assert dict(f.Strings[i] for i in range(len(f.Strings)))['units'] == 'mm'
    assert Path(d, f'{Path(out["3dm"]).stem}_bar.step').exists()

    # PDF: exists, one page, non-empty
    pdf = Path(out['pdf']).read_bytes()
    assert pdf.startswith(b'%PDF') and len(pdf) > 20_000 and pdf.count(b'/Type /Page\n') + pdf.count(
        b'/Type /Page ') == 1, len(pdf)
    assert len(out['previews']) == 4 and all(Path(p).stat().st_size > 2000 for p in out['previews'])

# gem solid sanity: 1.5 mm round ≈ 0.013 ct, closed; fancy shapes are closed meshes
g = gem_mesh(stones[0])
ct = g.volume * 3.52 / 1000 / 0.2
assert g.is_watertight and 0.010 < ct < 0.016, ct
for shape in ('oval', 'pear', 'marquise', 'princess', 'emerald', 'baguette', 'cushion'):
    m = gem_mesh(Stone(shape, (6, 4), (0, 0, 0), (0.3, 0.2, 1)))
    assert m.is_watertight and m.volume > 0 and abs(m.extents.max() - 6) < 0.6, (shape, m.extents)
assert abs(ring_sizes({'ring_size_us': 7})['inner_diameter_mm'] - 17.32) < 0.01
print('ok', count, f'{w14:.2f} g 14k', f'{ct:.4f} ct')
