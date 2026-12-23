"""uv run python engine/bench/test_hoop_closure.py: the closure on sculpted hoops, its arm turned through the whole swing."""
import math
import sys
from pathlib import Path

import manifold3d as m3d
import numpy as np
from scipy.spatial import cKDTree

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import castability
import seats
from joints import CLEARANCE, JointError, failures

from bench.hoop_closure import LOBE_MM, OPEN_DEG, WALL_MM, closure

NOISE_MM3 = 1e-5
EDGE_MM = 0.4


def tube(radius: float, r: float, domes: int = 12) -> m3d.Manifold:
    """A round tube about Z with a dome on its crest every 30 degrees: not a flat band."""
    ring = m3d.CrossSection.circle(r, 64).translate([radius, 0]).revolve(96)
    ball = m3d.Manifold.sphere(0.7, 24)
    turns = [math.tau * i / domes for i in range(domes)]
    return ring + m3d.Manifold.batch_boolean(
        [ball.translate([(radius + r) * math.cos(a), (radius + r) * math.sin(a), 0]) for a in turns], m3d.OpType.Add)


def turned(solid, c, deg):
    """The test's own rotation about the pin, not the module's."""
    from scipy.spatial.transform import Rotation
    rot = Rotation.from_rotvec(np.radians(deg) * np.asarray(c.axis)).as_matrix()
    return solid.transform(np.column_stack([rot, c.pivot - rot @ c.pivot]))


def shared(a, b) -> float:
    return abs((a ^ b).volume())


def walls(solid) -> float:
    """The thinnest metal, away from sharp edges: a wedge reads thin at its edge however thick it is behind."""
    mesh = seats.manifold_to_trimesh(solid)
    sharp = mesh.face_adjacency_edges[mesh.face_adjacency_convex & (mesh.face_adjacency_angles > np.radians(35))]
    ends = mesh.vertices[sharp]
    along = np.linspace(0, 1, 21)[None, :, None]
    points = (ends[:, :1] * (1 - along) + ends[:, 1:] * along).reshape(-1, 3)
    field = castability.thickness_field(solid.decompose())
    inside = cKDTree(points).query(field['P'])[0] > EDGE_MM
    return float(np.percentile(field['T'][inside], 0.1))


# thin and wide, a small thick museum hoop, a fat one that takes the bigger hinge, and 22k
for radius, r, gap, karat in ((12.0, 1.5, 45, 18), (5.4, 1.9, 70, 18), (8.0, 3.2, 75, 18), (9.0, 2.6, 70, 22)):
    c = closure(radius, r, gap, karat=karat)
    hoop = c.fit(tube(radius, r))
    assert c.failures(hoop) == [], c.failures(hoop)
    # shut: two castings, apart, the post in place without touching
    assert len(hoop.decompose()) == len(c.arm.decompose()) == 1
    assert hoop.min_gap(c.arm, 1.0) >= CLEARANCE - 0.01
    assert shared(hoop, c.wire) < NOISE_MM3 and shared(hoop + c.arm, c.pin) < NOISE_MM3
    # the swing: the cast arm never touches; the post only where the neck holds it, then it is free
    for deg in np.arange(0, OPEN_DEG + 0.1, 3):
        assert shared(hoop + c.pin, turned(c.arm, c, deg)) < NOISE_MM3, (radius, deg)
        if deg >= c.free_deg:
            assert shared(hoop, turned(c.wire, c, deg)) < NOISE_MM3, (radius, deg)
    assert max(shared(hoop, turned(c.wire, c, d)) for d in np.arange(1, c.free_deg)) > 1e-3, 'nothing holds the post'
    assert shared(hoop, turned(c.wire, c, -4)) > 1e-3, 'the post falls through the front'
    # open: the ear passes between the post and the slot's end
    far = m3d.Manifold.cube([200, 200, 200], True).translate([100.0, 0, 0])
    assert (hoop ^ far).min_gap(turned(c.wire, c, OPEN_DEG), 20.0) >= LOBE_MM
    assert c.dims['lobe_room'] >= LOBE_MM
    thin = {name: walls(solid) for name, solid in (('hoop', hoop), ('arm', c.arm))}
    print(f'  {radius} x {r}, {karat}k:', {k: round(v, 2) for k, v in thin.items()})
    assert min(thin.values()) >= WALL_MM - 0.03, thin

assert closure(8.0, 3.2, 75).dims['hinge'] == 'rivet' and closure(12.0, 1.5, 45).dims['hinge'] == 'earring'
small = closure(8.0, 1.9, 65)
assert failures(small.joint) == [], 'the small hinge comes apart'

# anywhere on the piece: the hoop in XZ, its front towards -Y, the gap at the bottom right
at = np.array([3.0, -2.0, 7.0])
gap_at = np.array([1.0, 0, -1.0]) / math.sqrt(2)
c = closure(8.0, 1.9, 65, centre=at, normal=(0, -1, 0), gap_at=gap_at)
place = np.column_stack([np.cross(gap_at, (0, -1, 0)), gap_at, (0, -1, 0), at])
hoop = c.fit(tube(8.0, 1.9).transform(place))
assert c.failures(hoop) == []
tip = np.array(turned(c.wire, c, 60).bounding_box())
assert tip[4] > at[1] + 3, 'the post must open to the back (+Y here)'
assert [n for n, _ in c.findings()] == ['hinged post', 'hinge pin'] and len(c.bought) == 2
assert seats.manifold_to_trimesh(c.arm).is_watertight

# ornament in the arm's way is reported, a tube that misses an end refused, and what cannot fit says its number
c = closure(8.0, 1.9, 65)
post = np.asarray(turned(c.wire, c, 60).bounding_box()).reshape(2, 3).mean(0)
bad = c.failures(c.fit(tube(8.0, 1.9)) + m3d.Manifold.sphere(1.0, 32).translate(post.tolist()))
assert any('runs into the hoop' in b for b in bad), bad
for make, word in ((lambda: closure(5.4, 1.9, 53), 'ear lobe'), (lambda: closure(10.0, 1.125, 45), 'slot'),
                   (lambda: closure(10.0, 0.8, 45), 'thinner than'),
                   (lambda: c.fit(tube(8.0, 1.9) ^ m3d.Manifold.cube([30, 30, 30]).translate([1, -15, -15])), 'both ends')):
    try:
        make()
    except JointError as err:
        assert word in str(err), err
    else:
        raise AssertionError(f'accepted: {word}')
print('ok')
