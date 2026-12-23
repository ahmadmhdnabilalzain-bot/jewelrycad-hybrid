"""Which bead places to use, for every layout that sets beads: an assignment problem, solved exactly (scipy milp).

A stone is held by at least LEAST beads with no bare arc over ARC_DEG (inside quality.STONE['hold_gap_deg']). Places
that cannot both take a bead exclude each other. Fewest beads wins, so shared ones are preferred; a stone that no
choice can hold is dropped, as few as possible. The same input gives the same choice."""
from __future__ import annotations

import math

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import csr_matrix

ARC_DEG = 145.0      # a few degrees inside the gate
LEAST = 3
NODE_LIMIT = 2000    # a node count, not a clock: the same input stops at the same place
DROP = 10_000.0      # a stone left unheld outweighs any number of beads


def choose(holds: list, conflicts: list, places: int, fixed: list | None = None) -> tuple[set, np.ndarray]:
    """holds: per stone, (place, its direction round the stone in radians) for every place that reaches it.
    conflicts: pairs of places. fixed: per stone, directions of beads that stand already. -> (places used, stones that
    cannot be held)."""
    n, m = places, len(holds)
    fixed = fixed or [[] for _ in holds]
    rows, cols, vals, low, high = [], [], [], [], []

    def row(entries, lo, hi):
        for c, v in entries:
            rows.append(len(low))
            cols.append(c)
            vals.append(v)
        low.append(lo)
        high.append(hi)

    arc = math.radians(ARC_DEG)
    for s, (mine, standing) in enumerate(zip(holds, fixed)):
        drop = n + s
        row([(p, 1) for p, _ in mine] + [(drop, LEAST)], LEAST - len(standing), np.inf)
        # every arc of ARC_DEG that begins just past a bead direction holds a bead (or the stone is dropped)
        for start in sorted({t for _, t in mine} | set(standing)):
            within = lambda t: 1e-9 < (t - start) % (2 * math.pi) <= arc
            if not any(within(t) for t in standing):
                row([(p, 1) for p, t in mine if within(t)] + [(drop, 1)], 1, np.inf)
    for a, b in conflicts:
        row([(a, 1), (b, 1)], 0, 1)
    A = csr_matrix((vals, (rows, cols)), shape=(len(low), n + m))
    cost = np.r_[np.ones(n), np.full(m, DROP)]
    found = milp(cost, constraints=LinearConstraint(A, low, high), integrality=np.ones(n + m), bounds=Bounds(0, 1),
                 options={"node_limit": NODE_LIMIT})
    if found.x is None:
        raise RuntimeError(f"bead choice for {m} stones over {n} places: no answer within {NODE_LIMIT} nodes: {found.message}")
    x = found.x > 0.5
    return set(np.flatnonzero(x[:n]).tolist()), x[n:]
