"""The pictures show what is laid into the cells: enamel, lacquer, onyx (RJ-02). Both ways a job is drawn: the older
pipeline (job.py check and catalogue renders) and a handed-over folder of the agent (handed_over.render).

The piece is a ring whose top plate holds one red enamel cell. The renders need Blender and are skipped without it.

    PYTHONPATH=engine uv run python engine/test_render_inlays.py
"""
import json
import os
import pickle
import sys
import tempfile
from pathlib import Path

import numpy as np
import trimesh
from PIL import Image

sys.path.insert(0, str(Path(__file__).parent))
import export  # noqa: E402
import handed_over as H  # noqa: E402
import job as J  # noqa: E402
import render as R  # noqa: E402
import render_schedule as RS  # noqa: E402
import seats  # noqa: E402

RED_SHARE = 0.005  # of the frame: the 6 x 2 mm cell seen from above is far more; gold has no such pixel


def box(size, centre) -> trimesh.Trimesh:
    m = trimesh.creation.box(size)
    m.apply_translation(centre)
    return m


def piece() -> tuple[trimesh.Trimesh, list]:
    """(metal with the cell cut, fills as export takes them)."""
    band = trimesh.creation.annulus(r_min=8.66, r_max=10.36, height=2.8, sections=128)
    band.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
    plate, cell = box([9.0, 5.0, 2.0], (0, 0, 10.8)), box([6.0, 2.0, 0.5], (0, 0, 11.55))
    metal = seats.trimesh_to_manifold(band) + seats.trimesh_to_manifold(plate) - seats.trimesh_to_manifold(cell)
    fill = box([6.0, 2.0, 0.5], (0, 0, 11.55))
    info = {'material': 'enamel', 'colour': 'red', 'area_mm2': 12.0, 'volume_mm3': 6.0, 'depth': 0.5, 'wall': 1.5}
    return seats.manifold_to_trimesh(metal), [('enamel cell 1', fill, info)]


def red_share(png) -> float:
    r, g, b = np.moveaxis(np.asarray(Image.open(png).convert('RGB'), float) / 255, -1, 0)
    return float(((r > 0.25) & (g < 0.45 * r) & (b < 0.45 * r)).mean())


def test_an_inlay_has_the_colour_of_its_material():
    assert R.inlay_key({'material': 'enamel', 'colour': 'red'}) == 'enamel_red'
    assert R.inlay_key({'material': 'lacquer', 'colour': 'black'}) == 'enamel_black'
    assert R.inlay_key({'material': 'enamel_turquoise'}) == 'enamel_turquoise'      # a bench fill names its colour
    assert R.inlay_key({'material': 'onyx', 'colour': 'black'}) == 'onyx'
    for bad in ({'material': 'enamel'}, {'material': 'enamel', 'colour': 'mauve'}, {'material': 'glitter'}):
        try:
            R.inlay_key(bad)
        except ValueError:
            continue
        raise AssertionError(f'drawn without a known colour: {bad}')


def test_the_3dm_gives_back_its_inlays():
    metal, fills = piece()
    with tempfile.TemporaryDirectory() as d:
        export.export_3dm(metal, [], [], {}, Path(d) / 'a.3dm', inlays=fills)
        got = R.inlays_from_3dm(Path(d) / 'a.3dm')
    assert [(n, i['material'], i['colour']) for n, _, i in got] == [('enamel cell 1', 'enamel', 'red')], got
    assert np.allclose(got[0][1].bounds, fills[0][1].bounds, atol=1e-3)


def test_the_inlays_stay_with_a_deferred_render():
    """job.step_defer_render keeps the inputs; engine/render_schedule.py on another runner must draw the same piece."""
    metal, fills = piece()
    with tempfile.TemporaryDirectory() as d:
        try:
            J.step_defer_render(metal, [], Path(d), 'yellow', '18k', None, fills)
        except J.Skip:
            pass
        got = RS.piece_of_job(d)
        assert [k for k, _ in got.inlays] == ['enamel_red'], got.inlays
        bare = R.job_piece(metal, [], metal='yellow', karat='18k', invent_stones=False)
        assert got.digest() != bare.digest(), 'a picture without the enamel would be taken for this one'


def blender_the_check_renders_show_the_enamel():
    metal, fills = piece()
    with tempfile.TemporaryDirectory() as d:
        J.step_check_render(metal, [], Path(d), 'yellow', '18k', {'conventional': True, 'kind': 'ring'}, fills)
        shown = red_share(Path(d) / 'renders/with_stones/top.png')
        cast = red_share(Path(d) / 'renders/metal_only/underside.png')
    assert shown > RED_SHARE and cast == 0, (shown, cast)


def blender_a_handed_over_folder_shows_the_enamel():
    metal, fills = piece()
    with tempfile.TemporaryDirectory() as d:
        job = Path(d)
        attempt = job / 'handover/try_1'
        (attempt / 'standard').mkdir(parents=True)
        files = {'stl': 'a.stl', '3dm': 'a.3dm', 'manifest': 'a_manifest.json'}
        metal.export(attempt / 'standard' / files['stl'])
        export.export_3dm(metal, [], [], {}, attempt / 'standard' / files['3dm'], inlays=fills)
        (attempt / 'standard' / files['manifest']).write_text(json.dumps(
            {'stone_placements': [], 'inlays': export.inlay_table(fills)}))
        (job / 'result.json').write_text(json.dumps({'status': 'delivered', 'folder': 'try_1'}))
        (attempt / 'handover.json').write_text(json.dumps({'accepted': True, 'files': files}))
        (job / 'order.json').write_text(json.dumps({'kind': 'ring', 'karat': '18k', 'colour': 'yellow'}))
        kept = dict(R.PRESETS)
        for name in ('final', 'catalogue'):   # the two sizes a handed-over set is drawn at
            R.PRESETS[name] = {**R.PRESETS['preview'], 'size': 384, 'samples': 16}
        try:
            out = H.render(job)
        finally:
            R.PRESETS.update(kept)
        shown = red_share(out / 'with_stones/top.png')
        cast = red_share(out / 'metal_only/top.png')
    assert shown > RED_SHARE and cast == 0, (shown, cast)


if __name__ == '__main__':
    here = dict(globals())
    for name, test in here.items():
        if name.startswith('test_'):
            test()
            print('ok', name)
    if R.find_blender() is None:
        assert not os.environ.get('REQUIRE_BLENDER'), 'CI installs Blender for this test, and it was not found'
        print('Blender not available: 2 renders skipped (run render/setup.sh to enable)')
    else:
        for name, test in here.items():
            if name.startswith('blender_'):
                test()
                print('ok', name)
    print('test_render_inlays: OK')
