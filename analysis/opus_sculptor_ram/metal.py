"""The ram's metal step, prepared before the form is signed off: the skin handed over by `locks.finish`, solid and hollow, then the casting checks.
The hollow lies in the skull (horns, ears, loop and cobra stay solid) and drains by two holes no photo shows: nape and jaw.

    PYTHONPATH=../../engine:. ../../.venv/bin/python -P metal.py OUT [FIELD.npy [DETAIL.npy]]      # FIELD: a kept form.build(.1).f; DETAIL: detail.py's field of the same form
"""
import json
import sys
import time
from pathlib import Path

import numpy as np
import trimesh
from scipy import ndimage
from scipy.ndimage import gaussian_filter
from scipy.optimize import brentq

import castability
import detail
import final_check
import form
from bench import clay, hollow, locks

BLUR = .07                     # mm, the same last smoothing as `Clay.mesh`: the metal's skin is the skin the judges saw

WALL = 2.                      # mm. 1.5 left 4 to 8 masses that thin wall cannot feed, whatever the sprues; 2 none
ROOTS, TAPER = 3., 1.          # the room reaches (ROOTS - WALL / TAPER) mm past the bare skull at most, and closes gently: TAPER mm of depth for each mm outwards
# where loop, horns, cobra and ears meet the skull the wall is thinner inside, else lumps stay there that nothing feeds: middle, reach, mm less
THINNER = [((-.4, 3.3, -3.7), (3.2, 2.4, 4.6), .6), ((4.2, -1.3, -4.4), (2.2, 2.4, 2.8), .5), ((-4.8, -1.6, -3.), (2.2, 2.4, 2.8), .5), ((-4.6, 3.2, -1.1), (1.7, 1.8, 1.8), .5),
           ((-5.6, .3, 2.1), (2.2, 2., 2.), .4)]           # and behind the left brow, whose lump the eye's cut parts from the wall
DRAIN, WIDER = 2.2, .15        # mm at the room; the check asks for 2.0. The bore opens outwards, .15 mm of radius for each mm: 2.8 mm at the skin, so a turned plug wedges and cannot fall in
AWAY = 0, -.755, -.656         # towards the chest when the amulet hangs from its loop (agent/pieces/met547771): the jaw lies flat on it
# where the bore leaves the room, and which way out: low on the nape and under the jaw, 8 mm apart; on two necks 4.5 mm apart the core of 25 mm could tip.
# 11 mm apart the nape's plug showed from below and above (bench.shown_loss): higher up the nape turns out from behind the jaw. Here no ray of the
# photo, the front or the four sides meets either plug, only the chest's side does
DRAINS = (((-.45, -5.76, -2.04), AWAY), ((.5, -10.15, 4.58), AWAY))
PLAY = .02                     # mm all round between plug and bore as drawn: the taper closes it
GRIP = 6., 3.                  # mm long, mm across: what the turned plug is held by, sawn off after the seam
SLIT = .5                      # mm: no room lower than twice this, the investment would not wash out of it


def skin(field=None):
    c = form.block()
    if field is None:
        c = form.build()
    else:
        c.f = np.load(field)
    return clay.Clay(gaussian_filter(c.f, BLUR / c.step).astype(np.float32), c.lo, c.step)


def joined(a, b, soft=.5):
    """Two empty spaces as one, the gold's edge where they meet round: a sharp lip is a blade of .2 mm to the caster."""
    return np.maximum(a, b) + np.maximum(soft - np.abs(a - b), 0) ** 2 / (4 * soft)


def hollowed(solid, wall=WALL, roots=ROOTS, taper=TAPER):
    """The field (mm, + inside the room) of the room in the skull and its two drains, on the solid's grid; mm3 of the room."""
    skull = form.block()
    form.skull(skull)
    out = ndimage.distance_transform_edt(skull.f > 0).astype(np.float32) * skull.step
    deep = np.where(skull.f > 0, -out, hollow._depth(clay.Clay(skull.f, skull.lo, skull.step)))      # mm inside the bare skull, - outside it
    # the room does not end at the skull: it tapers on into the roots of horns, ears and loop, so that no thin wall meets a thick root
    depth = np.minimum(hollow._depth(solid), (deep + roots) * taper)
    g = solid.lo + np.stack(np.indices(depth.shape), -1) * solid.step
    wall = wall - np.max([mm * np.exp(-(((g - at) / reach) ** 2).sum(-1)) for at, reach, mm in THINNER], axis=0)
    room = ndimage.binary_opening(depth > wall, hollow._ball(round(SLIT / solid.step)))
    lab, n = ndimage.label(room)
    room = lab == 1 + np.argmax(np.bincount(lab.ravel())[1:])
    near = ndimage.binary_dilation(room, iterations=2)
    field = np.where(near, gaussian_filter(np.clip(depth - wall, -2, 2), 2), -2)       # its skin follows the depth, not the voxels
    for a, d in DRAINS:
        d = np.array(d) / np.linalg.norm(d)
        q = g - np.array(a, float)
        t = q @ d
        hole = DRAIN / 2 + WIDER * np.clip(t, 0, 3) - np.linalg.norm(q - np.maximum(t, 0)[..., None] * d, axis=-1)
        field = joined(field, hole)
    return field.astype(np.float32), room.sum() * solid.step ** 3


def turned(profile, place, way):
    """A turned body: (mm along `way`, radius) from end to end, each radius one number or one for each of the 96 places round."""
    way = np.array(way) / np.linalg.norm(way)
    u = np.cross(way, (1, 0, 0))
    u /= np.linalg.norm(u)
    a = np.arange(96) * np.pi / 48
    round_ = np.cos(a)[:, None] * u + np.sin(a)[:, None] * np.cross(way, u)
    rings = [np.array(place) + np.broadcast_to(t, 96)[:, None] * way + np.broadcast_to(r, 96)[:, None] * round_ for t, r in profile]
    v = np.concatenate([rings[0].mean(0)[None], *rings, rings[-1].mean(0)[None]])
    k, n = np.arange(96), (np.arange(96) + 1) % 96
    f = [np.c_[0 * k, 1 + n, 1 + k], np.c_[0 * k + len(v) - 1, len(v) - 97 + k, len(v) - 97 + n]]
    for i in range(len(rings) - 1):
        a, b = 1 + 96 * i, 97 + 96 * i
        f += [np.c_[a + k, a + n, b + n], np.c_[a + k, b + n, b + k]]
    m = trimesh.Trimesh(v, np.concatenate(f), process=False)
    if m.volume < 0:
        m.invert()
    return m


LIP = .125                     # mm: where the round edge of `joined` runs at half a right angle, as deep as it is wide
PLUGS = ('nape plug', 'jaw plug')                             # in DRAINS' order


def rod(name, long):
    """A plug as it is turned: its taper from .4 to `long` mm along the drain, half a millimetre over, and a grip to hold it by."""
    a, d = DRAINS[PLUGS.index(name)]
    r = lambda t: DRAIN / 2 + WIDER * t - PLAY
    return turned([(.4, r(.4)), (long + .5, r(long + .5)), (long + .5, GRIP[1] / 2), (long + .5 + GRIP[0], GRIP[1] / 2)], a, np.array(d) / np.linalg.norm(d))


def plugs(solid):
    """[(name, as it is turned, as it sits with its grip gone, its seam full and filed to the skin)]: the two taper plugs that close the drains. `solid`: the field
    whose skin they end in."""
    made = []
    for name, (a, d) in zip(PLUGS, DRAINS):
        d = np.array(d) / np.linalg.norm(d)
        u = np.cross(d, (1, 0, 0))
        u /= np.linalg.norm(u)
        ang = np.arange(96) * np.pi / 48
        round_ = np.cos(ang)[:, None] * u + np.sin(ang)[:, None] * np.cross(d, u)
        bore = lambda t: DRAIN / 2 + WIDER * t - PLAY
        t = np.arange(.5, 3.01, .01)

        def under(r, deep=0.):                               # mm along the bore, at the 96 places round, where the piece's skin lies `deep` mm over a place r(t) mm from its middle
            at = np.array(a) + t[:, None, None] * d + r[:, None, None] * round_
            v = ndimage.map_coordinates(solid.field, ((at - solid.lo) / solid.step).reshape(-1, 3).T, order=1).reshape(len(t), 96)
            i = np.maximum(np.argmax(v > -deep, axis=0), 1)
            low, high = (np.take_along_axis(v, (i - k)[None], 0)[0] + deep for k in (1, 0))
            return t[i] - (t[1] - t[0]) * np.clip(high / np.maximum(high - low, 1e-9), 0, 1)     # between the steps: on whole steps two rings can fall on each other, and the STL is open
        # the seam is run full and filed: the plug as it sits follows the round edge that `joined` gives the bore, (deep, out) mm, out to where less than .02 is open
        out = np.array([.34, .29, .25, .21, .18, .15, LIP])
        near = np.array([brentq(lambda y: joined(-y, -x), 0, x) for x in out])
        edge = [(.5, 0.), *zip(out, near), *zip(np.maximum(near[-2::-1] - PLAY, .004), out[-2::-1])]
        seam = [(under(bore(t) + o, deep), o) for deep, o in edge]
        seam.append((under(bore(t) + out[0]), out[0]))
        tops = [(under(q * bore(t)), q) for q in np.linspace(1, .05, 20)]
        long = float(max(h.max() for h, _ in tops))
        sits = turned([(.4, bore(.4))] + [(h, bore(h) + o) for h, o in seam] + [(h, q * bore(h)) for h, q in tops], a, d)
        made.append((name, rod(name, long), sits))
    return made


def taken_out(solid, room, step):
    """The solid (its grid may be finer) less the room (a field on a grid of `step` from the same corner)."""
    f = solid.field.copy()
    y, z = (np.arange(n) * solid.step / step for n in f.shape[1:])
    for k in range(len(f)):                                  # plane by plane: the fine grid is 2 GB
        at = np.meshgrid(y, z, indexing='ij')
        f[k] = joined(f[k], ndimage.map_coordinates(room, [np.full(at[0].shape, k * solid.step / step), *at], order=1, mode='nearest'))
    return clay.Clay(f, solid.lo, solid.step)


# The feeding plan: round sprues on the back, which no photo shows and the wearer does not see; all run into one runner behind the piece.
# Name, where it stands (mm, x and y; it runs straight back; the horns' two on their plain inner side, off the ribs: place, way out), how deep it goes in (mm), mm across: solid, hollow (0: not needed)
FEEDERS = [('back of the sun disc', (-.8, 16.4), .9, 4.4, 4.4), ("back of the cobra's neck", (-.1, 15.1), 1., 0, 4.2), ('behind the hood, beside the loop', (1.2, 9.2), 1., 5.2, 0), ('back of the skull', (1.6, -5.2), .9, 5.5, 0),
           ('inner side of the right horn, above the ear', (8.98, 3.04, -9.96), (-.71, 0, -.71), 1.2, 4.8, 0),
           ('under the jaw', (.3, -12.6, 7.), (0, -.755, -.656), 1.5, 7., 0),
           ('foot of the loop', (-.7, 1.6), 2.5, 6., 5.2), ('inner side of the right horn, under the ear', (9.57, -4.24, -6.17), (-.72, 0, -.69), 1.2, 5.3, 5.3), ('inner side of the left horn', (-11.1, -2.6, -8.2), (.5, -.31, -.81), .9, 4.9, 4.9)]
# the cobra's neck one stands on the lump beside its head, no thicker than the neck: a thick one's own blunt end read as a lump. The solid does without it.
# The one under the jaw feeds the nose: two deep nostrils leave its tip on a neck. Six were tried. The check's verdict
# on sprues hangs on rounding: the same rods united in four orders gave the solid pass, pass, .76 mm3 at the nose and .63 behind the hood (limit .5)
# Every lump here is near the check's limit and any change of form or plan moves all of them a little: of three hollows this plan passed on two, the newest
# among them, and no plan of twelve passed on all three. Run the check again after any change
LEG = 5.                                                   # mm: a sprue on a slanting place first stands off along its own way, then runs back
RUNNER, THICK = -23., 6.6                                    # mm behind the piece's middle, mm across


def fed(metal, name):
    """The piece on its sprues, one body, as it is cast; and the places. The same check as for the piece alone then tells whether every mass is fed."""
    parts, places = [], []
    rod = lambda a, b, d: trimesh.creation.cylinder(d / 2, segment=np.array([a, b], float), sections=48)
    for what, at, *way, deep, big, small in FEEDERS:
        d = small if name == 'hollow' else big
        if not d:
            continue
        if way:
            foot, way = metal.vertices[np.argmin(np.linalg.norm(metal.vertices - at, axis=1))], np.array(way[0]) / np.linalg.norm(way[0])
            bend = foot + LEG * way
            parts += [rod(foot - deep * way, bend, d), trimesh.creation.icosphere(4, d / 2).apply_translation(bend)]
        else:
            foot = np.array([*at, metal.vertices[np.linalg.norm(metal.vertices[:, :2] - at, axis=1) < .15][:, 2].min()])
            bend = foot + (0, 0, deep)
        parts.append(rod(bend, (bend[0], -1 if len(way) else bend[1], RUNNER), d))              # the horns' two run to the middle of the cross runner, else they only graze it
        places.append({'where': what, 'at_mm': foot.round(2).tolist(), 'mm_across': d, 'mm_long': round(float((LEG if len(way) else 0) + (bend if len(way) else foot)[2] - RUNNER - THICK / 2), 1)})
    parts += [rod((-13, -1, RUNNER), (13, -1, RUNNER), THICK), rod((-.7, -5.5, RUNNER), (-.7, 17, RUNNER), THICK)]
    for end in ((-13, -1), (13, -1), (-.7, -5.5), (-.7, 17)):            # round ends: a flat one reads as a mass of its own
        ball = trimesh.creation.icosphere(4, THICK / 2)
        ball.apply_translation((*end, RUNNER))
        parts.append(ball)
    whole = trimesh.boolean.union([trimesh.Trimesh(metal.vertices, metal.faces, process=False), *parts], engine='manifold')
    return whole, places


def checked(metal, name, out):
    t = time.time()
    rep, F = castability.analyse(metal.triangles, kind='pendant', karat=18, scale=1.0)
    (out / f'{name}.json').write_text(json.dumps(rep, indent=1, default=castability._json_default))
    print(f'{name}: {rep["verdict"]}, {metal.volume / 1000:.2f} cm3, {time.time() - t:.0f} s')
    for k, v in rep['checks'].items():
        print('  ', k, v['verdict'], *(f'\n      {r}' for r in v.get('reasons', [])))
    return rep, F


if __name__ == '__main__':
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    plain = skin(*sys.argv[2:3])
    room, mm3 = hollowed(plain)
    if len(sys.argv) > 3:
        fine = form.block(detail.STEP)
        fine.f = np.load(sys.argv[3])
        solid = clay.Clay(fine.f, fine.lo, fine.step)
    else:
        solid = plain
    for name in ('solid', 'hollow'):
        metal, report = locks.finish(solid if name == 'solid' else taken_out(solid, room, plain.step))
        if name == 'hollow':
            import seats
            whole = seats.trimesh_to_manifold(metal)
            for what, raw, sits in plugs(solid):
                raw.export(out / f'{what.replace(" ", "_")}.stl')
                sits.export(out / f'{what.replace(" ", "_")}_fitted.stl')
                print(what, 'closed', raw.is_watertight, sits.is_watertight, 'fitted mm3', round(sits.volume, 2), 'in the gold mm3', round((seats.trimesh_to_manifold(sits) ^ whole).volume(), 4))
        print(name, 'locks.finish', report, 'closed', metal.is_watertight, 'bodies', metal.body_count, metal.extents.round(2), flush=True)
        np.savez(out / f'{name}.npz', v=metal.vertices, f=metal.faces, n=metal.vertex_normals)
        metal.export(out / f'{name}.stl')
        checked(metal, name, out)
        whole, places = fed(metal, name)
        rep, _ = checked(whole, name + '_fed', out)
        (out / f'{name}_feeding.json').write_text(json.dumps({'sprues': places, 'verdict': rep['verdict'], 'flow': rep['checks']['flow']['verdict'], 'reasons': rep['checks']['flow']['reasons'], 'risky': rep['risky']}, indent=1))
        for r in final_check.check_bodies(metal, final_check.Expected('pendant', 1)):
            print('  ', r, flush=True)
