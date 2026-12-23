"""Chains on the finished solids: closed single links, free of each other, that hold, move and add up to the order;
bought chain drawn along a path. Prints build seconds and memory per style.
Run: cd engine/cad && uv run python -P test_chains.py"""
import resource
import sys
import time
from pathlib import Path

import manifold3d as m3d
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cad import chains as K  # noqa: E402

CAST = ("cable", "curb", "figaro", "belcher", "box", "paperclip")
CAUGHT = ("snake", "ball")  # held by a head or a flange, not by a ring through a ring
# machine chain as sold: wire, width
MACHINE = {"cable": (0.25, 1.1), "curb": (0.4, 1.9), "figaro": (0.4, 1.9), "belcher": (0.4, 2.0), "box": (0.2, 1.1),
           "rope": (0.25, 2.4), "snake": (0.12, 1.4), "paperclip": (0.5, 2.2), "ball": (0.27, 1.5)}


def neck(n=120):
    """A drape in 3D: round the neck, down to the front, 370 mm."""
    t = np.linspace(-2.3, 2.3, n)
    return np.c_[70 * np.sin(t), -85 * np.cos(t), 12 * np.cos(2 * t)]


def gauss(a, b) -> float:
    """Linking integral of two closed polylines, written apart from the module's own."""
    a, b = a - a.mean(0), b - a.mean(0)
    total = 0.0
    for p, q in zip(a, np.roll(a, -1, 0)):
        d = (p + q) / 2 - (b + np.roll(b, -1, 0)) / 2
        total += (np.cross(q - p, np.roll(b, -1, 0) - b) * d).sum(1) @ (1 / np.linalg.norm(d, axis=1) ** 3)
    return total / (4 * np.pi)


def shared(a, b) -> float:
    return abs((a ^ b).volume())


def far(chain) -> int:
    """How many links on a link can still reach."""
    b = np.array([m.bounding_box() for m in chain.links])
    return int(np.ceil((b[:, 3:] - b[:, :3]).max() / chain.pitch)) + 1


def links_are_closed_single_bodies(chain):
    kinds = {}
    for name, m in chain.named():
        assert m.status() == m3d.Error.NoError and m.volume() > 0, (chain.style, name, m.status())
        kinds[round(m.volume(), 9)] = m
    assert len({m.num_tri() for m in chain.links}) <= 2, (chain.style, "equal links are not copies")
    for m in kinds.values():
        assert len(m.decompose()) == 1, (chain.style, "a link in pieces")


def holds(chain, i):
    """Link i + 1 cannot leave link i, with nothing else there to help."""
    a, b = chain.links[i], chain.links[i + 1]
    if chain.style in CAUGHT:
        assert chain.axes[i] is None
    else:
        assert abs(abs(gauss(chain.axes[i], chain.axes[i + 1])) - 1) < 0.05, (chain.style, i, "not linked")
        assert_axis_is_inside(chain, i)
    assert K.escapes(a, b, chain.wire) is None, (chain.style, i, "comes apart")


def assert_axis_is_inside(chain, i):
    """The axis the linking number is taken on runs through the metal of the link."""
    bead = m3d.Manifold.sphere(chain.wire / 20, 8)
    for p in chain.axes[i][::12]:
        inside = shared(chain.links[i], bead.translate(p.tolist()))
        assert inside > 0.99 * bead.volume(), (chain.style, i, "axis outside the metal", p)


def cast_links_are_clear_hold_and_move(chain):
    kinds = 4 if chain.style == "figaro" else 1
    for i in range(1, 1 + kinds):
        a, b, play = chain.links[i], chain.links[i + 1], chain.joint_play[i]
        for step in range(1, far(chain) + 1):
            gap = a.min_gap(chain.links[i + step], 0.5)
            assert gap >= 0.3, (chain.style, i, step, "gap", gap)
        holds(chain, i)
        touch = 1e-3 * chain.wire ** 3
        assert play >= 0.3, (chain.style, i, "play", play)
        assert shared(a, b.translate([play * 0.99, 0, 0])) < touch, (chain.style, i, "does not move")
        assert shared(a, b.translate([play + 0.1, 0, 0])) > touch, (chain.style, i, "no stop at the play", play)


def measured_taut(chain) -> float:
    """Every link pulled out by the play of the joints before it: tip to tip."""
    last = chain.links[-1].translate([sum(chain.joint_play), 0, 0])
    return last.bounding_box()[3] - chain.links[0].bounding_box()[0]


def is_the_ordered_length(chain, taut):
    middles = [np.add(m.bounding_box()[:3], m.bounding_box()[3:]) / 2 for m in chain.links[:9]]
    step = np.linalg.norm(np.diff(middles, axis=0), axis=1).max() + max(chain.joint_play)
    if chain.style == "ball":
        step = chain.length  # it ends on a ball
    assert abs(taut - chain.achieved_mm) < 0.05, (chain.style, "measures", taut, "says", chain.achieved_mm)
    assert abs(taut - chain.ordered_mm) <= max(1.0, step / 2 + 0.01), (chain.style, taut, "ordered", chain.ordered_mm)


def casts(style, **size):
    start = time.time()
    chain = K.build(style, 450.0, clasp_mm=14.0, **size)
    seconds = time.time() - start
    assert chain.cast and not chain.bought and chain.count == len(chain.links) > 30
    links_are_closed_single_bodies(chain)
    cast_links_are_clear_hold_and_move(chain)
    is_the_ordered_length(chain, measured_taut(chain) + 14.0)
    assert len(m3d.Manifold.compose(chain.links[:9]).decompose()) == 9, (style, "links have grown together")
    report(chain, "cast", seconds)


def report(chain, how, seconds):
    triangles = sum(m.num_tri() for m in chain.links) / 1e6
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
    print(f"  {chain.style:9} {how:6} {seconds:4.1f} s, {chain.count:4} links, {triangles:.2f} M triangles, "
          f"{chain.achieved_mm:.1f} of {chain.ordered_mm:.1f} mm, peak {peak:.0f} MB")


def drapes(style):
    wire, width = MACHINE[style]
    path = neck()
    start = time.time()
    chain = K.drape(style, path, wire, width)
    seconds = time.time() - start
    assert not chain.cast and abs(chain.width - width) < 1e-6 and chain.wire == wire
    line, = chain.bought
    assert set(line) == {"item", "spec", "karat", "qty"} and style in line["item"] and f"{wire:.2f} mm" in line["spec"]
    links_are_closed_single_bodies(chain)
    for step in range(1, far(chain) + 1):
        for i in range(0, chain.count - step, 7):
            assert shared(chain.links[i], chain.links[i + step]) < 1e-3 * wire ** 3, (style, i, step, "overlap")
    for i in (0, 1, chain.count // 2, chain.count - 2):
        holds(chain, i)
    follows(chain, path)
    is_the_ordered_length(chain, chain.achieved_mm)
    report(chain, "bought", seconds)


def follows(chain, path):
    """Links sit on the path, evenly spaced, and the two ends of the chain are the two ends of the path."""
    boxes = np.array([m.bounding_box() for m in chain.links])
    dense = np.column_stack([np.interp(np.linspace(0, 1, 20000), np.linspace(0, 1, len(path)), a) for a in path.T])
    centres = (boxes[:, :3] + boxes[:, 3:]) / 2
    off = max(np.linalg.norm(dense - c, axis=1).min() for c in centres)
    assert off < 0.6 * chain.width, (chain.style, "off the path", off)
    for c, end in ((centres[0], path[0]), (centres[-1], path[-1])):
        near = 1.5 * max(chain.length, chain.width) + chain.pitch
        assert np.linalg.norm(c - end) < near, (chain.style, "end", c, end)
    if chain.style in ("cable", "curb", "belcher", "box", "paperclip"):  # one unit: every step is the pitch
        axes = np.array([a.mean(0) for a in chain.axes])
        steps = np.linalg.norm(np.diff(axes, axis=0), axis=1)
        assert np.ptp(steps) < 0.03 * chain.pitch, (chain.style, "uneven", steps.min(), steps.max())


def neighbours_alternate():
    """Cable, belcher, box and paperclip links stand square to the last; curb links lie flat, facing `up`."""
    line = [[0, 0, 0], [30, 0, 0]]
    for style in ("cable", "belcher", "box", "paperclip", "curb"):
        chain = K.drape(style, line, *MACHINE[style], up=[0, 0, 1])
        high = [m.bounding_box()[5] - m.bounding_box()[2] for m in chain.links[:4]]
        wide = [m.bounding_box()[4] - m.bounding_box()[1] for m in chain.links[:4]]
        flat = [w > h for w, h in zip(wide, high)]
        assert flat == ([True] * 4 if style == "curb" else [True, False] * 2), (style, wide, high)


def figaro_is_three_short_one_long():
    chain = K.build("figaro", 150.0)
    size = [round(m.bounding_box()[3] - m.bounding_box()[0], 2) for m in chain.links[:8]]
    assert size[:4] == size[4:] and len(set(size[:3])) == 1 and size[3] > 1.6 * size[0], size


def the_escape_check_sees_an_open_link():
    chain = K.build("cable", 60.0)
    a, b = chain.links[0], chain.links[1]
    x = b.bounding_box()[0] + chain.wire / 2
    sawn = b - m3d.Manifold.cube([1.6 * chain.wire] * 3, True).translate([x, 0, 0])
    assert K.escapes(a, b, chain.wire) is None
    assert K.escapes(a, sawn, chain.wire) is not None, "a link sawn through at the joint still counts as held"
    apart = K.build("cable", 60.0)
    apart.links[3] = apart.links[3].translate([0, 0.5 * chain.wire + 0.35, 0])
    assert any("overlap" in f for f in K.failures(apart)), "a link moved into its neighbour passes"


def is_cut_to_the_ordered_length():
    """The count is the nearest whole number of links and their length takes what is left: within 0.3 mm at any order."""
    for style in CAST:
        for length in (160.0, 170.0, 180.0, 190.0, 200.0):
            chain = K.build(style, length, clasp_mm=14.0)
            off = measured_taut(chain) + 14.0 - length
            assert abs(off) <= 0.3 and abs(chain.achieved_mm - length) <= 0.3, (style, length, off)
        plain = K.build(style, 180.0, clasp_mm=14.0)
        assert abs(plain.length / K.build(style, 450.0, clasp_mm=14.0).length - 1) < 0.04, (style, "the link changed much")


def takes_the_asked_sizes():
    chain = K.build("cable", 100.0, wire=1.0, width=4.0, length=6.5)
    box = np.array(chain.links[0].bounding_box())
    assert np.allclose((box[3:] - box[:3])[:2], [6.5, 4.0], atol=0.02), box
    soft, hard = K.build("cable", 100.0, karat=22), K.build("cable", 100.0)
    assert soft.wire > hard.wire, "22k gets no thicker wire"
    follow = K.drape("curb", neck(), 0.4, 1.9, up=np.tile([0.0, 0.0, 1.0], (120, 1)))
    assert follow.count > 100


def every_style_has_its_own_proportions():
    """The wire alone is enough, at any wire: the width and length follow."""
    for style in K.STYLES:
        for wire in (0.12, 0.3, 0.5):
            chain = K.drape(style, [[0, 0, 0], [40, 0, 0]], wire)
            assert chain.width > 2 * wire and chain.count >= 3, (style, wire, chain.width)


def refuses(what, call, *words):
    try:
        call()
    except K.ChainError as e:
        assert all(w in str(e) for w in words), (what, str(e))
        return e
    raise AssertionError(f"{what} was built")


def refuses_what_cannot_be_made():
    for style in ("snake", "rope", "ball"):
        error = refuses(style, lambda s=style: K.build(s, 450.0), style, "bought only")
        assert isinstance(error, K.BoughtOnlyError)
    refuses("no such style", lambda: K.build("spaghetti", 450.0), "spaghetti")
    refuses("thin cast wire", lambda: K.build("cable", 450.0, wire=0.25), "cable", "0.25", "0.6")
    refuses("narrow link", lambda: K.build("cable", 450.0, wire=1.2, width=3.0), "cable", "needed")
    refuses("narrow box", lambda: K.build("box", 450.0, wire=1.2, width=4.0), "box", "needed")
    refuses("oblong belcher", lambda: K.build("belcher", 450.0, width=7.0, length=9.0), "belcher", "9.0")
    refuses("short run", lambda: K.build("paperclip", 20.0), "paperclip", "at least 3")
    refuses("a path back on itself", lambda: K.drape("cable", [[0, 0, 0], [30, 0, 0], [0, 0, 0]], 0.25, 1.1), "cable")
    refuses("all clasp", lambda: K.build("cable", 14.0, clasp_mm=14.0), "cable", "14.0")
    refuses("nan", lambda: K.build("cable", float("nan")), "cable", "nan")
    refuses("thick rope", lambda: K.drape("rope", neck(), 0.8, 2.0), "rope", "0.8")
    refuses("thick bar", lambda: K.drape("ball", neck(), 0.6, 1.5), "ball", "0.6")
    refuses("one point", lambda: K.drape("cable", [[0, 0, 0]], 0.25, 1.1), "path")
    refuses("up along", lambda: K.drape("curb", [[0, 0, 0], [30, 0, 0]], 0.4, 1.9, up=[1, 0, 0]), "up", "link 0")
    t = np.linspace(0, 6, 200)
    refuses("a tight coil", lambda: K.drape("snake", np.c_[2 * np.cos(t), 2 * np.sin(t), t / 9], 0.12, 1.4), "overlap")


def main():
    for style in CAST:
        casts(style)
    casts("cable", wire=0.8)
    for style in K.STYLES:
        drapes(style)
    assert set(MACHINE) == set(K.STYLES) == set(CAST) | set(K.BOUGHT_ONLY)
    neighbours_alternate()
    figaro_is_three_short_one_long()
    the_escape_check_sees_an_open_link()
    takes_the_asked_sizes()
    is_cut_to_the_ordered_length()
    every_style_has_its_own_proportions()
    refuses_what_cannot_be_made()
    print(f"test_chains: OK (peak {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024:.0f} MB)")


if __name__ == "__main__":
    main()
