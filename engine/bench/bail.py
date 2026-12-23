"""How a pendant hangs, measured on its metal: the opening is closed, the chain passes it, the weight lies under it.

    order = checklist.Order('pendant', bail=Bail(centre, 'Z', chain_mm=1.0))      # sign_off then measures it
"""
from __future__ import annotations

from dataclasses import dataclass

import manifold3d
import numpy as np
import trimesh

from cad import pendant_hang
from seats import trimesh_to_manifold

BAIL_RAYS = 72


@dataclass(frozen=True)
class Bail:
    """Where a pendant hangs: the middle of its cast opening, the way the opening runs ('X' side to side, 'Z' front to
    back) and the chain or jump-ring wire that goes through it."""
    centre: tuple[float, float, float]
    axis: str
    chain_mm: float


class OpenBail(ValueError):
    """The opening of a bail is not closed all round."""


def _reach(metal: trimesh.Trimesh, bail: Bail) -> np.ndarray:
    """From the middle of the opening to the metal, along BAIL_RAYS directions in the opening's plane, straight up first."""
    c, k = np.asarray(bail.centre, float), 'XYZ'.index(bail.axis)
    turn = np.linspace(0, 2 * np.pi, BAIL_RAYS, endpoint=False)
    out = np.zeros((BAIL_RAYS, 3))
    out[:, 2 - k], out[:, 1] = np.sin(turn), np.cos(turn)
    at, ray, _ = metal.ray.intersects_location(np.tile(c, (BAIL_RAYS, 1)), out)
    away = np.full(BAIL_RAYS, np.inf)
    np.minimum.at(away, ray, np.linalg.norm(at - c, axis=1))
    if not np.isfinite(away).all():
        raise OpenBail(f'the opening at {np.round(c, 2).tolist()} is not closed all round: the chain falls out')
    return away


def bearing_point(metal: trimesh.Trimesh, bail: Bail) -> np.ndarray:
    """The top of the opening, where the chain or jump ring bears."""
    return np.asarray(bail.centre, float) + [0, _reach(metal, bail)[0], 0]


def check_bail(metal: trimesh.Trimesh, bail: Bail | None) -> list[str]:
    """What is wrong with the way a pendant hangs, measured on its metal: the opening must be closed all round, the
    chain must pass it, and the centre of gravity must lie under it (cad/pendant_hang.py owns the limits)."""
    if bail is None:
        return ['pendant.bail: not measured: the order does not say where the piece hangs (Order.bail)']
    if bail.axis not in ('X', 'Z'):
        return [f'pendant.bail: the opening runs along {bail.axis!r}, not X or Z']
    c, k = np.asarray(bail.centre, float), 'XYZ'.index(bail.axis)
    solid = trimesh_to_manifold(metal)
    try:
        away = _reach(metal, bail)
    except OpenBail as e:
        return [f'pendant.bail: {e}']
    bad, r, pivot = [], bail.chain_mm / 2, c + [0, away[0], 0]
    # the chain lies against the top of the opening; 1 % under its size, to stay off the opening's own facets
    room = manifold3d.Manifold.cylinder(2 * away.max() + 2 * bail.chain_mm, .99 * r, .99 * r, 48, True)
    room = (room.rotate([0, 90, 0]) if k == 0 else room).translate((pivot - [0, r * 1.02, 0]).tolist())
    blocked = (solid ^ room).volume()
    if blocked > pendant_hang.MAX_BLOCK_MM3:
        bad.append(f'pendant.chain: a {bail.chain_mm} mm chain does not pass, {blocked:.3f} mm3 of metal in its way')
    tilt = pendant_hang.hang_tilt_deg(solid, pivot)
    if tilt > pendant_hang.MAX_TILT_DEG:
        bad.append(f'pendant.tilt: hangs {tilt:.1f} deg off, limit {pendant_hang.MAX_TILT_DEG}')
    return bad
