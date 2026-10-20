"""Ring frame of a decoded training pair (analysis/pairs/scripts_figurative/out/<label>_probe.json):
arc length s on the ID circle from the head, axial w from the band middle, height h above the ID."""
import json
import math
from pathlib import Path

import numpy as np

PROBES = Path(__file__).resolve().parents[1] / 'pairs' / 'scripts_figurative' / 'out'


class RingFrame:
    def __init__(self, label, mesh):
        P = json.loads((PROBES / f'{label}_probe.json').read_text())
        self.ax = P['axis']
        self.o = [i for i in range(3) if i != self.ax]
        self.c = np.array(P['hole_centre'])
        self.ID = P['ID_inscribed']
        ha = math.radians(P['head_angle_deg'])
        self.hd = np.array([math.cos(ha), math.sin(ha)])
        self.pd = np.array([-self.hd[1], self.hd[0]])
        self.wmid = (mesh.bounds[0, self.ax] + mesh.bounds[1, self.ax]) / 2

    def swh(self, pts):
        pts = np.atleast_2d(pts)
        rel = pts[:, self.o] - self.c
        u, v = rel @ self.hd, rel @ self.pd
        return np.arctan2(v, u) * self.ID / 2, pts[:, self.ax] - self.wmid, np.hypot(u, v) - self.ID / 2

    def radial(self, pts):
        """Unit outward radial direction (in 3D) at each point."""
        pts = np.atleast_2d(pts)
        r = np.zeros_like(pts)
        r[:, self.o] = pts[:, self.o] - self.c
        return r / np.linalg.norm(r, axis=1, keepdims=True)
