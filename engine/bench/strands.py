"""Twisted wire, beaded wire and granules for bench.wires.solid.

    rope = Twisted('rope', points, diameter=.62)              # points: (s, v) mm on the chart, as for wires.Wire
    beads = Beaded('beads', points, diameter=.6)
    grain = granules('grain', [(0, 0), (1, 0)], on=.62)       # on: height of the metal they sit on, centred on the chart

A line whose two ends are one place in space (a rim round a bangle, a ring round a hole) closes without a seam: the
twist or the bead count is rounded to come out even.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from castability import THRESHOLDS
from lattice import GAUGES

from .wires import Path, Wire

WIRE_MIN = THRESHOLDS['wire']['warn']     # 0.25 mm, CONVENTIONS §4
GRANULE_MIN = 0.4                         # design_vocabulary/techniques.yaml granulation, milgrain: smaller does not cast
GROOVE_FILLET = 0.05                      # mm, one print layer (castability print_min_feature): more fills the grooves
STRAND, STRAND_OFF, TWIST = 0.55, 0.225, 3.0    # x the rope's diameter, as in lattice.rope
BEAD_OVERLAP = 0.05                       # mm between neighbours, techniques.yaml milgrain
CORE = 0.5                                # x the bead, techniques.yaml milgrain ridge_height_over_bead
SINK = 0.1                                # mm a granule sits in its carrier, design_grammar/grammar.yaml weld


@dataclass(frozen=True)
class _RoundLine:
    name: str
    points: object
    diameter: float = GAUGES['outline']   # mm over all
    lift: object = 0.0
    smooth: float | None = 0.004          # as for Wire

    def __post_init__(self):
        smallest = self.smallest
        if self.diameter < smallest - 1e-9:
            raise ValueError(f'{self.name}: {self.diameter} mm over all is too thin to cast, at least {smallest:.2f} mm')

    @property
    def smallest(self) -> float:
        raise NotImplementedError

    @property
    def line(self) -> Wire:
        return Wire(self.name, self.points, self.diameter, self.diameter, self.lift, self.smooth)

    def curve(self) -> np.ndarray:
        """The envelope, for look.wires_over."""
        return self.line.curve()

    def _middle(self, chart) -> tuple[Path, np.ndarray, bool]:
        """The middle line, the length along it at each sample, and whether it closes on itself."""
        middle, = self.line.paths(chart)
        along = np.r_[0, np.cumsum(np.linalg.norm(np.diff(middle.xyz, axis=0), axis=1))]
        return middle, along, bool(np.linalg.norm(middle.xyz[0] - middle.xyz[-1]) < 1e-6)


@dataclass(frozen=True)
class Twisted(_RoundLine):
    """Two or three round strands turned round each other, `diameter` over all."""
    strands: int = 2

    def __post_init__(self):
        super().__post_init__()
        if self.strands not in (2, 3):
            raise ValueError(f'{self.name}: {self.strands} strands, a twisted wire has 2 or 3')

    @property
    def smallest(self) -> float:
        return WIRE_MIN / STRAND

    def paths(self, chart) -> list[Path]:
        middle, along, closed = self._middle(chart)
        turns = along[-1] / (TWIST * self.diameter)
        turns = max(1, round(turns)) if closed else turns
        t = np.gradient(middle.xyz, axis=0)
        side = np.cross(t / np.linalg.norm(t, axis=1, keepdims=True), middle.up)
        half = np.full(len(along), STRAND * self.diameter / 2)
        out = []
        for k in range(self.strands):
            a = 2 * np.pi * (turns * along / along[-1] + k / self.strands)[:, None]
            out_of_middle = np.cos(a) * middle.up + np.sin(a) * side
            out.append(Path(middle.xyz + STRAND_OFF * self.diameter * out_of_middle, out_of_middle, half, half, 2.0,
                            GROOVE_FILLET))
        return out


@dataclass(frozen=True)
class Beaded(_RoundLine):
    """A row of beads of `diameter` on a core wire."""

    @property
    def smallest(self) -> float:
        return GRANULE_MIN

    def paths(self, chart) -> list[Path]:
        middle, along, closed = self._middle(chart)
        gaps = max(1, round(along[-1] / (self.diameter - BEAD_OVERLAP)))
        at = np.searchsorted(along, np.linspace(0, along[-1], gaps + 1)[:-1 if closed else None] - 1e-9)
        core = np.full(len(along), max(CORE * self.diameter, WIRE_MIN) / 2)
        bead = np.full(len(at), self.diameter / 2)
        return [Path(middle.xyz, middle.up, core, core, 2.0),
                Path(middle.xyz[at], middle.up[at], bead, bead, 2.0, GROOVE_FILLET)]


@dataclass(frozen=True)
class Dots:
    """Round metal of `diameter` at each place (s, v), `lift` mm above the chart. Dense places make a plate. `fillet` rounds
    the corner to the wires and dots before it, never between its own: `part_library.granules.packed` does that."""
    name: str
    places: object
    diameter: float
    lift: float = 0.0
    fillet: float = GROOVE_FILLET

    def paths(self, chart) -> list[Path]:
        s, v = np.asarray(self.places, float).reshape(-1, 2).T
        half = np.full(len(s), self.diameter / 2)
        return [Path(chart.place(s, v, self.lift), chart.normal(s, v), half, half, 2.0, self.fillet)]


def granules(name: str, places, on: float, diameter: float = GAUGES['milgrain'], sink: float = SINK) -> Dots:
    """Granules standing on metal of height `on` centred on the chart, sunk into it by `sink`. Packed ones: `part_library.granules.packed`."""
    if diameter < GRANULE_MIN:
        raise ValueError(f'{name}: granules of {diameter} mm do not cast, at least {GRANULE_MIN} mm')
    if on < WIRE_MIN:
        raise ValueError(f'{name}: the metal under the granules is {on} mm high, at least {WIRE_MIN} mm')
    return Dots(name, places, diameter, on / 2 + diameter / 2 - sink)
