"""The way from the order to the hand-over: toe ring (test_kinds_way_in.py holds the harness; _l: its refusal).

    cd engine && PYTHONPATH=$PWD ../.venv/bin/python -P test_kinds_way_in_i.py [name ..]
"""
import argparse
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).parent))
from test_kinds_way_in import GOLD, circle, goes_through, run  # noqa: E402
from jeweller.__main__ import order_arguments, order_of  # noqa: E402

ID_MM, WALL = 15.0, 1.5
GAP_DEG = 12.0                                        # half the opening behind
PX_PER_MM = 35.0
R_IN, R_OUT = ID_MM / 2 * PX_PER_MM, (ID_MM / 2 + WALL) * PX_PER_MM


def planted():
    """A plain band seen through the finger hole, and the marks the agent puts on any ring (`camera: ring:`)."""
    def draw(d) -> None:
        d.polygon([tuple(p) for p in circle(400, 400, R_OUT)], fill=GOLD)
        d.polygon([tuple(p) for p in circle(400, 400, R_IN)], fill=(0, 0, 0, 0))
        low, high = 90 - GAP_DEG, 90 + GAP_DEG                                          # the opening, at the foot
        d.polygon([tuple(p) for p in circle(400, 400, R_OUT + 4, low, high) + circle(400, 400, R_IN - 4, low, high)[::-1]],
                  fill=(0, 0, 0, 0))
    return draw, yaml.safe_dump({'elements': [{'name': 'band', 'shape': 'hoop'}],
                                 'camera': {'ring': {'head_foot': [400, 400 - R_OUT], 'head_top': [400, 400 - R_OUT - 20],
                                                     'ignore': [[400 - 90, 400 + R_IN - 30, 400 + 90, 400 + R_OUT + 30]],
                                                     # an open outline has no hole to fit: the edges are clicked
                                                     'inner_px': circle(400, 400, R_IN, 120, 420, 8),
                                                     'outer_px': circle(400, 400, R_OUT, 135, 405, 8)}}})


def asked(*words: str) -> dict:
    ap = argparse.ArgumentParser()
    order_arguments(ap)
    return order_of(ap.parse_args([*words, '--karat', '18k']))


def test_the_command_line_can_order_a_toe_ring():
    order = asked('--kind', 'ring', '--piece-type', 'ring.toe', '--diameter', str(ID_MM))
    assert order['piece_type'] == 'ring.toe', order
    try:
        asked('--kind', 'bracelet', '--piece-type', 'ring.toe', '--length', '60')
    except SystemExit:
        return
    raise AssertionError('a toe ring was ordered as a bracelet')


# what the agent writes over bench.start's draft: the band modelled finely, open behind, and declared so
OPEN_BAND = """    import manifold3d as m3d
    import trimesh
    section = m3d.CrossSection.square([{wall}, {width}]).translate([{r_in}, -{width} / 2])
    section = section.offset(-0.35, m3d.JoinType.Round).offset(0.35, m3d.JoinType.Round, circular_segments=96)
    ring = m3d.Manifold.revolve(section, 720, {turn}).rotate([0, 0, 270 + {gap}]).rotate([90, 0, 0])
    v = ring.to_mesh()
    band = trimesh.Trimesh(v.vert_properties[:, :3], v.tri_verts)
    made = replace(made, metal=band, element_metal=(('shank.plain', band),),
                   order=replace(made.order, plain_arc_deg=150.0, open_shank={open}))"""
WIDTH = 3.5                                           # under 3 mm no lighter version comes out (versions.BAND_YES)


def band(open_declared: bool) -> str:
    return OPEN_BAND.format(wall=WALL, width=WIDTH, r_in=ID_MM / 2, gap=GAP_DEG, turn=360 - 2 * GAP_DEG,
                            open=open_declared)


def test_toe_ring():
    goes_through({'piece_type': 'toe_ring'}, {'id_mm': ID_MM}, planted(), 'ring.toe', thick=WALL, extra=band(True))


if __name__ == '__main__':
    run(globals())
