"""A planted pair from a true part, for the flat blind well rule: the guided box of the 4.3 mm box clasp (its well is
flat, so hole.blind_deep and hollow.drain read nothing) unvented must be refused, and with its core vent must pass.

    PYTHONPATH=engine uv run --no-sync python handover/night/flat_wells_box.py
"""
import importlib

import flat_wells as W
import final_check as F
import seats

BC = importlib.import_module('joints.box_clasp')


def box(vent: float):
    was, BC.VENT_MM = BC.VENT_MM, vent
    try:
        return seats.manifold_to_trimesh(BC.clasp_solids(4.3).box)
    finally:
        BC.VENT_MM = was


if __name__ == '__main__':
    p = BC.plan(4.3)
    print('plan', {k: round(float(getattr(p, k)), 2) for k in ('W', 'H', 'L', 'wall')}, 'guide', p.guide)
    for name, vent in (('unvented, must be refused', 0.001), ('vented, must pass', BC.VENT_MM)):
        surface = F._surface(box(vent))
        print(name, '| flat_wells', [(round(float(x), 2), round(float(w), 2), round(float(d), 2)) for x, w, d, *_ in
                                     W.flat_wells(surface)], '| hole.blind_deep', F.check_blind_wells(surface).status)
