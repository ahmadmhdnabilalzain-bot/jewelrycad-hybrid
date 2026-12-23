"""Shapes and checks that hand builds share."""
from __future__ import annotations

import manifold3d as m3d

# under the smallest thing anyone sets (a 0.3 mm bead holds 0.014 mm3): a boolean's sliver, not metal somebody drew
from cad.plan import LEAST_BEAD_MM3 as CRUMB_MM3


def only_body(solid: m3d.Manifold, name: str) -> m3d.Manifold:
    """The one casting of `solid`, without the slivers a boolean leaves. Anything bigger beside it, or a sealed hollow,
    is raised and never thrown away: a wire or claw that misses its joint must not vanish from the delivered file."""
    parts = sorted(solid.decompose(), key=lambda m: -m.volume())
    if not parts or parts[0].volume() <= CRUMB_MM3:
        raise ValueError(f'{name}: no metal')
    real = [p for p in parts[1:] if abs(p.volume()) >= CRUMB_MM3]
    if real:
        say = '; '.join(f'{"sealed hollow" if p.volume() < 0 else "loose part"} of {abs(p.volume()):.3f} mm3 at '
                        f'{[round(v, 1) for v in p.bounding_box()[:3]]}' for p in real[:5])
        raise ValueError(f'{name}: {say}')
    return parts[0]
