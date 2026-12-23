"""Run: uv run python engine/test_printers.py (offline; synthetic meshes)"""
import csv
import hashlib
import json
import sys
import tempfile
from pathlib import Path

import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).parent))
import printers as P
from export import Stone, deliver, light_mesh

ROOT = Path(__file__).resolve().parent.parent

# 1. every profile is complete and cites rows that exist in printers.csv
rows = {r['id'] for r in csv.DictReader(open(ROOT / 'knowledge/expert/gold_production/printers.csv', encoding='utf-8'))}
want = {'generic_dlp_50um', 'asiga_max_x27', 'asiga_pro4k', 'formlabs_form4', 'formlabs_form3', 'dws_029mkiii_hr',
        'phrozen_mini8k', 'solidscape_s300', 'mjp_2500w'}
assert want <= set(P.PROFILES), want - set(P.PROFILES)
assert P.DEFAULT_PRINTER == 'generic_dlp_50um'
for name, p in P.PROFILES.items():
    assert {'label', 'xy_um', 'layer_um', 'formats', 'max_upload_mb', 'rows'} <= set(p), name
    assert 1 <= p['xy_um'] <= 100 and 1 <= p['layer_um'] <= 100 and p['max_upload_mb'] > 0, name
    assert 'STL' in p['formats'], name
    assert set(p['rows']) <= rows, (name, set(p['rows']) - rows)
try:
    P.profile('no_such_printer')
    raise AssertionError('unknown printer accepted')
except ValueError:
    pass

# 2. pixel check: 0.05 mm under 2 x 65 µm warns on the Asiga PRO 4K, not on the 20 µm DWS laser
c = P.pixel_check(0.05, 'asiga_pro4k')
assert not c['ok'] and 'may not print' in c['warning'] and c['needs_xy_um'] == 25.0, c
c = P.pixel_check(0.05, 'dws_029mkiii_hr')
assert c['ok'] and c['warning'] is None, c
assert P.profile('dws_xfab')['name'] == 'dws_029mkiii_hr'     # an older record's name for the same machine
c = P.pixel_check(0.05)
assert c['ok'] and c['printer'] is None and c['needs_xy_um'] == 25.0, c
assert 'XY <= 25 µm' in P.pixel_note(c)
assert P.pixel_check(0.25, 'formlabs_form3')['ok']  # 250 µm filigree vs 2 x 85 µm: fine
assert not P.pixel_check(0.16, 'formlabs_form3')['ok']
print('pixel check ok')

# 3. light_mesh (an analysis copy, never delivered): <= 100k faces and still watertight, from a 327k-face mesh
big = trimesh.creation.icosphere(subdivisions=7, radius=10.0)
assert len(big.faces) > 300_000
light = light_mesh(big)
assert len(light.faces) <= 100_000 and light.is_watertight, (len(light.faces), light.is_watertight)
assert abs(light.volume / big.volume - 1) < 0.01
print(f'light analysis copy ok: {len(big.faces):,} -> {len(light.faces):,} faces, watertight')

# 4. mesh -> STEP / IGES: a closed, valid solid with the mesh volume
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps
from OCP.STEPControl import STEPControl_Reader

r_in = 17.32 / 2
band = trimesh.creation.annulus(r_min=r_in, r_max=r_in + 1.7, height=2.8, sections=128)
band.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
solid = P.mesh_to_solid(band)
props = GProp_GProps()
BRepGProp.VolumeProperties_s(solid, props)
assert BRepCheck_Analyzer(solid).IsValid() and abs(props.Mass() / band.volume - 1) < 1e-6, props.Mass()
assert P.extra_formats({'extra_formats': ['STP', 'iges', 'step']}) == ['step', 'iges']
assert P.extra_formats({}) == []

with tempfile.TemporaryDirectory() as d:
    d = Path(d)
    stones = [Stone('round', (1.5,), (0, 0, r_in + 1.7 + 0.5))]
    base = {'design': 'band', 'ring_size_us': 7, 'min_wall_mm': 1.7}

    # 5. no printer: no printer key, no extra files; a printer never changes the cast files
    a = deliver(d / 'default', band, stones, dict(base))
    b = deliver(d / 'asiga', band, stones, {**base, 'printer': 'asiga_pro4k', 'min_feature_mm': 0.05,
                                             'extra_formats': ['step', 'iges']})
    sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
    assert sha(a['stl']) == sha(b['stl']) and 'stl_light' not in a and 'stl_light' not in b
    ma = json.loads(Path(a['manifest']).read_text())
    mb = json.loads(Path(b['manifest']).read_text())
    assert 'printer' not in ma and 'step' not in a and 'iges' not in a and set(ma['files']) == {
        'stl', '3dm', 'pdf', 'previews', 'detail_crops'}, ma['files']
    pc = mb['printer']['pixel_check']
    assert mb['printer']['profile'] == 'asiga_pro4k' and not pc['ok'] and pc['feature_mm'] == 0.05, mb['printer']
    assert mb['printer']['over_upload_limit'] is False and mb['files']['step'].endswith('_mm.step')

    # STEP reads back as one solid with the band volume (true size, mm)
    rd = STEPControl_Reader()
    assert rd.ReadFile(str(b['step'])) == 1 and rd.TransferRoots() >= 1
    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(rd.OneShape(), props)
    assert abs(props.Mass() / band.volume - 1) < 1e-4, (props.Mass(), band.volume)
    assert Path(b['iges']).read_text(errors='ignore').count('MM') >= 1 and Path(b['iges']).stat().st_size > 10_000
    try:
        deliver(d / 'bad', band, stones, {**base, 'printer': 'nope'})
        raise AssertionError('unknown printer accepted by deliver')
    except ValueError:
        pass
    assert not (d / 'bad').exists()
print('export integration ok: default unchanged, printer adds manifest + warning only, STEP/IGES on request')
print('ALL PRINTER CHECKS PASS')
