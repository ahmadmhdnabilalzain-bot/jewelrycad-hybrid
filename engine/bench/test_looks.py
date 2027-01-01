"""bench/finish.py: colours, plated areas and fills, from the piece to the picture.  python engine/bench/test_looks.py"""
import sys
import tempfile
from dataclasses import replace
from pathlib import Path

import numpy as np
import trimesh
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import export  # noqa: E402
import seats  # noqa: E402
from bench import camera, finish, look  # noqa: E402
from bench.checklist import Order  # noqa: E402
from bench.piece import Piece  # noqa: E402
from jeweller import factory, handover  # noqa: E402


def box(size, at) -> trimesh.Trimesh:
    return trimesh.creation.box(size).apply_translation(at)


def plaque() -> Piece:
    """12 x 8 x 2 mm: a cell with red enamel left, bare gold in the middle, a rhodium field with an emerald right."""
    solid = seats.trimesh_to_manifold(box((12, 8, 2), (0, 0, 0)))
    metal = seats.manifold_to_trimesh(solid - seats.trimesh_to_manifold(box((3, 6, 1), (-4, 0, 1))))
    return Piece(metal, [export.Stone('round', (3.0,), (4, 0, 1.2), material='emerald')], Order('pendant'),
                 camera.facing((240, 160), .05, (120, 80)), [], fills=(('enamel_red', box((2.98, 5.98, .5), (-4, 0, .75))),),
                 plated=(('rhodium', box((4, 9, 3), (4.1, 0, 0))),))


def raises(word, f, *a) -> None:
    try:
        f(*a)
    except ValueError as e:
        assert word in str(e), e
    else:
        raise AssertionError(f'{word!r} was expected')


def test_every_colour_of_the_trade_has_a_look():
    assert finish.material('rhodium') == finish.material('white') and finish.material('Black Onyx')['Base Color'][0] < .01
    assert 'Transmission Weight' in finish.material('emerald') and finish.material('cz')['Base Color'][:3] == (1, 1, 1)
    assert finish.material('emerald_cz')['IOR'] == 2.17 and finish.material('emerald_cz')['Base Color'][0] < .2
    raises('no enamel', finish.material, 'enamel_plaid')
    raises('no render material', finish.material, 'kryptonite')


def test_enamel_runs_from_pale_to_dark_and_old_gold_is_brown():
    def light(name):
        return sum(finish.material(name)['Base Color'][:3])
    blues = [light(f'enamel_{n}') for n in ('ice_blue', 'sky_blue', 'cornflower', 'denim_blue', 'navy', 'midnight')]
    assert blues == sorted(blues, reverse=True)
    assert light('enamel_moss_green') > light('enamel_forest_green')
    red, green, blue = finish.material('antiqued')['Base Color'][:3]
    assert red > green > blue and finish.material('antiqued')['Roughness'] > finish.POLISHED and 'patina' in finish.AFTER['antiqued']
    assert finish.material('satin_yellow')['Base Color'] == finish.material('yellow')['Base Color']
    assert finish.material('satin_yellow')['Roughness'] > finish.POLISHED and 'satin' in finish.AFTER['satin_yellow']


def test_clear_enamel_shows_the_gold_under_it():
    import render
    from bench import shown_loss
    for colour in finish.CLEAR_ENAMEL:
        name = f'enamel_{colour}'
        look, own = finish.material(name), render.inlay_config(name)
        assert look['Transmission Weight'] == 1 and own['type'] == 'gem' and not shown_loss._opaque(name)
        back = np.array(own['absorb']) ** finish.CLEAR_WAY_MM                # both renderers give the same colour
        assert np.allclose(back, look['Base Color'][:3])
    assert 'Transmission Weight' not in finish.material('enamel_green') and shown_loss._opaque('enamel_green')


def test_a_plated_area_is_cut_out_exactly():
    p = plaque()
    plain, plated = finish.areas(p.metal, p.plated)
    assert [n for n, _ in plated] == ['rhodium'] and np.isclose(plain.volume + plated[0][1].volume, p.metal.volume)
    assert finish.areas(p.metal, ())[0] is p.metal
    raises('holds no metal', finish.areas, p.metal, [('rhodium', box((1, 1, 1), (40, 0, 0)))])
    raises('no plating', finish.areas, p.metal, [('chrome', box((1, 1, 1), (0, 0, 0)))])


def test_oxidised_is_soft_black_and_not_a_plate():
    black = finish.material('oxidised')
    assert max(black['Base Color'][:3]) < .05 and black['Metallic'] == 1 and black['Roughness'] > .3
    assert finish.material('black_rhodium')['Roughness'] == finish.material('yellow')['Roughness'] < .1
    said = '\n'.join(factory._after_casting(replace(plaque(), plated=(('oxidised', box((4, 9, 3), (4.1, 0, 0))),))))
    assert 'oxidised: blackened in the recesses' in said and 'oxidised plate' not in said, said


def test_a_low_light_shows_the_depth():
    """A block 1 mm high under a light 30 degrees over the plate: its shadow is 1.7 mm wide, on the far side only."""
    solid = seats.trimesh_to_manifold(box((12, 8, 2), (0, 0, 0))) + seats.trimesh_to_manifold(box((2, 6, 2), (0, 0, 1)))
    with tempfile.TemporaryDirectory() as d:
        views = look.raking(seats.manifold_to_trimesh(solid), camera.facing((240, 160), .05, (120, 80)), d, clock=9, above_deg=30,
                            views=('photo',), size=240)
        im = np.asarray(Image.open(views['photo']).convert('L'), float)[80]
    lit = np.median(im[30:90])
    shadow = (im[142:215] < .8 * lit).sum() * .05
    assert abs(shadow - 1 / np.tan(np.radians(30))) < .2 and im[20:95].min() > .8 * lit, (shadow, lit)


def test_enamel_needs_a_cell():
    p = plaque()
    assert finish.fill_problems(p.metal, p.fills) == []
    assert 'cut its cell' in finish.fill_problems(p.metal, [('enamel_red', box((2, 2, 1), (0, 0, .5)))])[0]
    assert 'touches no metal' in finish.fill_problems(p.metal, [('onyx', box((1, 1, 1), (0, 0, 5)))])[0]


def test_a_pearl_on_a_bought_pin_is_held():
    p = plaque()
    pearl = seats.manifold_to_trimesh(seats.trimesh_to_manifold(trimesh.creation.icosphere(3, 2.0))
                                      - seats.trimesh_to_manifold(box((1.0, 1.0, 6), (0, 0, 0)))).apply_translation((0, 0, 8))
    pin = box((0.8, 0.8, 9), (0, 0, 5))                       # from the plaque up through the drill hole
    assert 'touches no metal' in finish.fill_problems(p.metal, [('pearl', pearl)])[0]
    assert finish.fill_problems(p.metal, [('pearl', pearl)], findings=[('pin', pin)]) == []
    far = pin.copy().apply_translation((5, 0, 0))
    assert 'touches no' in finish.fill_problems(p.metal, [('pearl', pearl)], findings=[('pin', far)])[0]
    sunk = [('enamel_red', box((2, 2, 1), (0, 0, .5)))]
    assert 'cut its cell' in finish.fill_problems(p.metal, sunk, findings=[('pin', pin)])[0]


def test_only_a_held_bought_part_holds_a_pearl():
    p = plaque()
    pearl = seats.manifold_to_trimesh(seats.trimesh_to_manifold(trimesh.creation.icosphere(3, 2.0))).apply_translation((0, 0, 14))
    wire = box((0.8, 0.8, 5), (0, 0, 3))                      # from the plaque up
    hook = box((0.8, 0.8, 7), (0, 0, 9))                      # on the wire, up into the pearl: a chain of two
    fills = [('pearl', pearl)]
    assert finish.fill_problems(p.metal, fills, findings=[('hook', hook), ('wire', wire)]) == []
    said = finish.fill_problems(p.metal, fills, findings=[('hook', hook)])[0]      # the hook alone floats
    assert 'touches no' in said and 'float themselves: hook' in said, said


def test_the_picture_shows_the_colours():
    p = plaque()
    with tempfile.TemporaryDirectory() as d:
        photo = Path(d) / 'photo.png'
        Image.new('RGBA', (240, 160), 'white').save(photo)
        views = look.beside_photo(photo, p, d, views=('photo',), size=240)[1]
        im = np.asarray(Image.open(views['photo']).convert('RGB').resize((240, 160)), float)
    enamel, gold, rhodium, stone = (im[y - 4:y + 4, x - 4:x + 4].mean((0, 1)) for x, y in ((40, 80), (120, 80), (200, 20), (200, 80)))
    assert enamel[0] > 1.5 * enamel[2], enamel
    assert gold[0] > 1.3 * gold[2] and abs(rhodium[0] - rhodium[2]) < .1 * rhodium[0], (gold, rhodium)
    assert stone[1] > 1.15 * stone[0], stone


def test_a_painted_mesh_keeps_its_own_colours():
    """Red left, blue right, running into each other: the picture shows it, with a plain metal beside it."""
    p, plate = plaque(), box((12, 8, 1), (0, 0, 2)).subdivide_to_size(.5)
    k = np.clip(plate.vertices[:, 0] / 12 + .5, 0, 1)[:, None]
    plate.visual.vertex_colors = np.c_[(1 - k) * (200, 30, 30) + k * (30, 30, 200), np.full(len(k), 255)].astype(np.uint8)
    with tempfile.TemporaryDirectory() as d:
        views = look.render(p.metal, [], p.camera, d, views=('photo',), size=240, extras=[('enamel_painted', plate)])
        im = np.asarray(Image.open(views['photo']).convert('RGB').resize((240, 160)), float)
    left, middle, right = (im[76:84, x - 4:x + 4].mean((0, 1)) for x in (20, 120, 220))
    assert left[0] > 2 * left[2] and right[2] > 2 * right[0], (left, right)
    assert left[0] > middle[0] > right[0] and left[2] < middle[2] < right[2], (left, middle, right)


def test_the_photo_tells_its_room():
    """Bright metal all over: a light tent. Black reflections or a dark stone over a good part of it: a studio."""
    im = np.zeros((200, 300, 4), np.uint8)
    im[60:140, 80:220] = (205, 200, 195, 255)
    im[90:110, 100:200] = (150, 146, 140, 255)
    bright = Image.fromarray(im)
    im = im.copy()
    im[70:130, 90:120] = (30, 28, 26, 255)
    assert (look.photo_room(bright), look.photo_room(Image.fromarray(im))) == ('tent', 'studio')
    assert look.photo_room(bright.convert('RGB')) == 'studio', 'not cut out: it cannot tell'


def test_the_factory_reads_what_comes_after_casting():
    said = '\n'.join(factory._after_casting(plaque()))
    assert 'enamel red: 1 area(s), 2' in said and 'rhodium plate' in said, said


def test_colours_survive_the_sandbox():
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        (d / 'build.py').write_text(f'import sys\nsys.path.insert(0, {str(Path(__file__).parent)!r})\nimport test_looks\n'
                                    'def build(photo):\n    return test_looks.plaque()\n')
        handover.pack(d / 'build.py', d / 'photo.png', d)
        cam = plaque().camera                 # stands in for the photo, which this test does not have
        back = handover.unpack(d, (cam.width, cam.height))
    assert back.stones[0].material == 'emerald' and back.fills[0][0] == 'enamel_red' and back.plated[0][0] == 'rhodium'
    assert np.isclose(back.fills[0][1].volume, plaque().fills[0][1].volume)


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
