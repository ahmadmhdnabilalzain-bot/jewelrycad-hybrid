"""Links that run into each other in the customer's picture (founder row 127): the same chain with each link longer.

Kept: kind of link, number of links, wire, pitch and so the length. Changed: the link's length along its own axis, at
most a tenth. Only ever asked before paying: the yes is stored with the order, order['agreed'] =
[{'element': .., 'length_mm': ..}], and is read from there, never from a build script. The links are read off the
delivered metal. Cable chain only: nothing else has a test here.

    fault(shown)                                 # why this reading is no such mend, or None
    question(shown)                              # the customer's question, in English
    failures(element, shown, metal, order)       # [] = the delivered chain is the one agreed

shown: {'kind': 'cable', 'links', 'wire_mm', 'length_mm', 'width_mm', 'pitch_mm'}, read off the photo; length and width
along the middle of the wire. All limits here are our own judgement, not measured on real orders.
"""
from __future__ import annotations

import math

import manifold3d as m3d
import numpy as np
import trimesh

FIELDS = ('kind', 'links', 'wire_mm', 'length_mm', 'width_mm', 'pitch_mm')
GAP = 0.30            # between two cast links (findings.MIN_CLEARANCE)
LONGEST = 1.1         # of the link's length in the picture
WIRE_MM = 0.1         # how far a built link may be from the number it is held to
SIZE_MM = 0.15
ALIKE_MM = 0.2        # genus-1 bodies this near each other in all three sizes are one kind of link
CROSSED = 0.35        # |cos| between the planes of neighbouring cable links: 90 degrees, give or take 20


def needed_mm(shown: dict) -> float:
    """The shortest link that threads its neighbour without touching it."""
    return round(shown['pitch_mm'] + shown['wire_mm'] + GAP, 2)


def proposed_mm(shown: dict) -> float:
    return math.ceil(needed_mm(shown) * 10 - 1e-6) / 10


def fault(shown) -> str | None:
    if not isinstance(shown, dict) or set(shown) != set(FIELDS):
        return f'chain: the fields are {list(FIELDS)}'
    if shown['kind'] != 'cable':
        return f'chain: only a cable chain can be checked, not {shown["kind"]!r}: ask the customer without a proposal'
    if type(shown['links']) is not int or shown['links'] < 3 or not all(
            type(shown[k]) in (int, float) and shown[k] > 0 for k in FIELDS[2:]):
        return 'chain: links is a whole number from 3, the other sizes are mm above 0'
    if shown['length_mm'] >= needed_mm(shown):
        return 'chain: links of this length already thread each other, there is nothing to mend'
    if proposed_mm(shown) > shown['length_mm'] * LONGEST:
        return (f'chain: the links would have to be {proposed_mm(shown)} mm where the picture has {shown["length_mm"]}, '
                'more than a tenth longer: that is another chain, ask the customer without a proposal')
    return None


def question(shown: dict) -> str:
    longer = round(proposed_mm(shown) - shown['length_mm'], 1)
    return ('The links in your picture run into each other and could not be made. May we make the same chain with each '
            f'link {longer} mm longer? It looks the same: same kind of link, same number of links, same length and '
            'thickness.')


def _sizes(body: trimesh.Trimesh) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(centre, the plane's normal, [length, width, wire]) of one ring-shaped body, along its own axes."""
    centre = body.center_mass
    axes = np.linalg.eigh(body.moment_inertia)[1].T            # least moment first: long, then wide, then the normal
    extent = np.ptp((body.vertices - centre) @ axes.T, axis=0)
    wire = extent[2]
    return centre, axes[2], np.array([extent[0] - wire, extent[1] - wire, wire])


def links_of(metal: trimesh.Trimesh) -> list:
    """The chain's links: the largest set of like ring-shaped bodies (a clasp's rings are of other sizes)."""
    rings = []
    for body in metal.split(only_watertight=False):
        solid = m3d.Manifold(m3d.Mesh(np.asarray(body.vertices, np.float32), np.asarray(body.faces, np.uint32)))
        if solid.status() == m3d.Error.NoError and solid.genus() == 1:
            rings.append(_sizes(body))
    groups = [[r for r in rings if np.abs(r[2] - one[2]).max() <= ALIKE_MM] for one in rings]
    return max(groups, key=len, default=[])


def centres(metal: trimesh.Trimesh) -> np.ndarray:
    """Where the chain's links are (n x 3), mm."""
    return np.array([c for c, _, _ in links_of(metal)]).reshape(-1, 3)


def failures(element: str, shown: dict, metal: trimesh.Trimesh, order: dict) -> list[str]:
    said = f'chain {element!r}'
    if (why := fault(shown)) is not None:
        return [why]
    yes = [a for a in order.get('agreed') or () if a.get('element') == element]
    if not yes:
        return [f'{said}: longer links are not agreed by the customer. Ask with `stop` before building it']
    agreed = float(yes[0]['length_mm'])
    out = []
    if not needed_mm(shown) - 0.01 <= agreed <= shown['length_mm'] * LONGEST:
        out.append(f'{said}: the agreed length of {agreed} mm is not between {needed_mm(shown)} and a tenth longer')
    links = links_of(metal)
    if len(links) != shown['links']:
        out.append(f'{said}: the delivered metal has {len(links)} links of one kind, the picture {shown["links"]} links')
    if len(links) < 2:
        return out
    centres = np.array([c for c, _, _ in links])
    normals = np.array([n for _, n, _ in links])
    sizes = np.array([s for _, _, s in links])
    for i, (name, want, within) in enumerate((('long', agreed, SIZE_MM), ('wide', shown['width_mm'], SIZE_MM),
                                              ('thick in the wire', shown['wire_mm'], WIRE_MM))):
        worst = sizes[np.argmax(np.abs(sizes[:, i] - want)), i]
        if abs(worst - want) > within:
            out.append(f'{said}: a link is {worst:.2f} mm {name}, {want} mm is held to')
    apart = np.linalg.norm(centres[:, None] - centres[None, :], axis=2) + np.diag(np.full(len(links), np.inf))
    nearest = apart.argmin(axis=1)
    gaps = apart.min(axis=1)
    worst = gaps[np.argmax(np.abs(gaps - shown['pitch_mm']))]
    if abs(worst - shown['pitch_mm']) > SIZE_MM:
        out.append(f'{said}: the pitch is {worst:.2f} mm, the picture has {shown["pitch_mm"]}')
    if np.abs((normals * normals[nearest]).sum(axis=1)).max() > CROSSED:
        out.append(f'{said}: neighbouring links do not stand crosswise, so it is not a cable chain')
    return out
