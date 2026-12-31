import json
import sys
import tempfile
from pathlib import Path

import numpy as np
import yaml
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bench import start  # noqa: E402

ID, PX_MM = 17.2, 25.0
C = np.array([400.0, 400.0])                                    # the photo point over the finger's axis


def star():
    a = np.linspace(0, 2 * np.pi, 11)[:-1] - np.pi / 2
    r = np.where(np.arange(10) % 2, 62, 140)
    return (C + np.stack([r * np.cos(a), r * np.sin(a)], 1)).round().tolist()


def wave(sign):
    x = np.linspace(-180, 180, 13)
    return np.stack([C[0] + x, C[1] + sign * 55 * np.sin(x / 180 * np.pi)], 1).round().tolist()


def swirl():
    t = np.linspace(0, 2.6 * np.pi, 40)
    r = 25 + 12 * t
    return (C + np.stack([r * np.cos(t), r * np.sin(t)], 1)).round().tolist()


def job(tmp: Path, elements, drawn) -> Path:
    im = Image.new('RGB', (800, 800), 'white')
    d = ImageDraw.Draw(im)
    for points, width, closed in drawn:
        p = [tuple(q) for q in points]
        d.line(p + p[:2] if closed else p, fill=(190, 150, 70), width=width, joint='curve')
        for q in p:
            d.ellipse((q[0] - width / 2, q[1] - width / 2, q[0] + width / 2, q[1] + width / 2), fill=(190, 150, 70))
    im.save(tmp / 'photo.png')
    (tmp / 'order.json').write_text(json.dumps({'kind': 'ring', 'karat': '18k', 'inner_diameter_mm': ID}))
    (tmp / 'elements.yaml').write_text(yaml.safe_dump(
        {'camera': {'top': {'centre': C.tolist()}}, 'scale': {'from': [0, 0], 'to': [PX_MM, 0], 'mm': 1.0},
         'elements': elements}))
    return tmp


def built(folder: Path):
    space = {'__file__': str(folder / 'build.py'), '__name__': 'piece_build'}
    exec(compile((folder / 'build.py').read_text(), 'build.py', 'exec'), space)
    return space['build'](folder / 'photo.png').metal


def sound(metal):
    assert metal.is_watertight and len(metal.split(only_watertight=False)) == 1
    r = np.hypot(metal.vertices[:, 0], metal.vertices[:, 2])
    assert abs(r.min() - ID / 2) < .08, r.min() * 2
    return r


SHANK = {'name': 'shank', 'shape': 'shank', 'width_mm': 2.4, 'thick_mm': 1.3}


def test_a_star_top_and_two_crossing_waves_and_a_swirl_are_one_body_on_the_ordered_finger():
    cases = [([{'name': 'star', 'shape': 'curve', 'points': star(), 'width_px': 28, 'thick_mm': 1.2, 'closed': True,
                'smooth': False}, {**SHANK, 'gap_deg': 30}], [(star(), 28, True)]),
             ([{'name': n, 'shape': 'curve', 'points': wave(s), 'width_px': 36, 'thick_mm': 1.4}
               for n, s in (('over', 1), ('under', -1))] + [{**SHANK, 'gap_deg': 70}], [(wave(1), 36, False), (wave(-1), 36, False)]),
             ([{'name': 'swirl', 'shape': 'curve', 'points': swirl(), 'width_px': 30, 'thick_mm': 1.2},
               {**SHANK, 'gap_deg': 25}], [(swirl(), 30, False)])]
    for elements, drawn in cases:
        with tempfile.TemporaryDirectory() as tmp:
            folder = job(Path(tmp), elements, drawn)
            start.start(folder)
            metal = built(folder)
            r = sound(metal)
            assert r.max() < ID / 2 + 1.5, r.max()
            top = metal.vertices[metal.vertices[:, 2] > 0]                  # seen from the top, the curves are where marked
            for points, _, _ in drawn:
                for q in points:
                    at = (np.asarray(q) - C) / PX_MM * (1, -1)
                    assert np.hypot(*(top[:, :2] - at).T).min() < .8, (elements[0]['name'], q)
            text = (folder / 'start.md').read_text()
            assert 'back of the shank: not seen' in text, text


def test_the_shank_stops_where_its_ends_are_marked_so_the_tops_opening_stays_open():
    ends = [[305, 400], [495, 400]]
    with tempfile.TemporaryDirectory() as tmp:
        folder = job(Path(tmp), [{'name': 'star', 'shape': 'curve', 'points': star(), 'width_px': 28, 'thick_mm': 1.2,
                                  'closed': True, 'smooth': False}, {**SHANK, 'ends': ends}], [(star(), 28, True)])
        start.start(folder)
        metal = built(folder)
        sound(metal)
        middle = metal.vertices[(np.abs(metal.vertices[:, 0]) < 40 / PX_MM) & (np.abs(metal.vertices[:, 1]) < .5)
                                & (metal.vertices[:, 2] > 0)]
        assert not len(middle), middle[:3]                                      # nothing runs across the star's middle


def test_curves_that_do_not_hold_together_are_named_and_an_unknown_shape_is_refused_by_name():
    for elements, said in (([{'name': 'lone', 'shape': 'curve', 'points': [[300, 250], [500, 250]], 'width_px': 20},
                             {**SHANK, 'gap_deg': 120}], 'lone'),
                           ([{'name': 'knot', 'shape': 'knot', 'points': [[300, 250], [500, 250]]}], 'no draft for this shape: knot')):
        with tempfile.TemporaryDirectory() as tmp:
            folder = job(Path(tmp), elements, [([[300, 250], [500, 250]], 20, False)])
            try:
                start.start(folder)
            except ValueError as e:
                assert said in str(e), e
            else:
                raise AssertionError(said)


if __name__ == '__main__':
    for name, f in list(globals().items()):
        if name.startswith('test_'):
            f()
            print('ok', name)
