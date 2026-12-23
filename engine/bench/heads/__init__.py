"""Animal heads for bangle and bracelet terminals, from landmarks named on the photo. Page: agent/skills/animal_heads.md.

    rig = heads.fit(heads.species('ram'), cam, PIXELS, near=figure.place(cam, PIXELS['brow'], x=4), outline=HEAD_PX)
    work = [..., forms.Stroke(heads.head(rig), blend=0.3)]                    # joined to the neck
    rig = heads.stand(heads.species('snake'), at=end, forward=tangent, up=out, length_mm=14)     # no photo to fit
"""
from __future__ import annotations

from importlib import import_module

from .rig import Rig, Species, fit, stand, twin

NAMES = ('panther', 'lion', 'ram', 'snake', 'dragon')


def species(name: str) -> Species:
    if name not in NAMES:
        raise ValueError(f'no head {name!r}; there are {", ".join(NAMES)}')
    return import_module(f'.{name}', __name__).SPECIES


def head(rig: Rig) -> tuple:
    """The head's strokes in order. Join the tuple as one Stroke, so that the neck does not soften it."""
    return tuple(rig.species.forms(rig))


__all__ = ['NAMES', 'Rig', 'Species', 'fit', 'head', 'species', 'stand', 'twin']
