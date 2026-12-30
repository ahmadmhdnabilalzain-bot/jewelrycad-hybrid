"""glbr0031's parts() for the live bench: together they are the piece build() makes, and one change rebuilds one part.

    python agent/pieces/glbr0031/test_parts.py
"""
import sys
from pathlib import Path

import numpy as np
import trimesh

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / 'engine'))
from bench import live, look  # noqa: E402


def module():
    return live._load(HERE / 'build.py')


def keys(m) -> dict:
    return {p.name: live.digest(p.make, p.args, p.material, p.smooth, root=HERE) for p in m.parts(None)}


def test_the_parts_together_are_the_piece():
    m = module()
    made = {p.name: p.make(*p.args) for p in m.parts(None)}
    assert list(made) == ['links', 'clasp_box', 'clasp_tongue', 'safety', 'pin', 'stones']
    piece = m.build(None)
    assert made['stones'] == piece.stones
    cam = m.camera_of(None)
    one = look.silhouette(cam, trimesh.util.concatenate([piece.metal, *[f for _, f in piece.findings]]))
    together = np.any([look.silhouette(cam, live.repair_mesh(made[n])) for n in list(made)[:-1]], axis=0)
    assert (one & together).sum() / (one | together).sum() > 0.99


def test_a_change_of_the_catch_tab_rebuilds_the_clasp_box_alone():
    m = module()
    before = keys(m)
    m.TAB_LOW = m.TAB_LOW + 0.1
    after = keys(m)
    assert [n for n in before if before[n] != after[n]] == ['clasp_box']


# --- length and clasp, on the finished solids ------------------------------------------------------------------------

def straight_pair(m):
    """(link, the step between two joints): the link laid flat, its own joint at x = 0."""
    before = m.joint_angle(m.half_link(m.JOINT))           # its bar lies this far before its middle
    chord = 2 * m.JOINT * np.sin(m.STEP / 2)
    flat = m.one_link().rotate([0, np.degrees(before - m.STEP / 2), 0])      # the two joints now lie level
    return flat.translate([chord / 2, 0, -m.JOINT * np.cos(m.STEP / 2)]), chord


def test_pulled_straight_the_line_is_as_long_as_ordered():
    """The links lie flat side by side, and each joint gives as much as `pulled_length` counts."""
    m = module()
    flat, chord = straight_pair(m)
    nxt = lambda gap: (flat ^ flat.translate([chord + gap, 0, 0])).volume()
    assert nxt(m.RUN - 0.02) < 1e-4, 'the links meet before the joint is drawn out: the line cannot lie flat'
    low, high = m.RUN - 0.02, m.RUN + 0.2
    while high - low > 0.002:
        mid = (low + high) / 2
        low, high = (mid, high) if nxt(mid) < 1e-4 else (low, mid)
    box, short, _, _ = m.clasp_halves()
    meets = lambda s: (box ^ short.rotate([0, np.degrees(s / m.JOINT), 0])).volume() > 1e-4
    latch = next(s for s in np.arange(0, 1.5, 0.01) if meets(s))
    clasp = 2 * m.JOINT * np.sin((m.UNITS - m.LINKS) * m.STEP / 2)
    total = m.LINKS * chord + (m.LINKS + 1) * low + clasp + latch
    print(f'  a joint gives {low:.3f} mm, the shut clasp {latch:.2f} mm, the line is {total:.2f} mm long')
    assert abs(total - 180.0) < 1.0


def test_the_clasp_holds_shut_opens_when_pressed_and_the_safety_swings_free():
    from cad.bracelets import seat
    from joints.base import rotation_about
    m = module()
    box, short, strap, pin = m.clasp_halves()
    gems = [seat.gem_solid(m.stone_at(s, 0.0), -0.01) for s in m.GEMS[:2]]
    fixed = box + gems[0] + gems[1]
    out = lambda solid, s: (fixed ^ solid.rotate([0, np.degrees(s / m.JOINT), 0])).volume()
    assert out(short, 0.8) > 0.05, 'unpressed, the tongue slides past the tab'
    freed = m.seated(m.clasp_short() + m.flow(m.tongue(m.PRESS + 0.03), 0.0), [m.stone_at(m.GEMS[2], 0.0)], 'pressed')
    way = {round(s, 2): round(out(freed, s), 4) for s in np.arange(0, 11.5, 0.25)}
    assert max(way.values()) < 1e-3, f'pressed, it strikes on the way out: {way}'
    assert m.spring_strain() <= 0.0025, f'{100 * m.spring_strain():.3f} % strain'
    shut = strap ^ short.rotate([0, np.degrees(2.5 / m.JOINT), 0])
    assert shut.volume() > 0.05, 'the peg does not stop a tongue whose spring has let go'
    turn = lambda deg: strap.transform(rotation_about((0, m.AXIS[0], m.AXIS[1]), (1, 0, 0), deg))
    swing = {d: round((turn(d) ^ (box + short)).volume(), 4) for d in range(0, 121, 10)}
    back = {-d: round((turn(-d) ^ (box + short)).volume(), 4) for d in range(0, 121, 10)}
    print('  swing', swing, back)
    assert min(max(swing.values()), max(back.values())) < 0.02


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
