"""The way from the order to the hand-over, kinds two: tie bar, brooch (test_kinds_way_in.py holds the harness).

    cd engine && PYTHONPATH=$PWD ../.venv/bin/python -P test_kinds_way_in_b.py [name ..]
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from test_kinds_way_in import BAR, circle, cli, drawn, goes_through, refused, run, size  # noqa: E402

# the brooch's bought pin and catch, as jeweller/handbook.py tells the agent to seat them
PIN = """    import seats
    from bench.pin_catch import closure

    c = closure(seats.trimesh_to_manifold(made.metal))
    metal = seats.manifold_to_trimesh(c.fit(seats.trimesh_to_manifold(made.metal)))
    made = replace(made, metal=metal, element_metal=(('shank.plain', metal),), findings=c.findings(),
                   order=replace(made.order, pin=c.record))"""


def test_tie_bar():
    cli('tie_bar')
    goes_through({'piece_type': 'tie_bar'}, size(50.0), drawn(BAR), 'tie_bar.clip')
    refused({'piece_type': 'tie_bar'}, size(90.0), drawn(BAR), 'tie_bar.clip', 'is worn at')


def test_brooch():
    cli('brooch')
    plate = drawn([circle(400, 400, 250)], thick=1.2)
    goes_through({'piece_type': 'brooch'}, size(36.0), plate, 'brooch.pin', thick=1.2, extra=PIN)
    refused({'piece_type': 'brooch'}, size(36.0), plate, 'brooch.pin', 'catch is not among', thick=1.2,
            extra=PIN + "\n    made = replace(made, findings=tuple(f for f in made.findings if f[0] != 'catch'))")


if __name__ == '__main__':
    run(globals())
