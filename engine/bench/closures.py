"""Does what opens, closes or moves really do so? (the check follows; this is the declaration it reads)"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Spring:
    """The leaf that bends. root, tip: two points on its middle line (mm); bend: the way it is pressed."""
    body: str
    root: tuple
    tip: tuple
    bend: tuple


@dataclass(frozen=True)
class Thread:
    male: str
    female: str | None          # None: the mate is bought and not modelled
    pitch: float
    origin: tuple
    axis: tuple                 # from the male's root towards its free end


@dataclass(frozen=True)
class Closure:
    name: str                   # 'clasp', 'hinge', 'lever back': the word a refusal uses
    moves: tuple                # names of the bodies that move to open
    path: tuple = ()            # joints.Motion, one after another, 0 = shut
    pressed: tuple = ()         # (name, solid) while the finger presses or the spring is bent
    holds: str = ''             # 'undercut' | 'thread' | 'friction' | 'pin'
    spring: Spring | None = None
    thread: Thread | None = None


@dataclass(frozen=True)
class Pin:
    """A pin that is put in at the bench. way: along the pin, the way it comes OUT. formed: the end that is made after
    it is in ('out' or 'in' end of the way), else ''."""
    name: str
    way: tuple
    formed: str = ''


def check(metal, order, assembly=None, findings=()) -> tuple[list[str], list[str]]:
    """(why a closure of this piece does not work, what the sheet says of it)."""
    return [], []
