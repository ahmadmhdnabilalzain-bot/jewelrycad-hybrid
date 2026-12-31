"""Track H (issue #295, analysis/FULL_CAD.md): reimagine the piece like a senior designer.

The founder (ledger #60): the Tripo sketch carries "30 to 40% of the shape", "the rest is just random lines"; a
designer "can reimagine the piece, even if the image is not perfect ... how the curve looks around the finger, how
sharp the surface and smooth it is". This module turns the reading (DesignSpec) and the measured sketch
(engine/cad/fit.py) into a COMPLETE design intent:

- every element (shank and its arms, head, settings, halo, gallery, ornaments) with its builder template and
  parameters, and the band's curve around the finger (W, T, axial offset per angle, per arm);
- the hidden sides (gallery, light holes, sizing segment, under-halo frames) the photo never shows;
- how parts meet (shoulder blend, fork, cup sink, weld) and which edges are crisp and which surfaces flow;
- every stone in a real place (StonePlacement-compatible), the count from the reading, the layout from the sketch
  where it agrees, the designer's packing everywhere else;
- per decision, what the photo showed, what the sketch gave and what was decided and why (`report`).

Proportions come from the designer files, never from the sketch's surface: `recommend.recommend` (CONVENTIONS and
proportions.yaml, every value with its rule and source), `knowledge/design_grammar/grammar.yaml` (templates, joints,
hidden construction, surfaces, from analysis/pairs) and `knowledge/design_grammar/rings.json` (the designer rings
measured by tools/design_grammar_learn.py with fit's own measurement: curves around the finger, head proportions).

Output contract for track A (engine/cad/plan.py): `DesignIntent.regions()` lists one region per element in the
`Component.fit(ref, region)` shape (`{"role", "element", "template", "params", "path", "stones", ...}`), and
`DesignIntent.placements()` gives every stone as a `cad.types.StonePlacement`. Frame: cad.types.FRAME.

    it = design_intent(spec, fit_result, id_mm=17.32, karat=18)
    it.regions(); it.placements(); it.to_dict(); it.report
"""
from __future__ import annotations

import json
import itertools
import math
import re
from dataclasses import asdict, dataclass, field
from functools import lru_cache
from pathlib import Path

import numpy as np
import yaml

import seat_rules as SR

from cad import band_field, categories, coverage, end_heads as EH, row_head as RH, rows as RW
from cad import heads as H
from cad import reading_heads, side_stones
from cad import shank_crossover as SX
from cad import shank_designs as SD
from cad import shank_types as ST
from cad.types import PlanGap

ROOT = Path(__file__).resolve().parents[2]
GRAMMAR = ROOT / "knowledge" / "design_grammar" / "grammar.yaml"
RINGS = ROOT / "knowledge" / "design_grammar" / "rings.json"
ANGLES = list(range(0, 181, 5))
CUT = "knowledge/expert/gems_settings/cut_proportions.csv"
# pavilion and crown depth over the stone width (round: GIA excellent pavilion 41.2 deg, crown 34 deg, table 57 %)
PAVILION = {"round": 0.44, "oval": 0.43, "pear": 0.43, "marquise": 0.43, "heart": 0.43, "cushion": 0.46,
            "princess": 0.52, "radiant": 0.47, "emerald": 0.42, "asscher": 0.45, "baguette": 0.35, "trillion": 0.4,
            "cabochon": 0.0}
CROWN = {"princess": 0.10, "emerald": 0.10, "asscher": 0.10, "baguette": 0.08, "cabochon": 0.4}
LENGTH_RATIO = {"oval": 1.4, "pear": 1.6, "marquise": 2.0, "emerald": 1.4, "cushion": 1.15, "radiant": 1.3,
                "baguette": 2.5}
OUTLINE_POWER = {"round": 2.0, "oval": 2.0, "cushion": 3.5, "princess": 8.0, "asscher": 8.0, "emerald": 8.0,
                 "radiant": 6.0}
SKETCH_BAND_W = (0.6, 1.7)   # a sketch's bottom W this far from the designer's is still the photo's band
SKETCH_BAND_T = (0.7, 1.6)   # T is where Tripo lumps (W2's rope read 1.96x): a tighter window
ORIENT_TURN_DEG = {"kite": 45.0}  # a stone's turn about its table normal by DesignSpec orientation
THIN_STOCK_W_MAX = 1.62      # CONV §2 / recommend.FAMILY['thin']: the widest designer stock half-shank
SKETCH_TOP_MAX = 0.85        # x ID: a sketch head top above this is a Tripo spike, not the photo's head
SOLITAIRE_STONE_MM = 5.0  # a centre this wide is solitaire-class: its shank is the classic one
SOLITAIRE_T = (1.7, 2.1)  # CONV §2 classic/solitaire shank bottom T
SKETCH_MIN_SHARE = 0.6  # the sketch's stone layout is used when it shows at least this share of the reading's count
SKETCH_PULL = 0.5       # how far a designer slot moves toward the sketch's matched stone
SKETCH_MISFIT = 0.6     # sketch stones whose best layout fit is off by more than this x stone width are ignored
ENVELOPE_ASPECT = 1.25  # a sketch head this much longer across (X) than along (Y) lays a cluster across


# ---------------------------------------------------------------------------------------------------------
# Data
# ---------------------------------------------------------------------------------------------------------

@dataclass
class Decision:
    """One decision with its evidence: what the photo (reading) showed, what the sketch (fit) gave, the
    designer's value, what was decided and why."""
    decided: object
    by: str              # reading | sketch | designer | rule | customer
    why: str
    source: str = ""
    photo: object = None
    sketch: object = None
    designer: object = None


@dataclass
class Element:
    name: str
    role: str            # cad.types.ROLES
    template: str        # grammar / taxonomy id: shank.split, head.halo, ornament.rope, ...
    component: str       # the track that builds it: shanks | heads | ornaments | sculpt
    params: dict = field(default_factory=dict)
    path: dict | None = None      # around the finger: theta (deg), w, t, y, r_in per sample (FRAME)
    surface: dict = field(default_factory=dict)
    hidden: list = field(default_factory=list)
    decisions: dict = field(default_factory=dict)
    covers: list = field(default_factory=list)   # the reading's fields this element answers (cad.coverage keys)


@dataclass
class Joint:
    a: str
    b: str
    kind: str            # grammar.yaml joints
    theta_deg: float | None = None
    params: dict = field(default_factory=dict)
    source: str = ""


@dataclass
class StoneIntent:
    shape: str
    size_mm: tuple
    position: tuple
    direction: tuple
    setting: str
    part: str
    group: int
    x_axis: tuple | None = None
    source: str = "designer"     # designer | sketch | sketch+designer | mirror

    def placement(self):
        from cad.types import SETTINGS, StonePlacement
        setting = self.setting if self.setting in SETTINGS else "prong"
        return StonePlacement(self.shape, self.size_mm, self.position, self.direction, setting, self.x_axis,
                              "diamond", self.part)


@dataclass
class DesignIntent:
    piece: str
    id_mm: float | None                          # the finger hole; None for a piece not worn on a finger
    karat: int
    metal: str
    symmetry: str
    elements: list = field(default_factory=list)
    joints: list = field(default_factory=list)
    stones: list = field(default_factory=list)
    expect: dict = field(default_factory=dict)   # the measurements the built piece must show (fit's terms)
    report: list = field(default_factory=list)   # per element: photo shows / sketch gave / intent decided
    notes: list = field(default_factory=list)
    sides: dict = field(default_factory=dict)    # the hidden sides: back, underside, gallery, joins (complete_sides)
    archetype: str = ""                          # recommend.archetype after statement_archetype: the designer family
    counts: list = field(default_factory=list)   # per stone group: read, asked, laid (cad.coverage.counts)
    missing: list = field(default_factory=list)  # what the reading names and nothing here builds: cad.plan refuses it
    category: str = "ring"                       # design_spec.CATEGORIES: which builder of cad.categories builds it
    cast_bodies: int = 1                         # the separate cast solids of the finished design

    @property
    def expected_stones(self) -> int:
        """The stones the finished piece is graded on: the reading's own counts, never the number laid."""
        return sum(c["asked"] for c in self.counts)

    def element(self, name: str) -> Element:
        return next(e for e in self.elements if e.name == name)

    def regions(self) -> list[dict]:
        """One region per element for track A's plan: the Component.fit(ref, region) input."""
        out = []
        for e in self.elements:
            out.append({"role": e.role, "element": e.name, "template": e.template, "component": e.component,
                        "params": e.params, "path": e.path, "surface": e.surface, "hidden": e.hidden,
                        "stones": [asdict(s) for s in self.stones if s.part == e.name],
                        "joints": [asdict(j) for j in self.joints if e.name in (j.a, j.b)]})
        return out

    def placements(self) -> list:
        return [s.placement() for s in self.stones]

    def to_dict(self) -> dict:
        return _jsonable({**asdict(self), "expected_stones": self.expected_stones})

    def to_json(self, **kw) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False, **kw)


def _jsonable(o):
    if isinstance(o, dict):
        return {str(k): _jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_jsonable(v) for v in o]
    if isinstance(o, (float, np.floating)):
        return None if not math.isfinite(float(o)) else round(float(o), 4)
    if isinstance(o, np.integer):
        return int(o)
    if hasattr(o, "value") and hasattr(o, "rule"):  # recommend.Value
        return _jsonable(o.value)
    return o


# ---------------------------------------------------------------------------------------------------------
# Designer knowledge
# ---------------------------------------------------------------------------------------------------------

@lru_cache(maxsize=None)
def grammar() -> dict:
    return yaml.safe_load(GRAMMAR.read_text(encoding="utf-8"))


@lru_cache(maxsize=None)
def rings() -> dict:
    return json.loads(RINGS.read_text()) if RINGS.exists() else {}


def exemplars(archetype: str, spec=None) -> dict:
    """The designer rings of this archetype (rings.json); the same head style counts double."""
    out = {}
    hs = spec.head.style if spec is not None and spec.head else None
    for k, r in rings().items():
        s = r.get("spec") or {}
        if s.get("archetype") == archetype or (hs and s.get("head") == hs):
            out[k] = r
    return out


def _interp(points, a):
    xs, ys = zip(*points)
    return float(np.interp(a, xs, ys))


def curve_template(archetype: str, spec=None) -> dict:
    """W(θ)/W_bottom and T(θ)/T_bottom from 0 (head) to 180 (bottom): the median of the designer rings of this
    archetype when rings.json has some (outside their head sectors, where the curve is the band's), else the
    grammar's documented curve."""
    g = grammar()["curves"]
    name = g["by_archetype"].get(archetype, "uniform")
    base = g[name]
    w = [_interp(base["w"], a) for a in ANGLES]
    t = [_interp(base["t"], a) for a in ANGLES]
    ex = {k: r for k, r in exemplars(archetype, spec).items() if r.get("curve")}
    src = f"grammar.yaml curves.{name} ({', '.join(base['source'])})"
    if ex:
        W, T = [], []
        for r in ex.values():
            c = {p["theta"]: p for p in r["curve"]}
            th = sorted(c)
            head = max(r["head"]["left_deg"], r["head"]["right_deg"])
            wr = [np.interp(a, th, [c[x]["w_rel"] if c[x]["w_rel"] is not None else np.nan for x in th]) for a in ANGLES]
            tr = [np.interp(a, th, [c[x]["t_rel"] if c[x]["t_rel"] is not None else np.nan for x in th]) for a in ANGLES]
            # under the head the designer's band is hidden in the head; keep the documented curve there
            W.append([v if a > head else np.nan for a, v in zip(ANGLES, wr)])
            T.append([v if a > head else np.nan for a, v in zip(ANGLES, tr)])
        mw, mt = np.nanmedian(np.array(W, float), 0), np.nanmedian(np.array(T, float), 0)
        w = [float(np.clip(m, 0.4, 4.0)) if np.isfinite(m) else d for m, d in zip(mw, w)]
        t = [float(np.clip(m, 0.4, 3.0)) if np.isfinite(m) else d for m, d in zip(mt, t)]
        src = f"rings.json median of {sorted(ex)} outside their heads; {src} under the head"
    return {"name": name, "w_rel": w, "t_rel": t, "source": src}


def train_top_max(archetype: str, spec=None) -> float:
    """The highest head top over the ID among the training rings of this archetype (rings.json, never the blind
    designer files); with fewer than two such rings, no cap (SKETCH_TOP_MAX)."""
    tops = [r["head"]["top_id"] for r in exemplars(archetype, spec).values()]
    return max(tops) if len(tops) >= 2 else SKETCH_TOP_MAX


def train_w_max(archetype: str, spec=None) -> float | None:
    """The widest bottom band over the ID among the training rings of this archetype (rings.json); None with fewer
    than two."""
    ws = [r["bottom"]["w_id"] for r in exemplars(archetype, spec).values()]
    return max(ws) if len(ws) >= 2 else None


def head_proportions(archetype: str, spec=None) -> dict:
    ex = exemplars(archetype, spec)
    if not ex:
        return {}
    h = np.array([[r["head"]["top_id"], r["head"]["x_id"], r["head"]["y_id"]] for r in ex.values()], float)
    m = np.nanmedian(h, 0)
    return {"top_id": float(m[0]), "x_id": float(m[1]), "y_id": float(m[2]), "from": sorted(ex)}


# ---------------------------------------------------------------------------------------------------------
# Small geometry helpers
# ---------------------------------------------------------------------------------------------------------

def _radial(theta_deg):
    a = math.radians(theta_deg)
    return np.array([math.sin(a), 0.0, math.cos(a)])


def _outline(shape: str, a: float, b: float, n: int) -> np.ndarray:
    """n points evenly spaced by arc length on a superellipse of semi-axes a (u) and b (v), starting on +v."""
    p = OUTLINE_POWER.get(shape, 2.0)
    t = np.linspace(0, 2 * math.pi, 2000, endpoint=False)
    c, s = np.cos(t), np.sin(t)
    pts = np.c_[a * np.sign(s) * np.abs(s) ** (2 / p), b * np.sign(c) * np.abs(c) ** (2 / p)]
    seg = np.linalg.norm(np.diff(np.r_[pts, pts[:1]], axis=0), axis=1)
    cum = np.r_[0, np.cumsum(seg)]
    want = np.arange(n) * cum[-1] / n
    return np.c_[np.interp(want, cum, np.r_[pts[:, 0], pts[0, 0]]), np.interp(want, cum, np.r_[pts[:, 1], pts[0, 1]])]


def _perimeter(shape: str, a: float, b: float) -> float:
    p = _outline(shape, a, b, 400)
    return float(np.linalg.norm(np.diff(np.r_[p, p[:1]], axis=0), axis=1).sum())


CLUSTER_ROWS = {3: [1, 2], 4: [1, 2, 1], 5: [1, 3, 1], 6: [2, 2, 2], 7: [2, 3, 2], 8: [1, 2, 2, 2, 1],
                9: [1, 2, 3, 2, 1], 10: [1, 2, 4, 2, 1], 11: [1, 2, 2, 1, 2, 2, 1], 12: [1, 2, 3, 3, 2, 1],
                13: [1, 2, 3, 1, 3, 2, 1], 14: [1, 2, 3, 2, 3, 2, 1], 15: [1, 2, 3, 3, 3, 2, 1]}


CLUSTER_ASPECT = 1.6  # length / width of a packed cluster's marquise outline when nothing says otherwise


def _diamond_rows(n: int, max_rows: int = 9):
    """Every row-count sequence of n stones whose widths rise then fall a stone at a time (a row as wide as its
    neighbour nests half a stone over), or end in a single tip stone set on the middle of a row of 3."""
    out = []

    def grow(seq, left, falling):
        if left == 0:
            out.append(tuple(seq))
            return
        if len(seq) >= max_rows:
            return
        last = seq[-1]
        tip_out = [1] if last == 3 and left == 1 else []  # a last single stone set on the middle of a row of 3
        tip_in = [3] if seq == [1] else []  # a first single stone on the middle of a row of 3
        for c in (last + 1, last, last - 1, *tip_out, *tip_in):
            if c < 1 or c > left or (falling and c > last):
                continue
            grow(seq + [c], left - c, falling or c < last)

    for first in range(1, n + 1):
        grow([first], n - first, False)
    return out


def cluster_slots(n: int, L: float, W: float, gap: float = 0.06, aspect: float = CLUSTER_ASPECT,
                  long_axis: str = "v", mirror: bool = False, max_across: int | None = None) -> tuple[np.ndarray, str]:
    """Designer packing of n stones (L along v, W along u), centred, as (u, v) points. 7 is the rose-gold hex
    rosette (1 + 6, pitch = stone + 0.05-0.07); otherwise the stones are packed edge to edge in a marquise (navette)
    outline about `aspect` long along `long_axis` (v: along the finger; u: along the band): rows across the long
    axis, each row a run of touching stones (pitch stone + gap), a row one stone wider or narrower than its
    neighbour nested half a stone over at 0.866 x (stone + gap); two rows of the same count either nest half a stone
    over or stack straight (pitch stone + gap). Every neighbour pair is `gap` apart. Among the row sequences whose
    widths rise then fall a stone at a time, and at most `max_across` stones across when the reading counts its rows
    (H2: "two rows of 4 stones"): mirror symmetric about the finger's mid-plane first when `mirror`, then
    the length / width within 0.6 of the aspect, the narrowest tips (a marquise, not a triangle), the fewest equal
    rows, symmetric end to end, and the nearest the aspect. (grammar.yaml's 1-2-4-2-1 stacks its 2-rows onto the
    4-row: the old fix opened the cluster x1.15 and left gaps between every stone, W2's ovals reading as a cross.)"""
    if n == 7 and abs(L - W) < 0.15 * W:
        p = W + gap
        ang = np.radians(np.arange(6) * 60 + 30)
        return np.r_[[[0.0, 0.0]], np.c_[p * np.cos(ang), p * np.sin(ang)]], "hex_1_6 (pairs/rg173)"
    sa, sb = (L, W) if long_axis == "v" else (W, L)  # a stone's size along / across the cluster's long axis
    da, db = math.sqrt(3) / 2 * (sa + gap), sb + gap
    best = None
    seqs = _diamond_rows(n)
    if max_across and any(max(r) <= max_across for r in seqs):
        seqs = [r for r in seqs if max(r) <= max_across]
    for rows in seqs:
        eq = [t for t in range(len(rows) - 1) if rows[t] == rows[t + 1]]
        for stack in itertools.product((False, True), repeat=len(eq)):
            stacked = {t for t, st in zip(eq, stack) if st}
            offs, a = [0.0], [0.0]
            for t, (c0, c1) in enumerate(zip(rows, rows[1:])):
                o = offs[-1]
                nest = c1 == c0 and t not in stacked  # equal rows nest half a stone over, toward the axis
                offs.append((o - 0.5 if o > 0 else o + 0.5) if nest else o)
                tip = abs(c1 - c0) == 2  # a single tip stone straight on the middle stone of a row of 3
                a.append(a[-1] + ((sa + gap) if t in stacked or tip else da))
            ab = np.array([(a[r], (offs[r] + j - (c - 1) / 2) * db) for r, c in enumerate(rows) for j in range(c)])
            ab -= (ab.max(0) + ab.min(0)) / 2
            ratio = (np.ptp(ab[:, 0]) + sa) / (np.ptp(ab[:, 1]) + sb)
            uu = ab[:, 1] if long_axis == "v" else ab[:, 0]  # the finger's mid-plane is u = 0
            other = ab[:, 0] if long_axis == "v" else ab[:, 1]
            key = lambda x, y: sorted(zip(np.round(x, 6), np.round(y, 6)))  # noqa: E731
            mirrored = key(uu, other) == key(-uu, other)
            score = (mirror and not mirrored, int(abs(ratio - aspect) / 0.6), max(rows[0], rows[-1]), len(eq),
                     len(stacked), rows[0] + rows[-1], rows != rows[::-1], not mirrored, abs(ratio - aspect))
            if best is None or score < best[0]:
                best = (score, ab, list(rows), len(stacked))
    score, ab, rows, n_stacked = best
    sel = np.c_[ab[:, 1], ab[:, 0]] if long_axis == "v" else ab.copy()  # back to (u, v)
    return sel, (f"packed edge to edge ({gap:.2f} mm) in a marquise outline about {aspect:.2f} long along "
                 f"{'the finger' if long_axis == 'v' else 'the band'}: rows {rows}"
                 + (f", {n_stacked} pair(s) of rows stacked straight" if n_stacked else "")
                 + ("" if not score[7] else ", a row nested half a stone off the axis")
                 + (" (no mirror packing of this count)" if score[0] else ""))


def align(slots: np.ndarray, P: np.ndarray, turns=(0, 90, 180, 270)) -> tuple[np.ndarray, float, float]:
    """The designer layout turned (by each of `turns`, deg) and shifted onto the sketch's stones: per turn, a few
    match-then-translate rounds (the sketch may show only part of the cluster, so its centroid is not the
    cluster's). Returns (slots in the sketch's frame, mean misfit mm, the turn)."""
    best = None
    for ang in turns:
        c, s_ = math.cos(math.radians(ang)), math.sin(math.radians(ang))
        S = slots @ np.array([[c, -s_], [s_, c]]).T
        b0 = int(np.argmin(np.linalg.norm(P - P.mean(0), axis=1)))
        for t in [P.mean(0) - S.mean(0)] + [P[b0] - S[a] for a in range(len(S))]:  # anchor the middle stone anywhere
            for _ in range(6):
                pr = _match(S + t, P)
                t = np.mean([P[b] - S[a] for a, b in pr], axis=0)
            cost = float(np.mean([np.linalg.norm(S[a] + t - P[b]) for a, b in _match(S + t, P)]))
            if best is None or cost < best[1] - 1e-9:
                best = (S + t, cost, float(ang))
    return best


def _match(slots: np.ndarray, pts: np.ndarray) -> list[tuple[int, int]]:
    from scipy.optimize import linear_sum_assignment
    if len(pts) == 0:
        return []
    d = np.linalg.norm(slots[:, None, :] - pts[None, :, :], axis=2)
    r, c = linear_sum_assignment(d)
    return list(zip(r.tolist(), c.tolist()))


# ---------------------------------------------------------------------------------------------------------
# The band around the finger
# ---------------------------------------------------------------------------------------------------------

def _arm_count(fit) -> int:
    if fit is None or not fit.arms:
        return 0
    return max(fit.arms_at(a) for a in range(10, 171, 5))


def _fork_angle(fit) -> float | None:
    """The angle from the head where the sketch's band divides into two arms (largest |θ| with 2+ arms)."""
    if fit is None:
        return None
    best = None
    for side in (+1, -1):
        for a in range(175, 0, -5):
            if fit.arms_at(side * a) >= 2:
                best = max(best or 0, a)
                break
    return best


NUMBER_WORDS = {"two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8}


def reading_count(spec, nouns=("band", "bands", "wire", "wires", "strands", "rows")) -> int | None:
    """A count the reader wrote in words ("four thin pave bands", "each of the four wire bands"): the reading's
    notes and setting details carry what the DesignSpec has no field for."""
    import re
    text = " ".join([spec.notes or ""] + [g.setting_detail or "" for g in spec.stones]).lower()
    pat = r"\b(" + "|".join(list(NUMBER_WORDS) + [r"\d+"]) + r")\s+(?:\w+\s+){0,3}?(" + "|".join(nouns) + r")\b"
    vals = [int(m.group(1)) if m.group(1).isdigit() else NUMBER_WORDS[m.group(1)] for m in re.finditer(pat, text)]
    vals = [v for v in vals if 2 <= v <= 8]
    return max(vals) if vals else None


PAVE_MIN_MM = 0.8      # the smallest melee a fill correction sets
PAVE_WALL_MM = 0.25     # metal each side of a band's pave row (CONV §3 seat wall)
PAVE_CLAW_GAP_MM = 0.25  # between French-set stones: the V claw they share
PAVE_ROW_GAP_MM = 0.1   # between two pave rows across a band: their shared beads
PAVE_PITCH_ADD_MM = 0.05  # pave pitch = stone + 0.05 (CONV §3)
PAVE_SEAT_DROP = 0.15   # a pave stone's girdle under the band's top, x its size: the table just under the surface
GRADE_END = 0.65        # a graduated row's end stones over its largest (rg158: 0.9-1.3 mm in one row)
LOW_CULET_MM = {"flush": 0.3, "low": 0.5}  # a pocketed low head: its culet over the finger (designers run flush heads ~0.3)
SPREAD_MAX_ID = 0.25  # a split's shoulders at most this x ID off centre at the head (W2's rope shoulders ~4 mm)
HEAD_MEDIUM_MM = 1.5  # a "medium" head's top over the physical minimum (the culet just clearing the finger)
PETAL_LINE_STONES = 3      # a flower petal of melee is a line of stones (W1, the founder: "each line is one petal";
PETAL_STONE_OVER_ROW = 0.67  # its stones smaller than the rows (the photo: 3 per petal, the flower ~6 mm)
ROW_WORDS = ("wrap", "spiral", "stacked", "parallel", "rows", "tiers", "layered")
ROW_GAP_OVER_W = 2.5  # open space between a wrap ring's rows over the row width: the W1 photo's four 1.4-1.6 mm
#                       pave rows stand ~4 mm apart (the stack as tall as the ring is wide, ~18 mm), the open
#                       look of a wrap; a split shank's arms sit one width apart (grammar arm_gap_over_w)


SPIRAL_PAVE_DEG = 80.0  # a spiral pass's pave: the visible front, ±80 deg from the top
SPIRAL_WORDS = ("spiral", "coil", "helix", "wrap")
SPIRAL_GAP_OVER_W = 1.6  # a spiral's open space between its passes over the wire width: the W1 photo's five front
#                          lines of 1.6 mm pave in ~18 mm (pitch ~4.2 mm)
FLOWER_STAGGER_DEG = (-15.0, -35.0, 30.0, -35.0, 5.0, 30.0, -20.0)  # one flower per front line, left / right as W1's


def spiral_layout(spec, style: str, arms_n: int) -> bool:
    """A spiral wrap (W1, the founder: "5 petals over 5 lines. Spiral design"): one wire coiling round the finger,
    `arms_n` turns from the top front to the bottom front, so the front shows arms_n + 1 lines; its open ends finish
    at the top and bottom flowers."""
    if arms_n < 2 or style in ("shank.bypass", "shank.plain"):
        return False
    import re
    return bool(re.search(r"\b(" + "|".join(SPIRAL_WORDS) + r")\w*", (spec.notes or "").lower()))


def helix_y(y_top: float, pitch: float, pass_i: int, theta) -> np.ndarray:
    """The spiral's axial place: pass i (0 = top) at the front sits pass_i pitches below the top, and the wire
    drops one pitch per turn (theta in degrees, signed, + toward the next pass)."""
    return y_top - pitch * (pass_i + np.asarray(theta, float) / 360.0)


def rows_layout(spec, style: str, arms_n: int) -> bool:
    """A wrap / stacked ring (W1: "four thin pave bands spiralling around the finger, joined by short vertical bars
    at the back"): its wires stay apart all round the finger, side by side along it, instead of forking out of one
    bottom band (a split shank's arms)."""
    if arms_n < 2 or style in ("shank.bypass", "shank.plain"):
        return False
    import re
    return bool(re.search(r"\b(" + "|".join(ROW_WORDS) + r")\w*", (spec.notes or "").lower()))


def row_width(spec, rec, floor: float) -> float | None:
    """A pave row's width: its stone + 0.2 of metal each side (the seats' walls and beads); None if no row."""
    ds = [min(stone_dims(rec, i, g)) for i, g in enumerate(spec.stones) if g.setting == "pave" and g.arrangement == "row"]
    return round(max(floor, max(ds) + 0.4), 3) if ds else None


def band(spec, rec, fit, archetype: str, report: list, overrides: dict | None = None) -> tuple[list, list, dict]:
    """The shank element(s), their curve around the finger and the band numbers the head and stones need."""
    G = grammar()
    sh = spec.shank
    style = sh.style if sh and sh.style else "shank.plain"
    tmpl = G["shanks"].get(style, G["shanks"]["shank.plain"])
    id_mm = float(rec.size["id_mm"])
    r0 = id_mm / 2
    S = rec.shank
    wb, tb = float(S["width_bottom"]), float(S["thickness_bottom"])
    wt, tt = float(S["width_top"]), float(S["thickness_top"])
    cur = curve_template(archetype, spec)
    # the designer's curve shape, scaled so its ends are recommend's bottom and top sections
    def scale(rel, b, top):
        r0_ = rel[0]
        return [b * (1 + (r - 1) * ((top / b - 1) / (r0_ - 1))) if abs(r0_ - 1) > 0.02 else b * r for r in rel]
    w = scale(cur["w_rel"], wb, wt)
    t = scale(cur["t_rel"], tb, tt)
    floor = float(rec.construction["floors"].value["shank"]) if "floors" in rec.construction else 1.0
    t = [max(floor, v) for v in t]
    main = spec.main_stone()
    centre_w = None
    if main is not None and main.role == "centre" and main.arrangement == "single":
        centre_w = float(rec.stones[spec.stones.index(main)]["size"]["width"])
    if centre_w and centre_w >= SOLITAIRE_STONE_MM and tb < SOLITAIRE_T[0]:
        # the pave-shank 0.95-1.2 comes from fashion rings with tiny heads (B_rosegold C12); a solitaire-class
        # centre needs the classic shank's stiffness under it (CONV §2 classic/solitaire bottom T 1.7-2.1)
        k_ = SOLITAIRE_T[0] / tb
        t = [v * k_ for v in t]
        tb, tt = tb * k_, tt * k_
        dec_t = Decision(round(tb, 3), "designer", f"a {centre_w:.1f} mm centre on a {S['thickness_bottom'].value} mm "
                         f"pave band would flex: bottom T raised to {SOLITAIRE_T[0]} (classic/solitaire 1.7-2.1)",
                         "analysis/CONVENTIONS.md §2", designer=list(SOLITAIRE_T))
    else:
        dec_t = None
    dec = {
        "bottom_section": Decision(f"{wb:.2f} W x {tb:.2f} T", "designer", S["width_bottom"].rule + "; " +
                                   S["thickness_bottom"].rule, S["width_bottom"].source,
                                   photo=f"{sh.width_class if sh else '?'} {sh.profile if sh else ''}",
                                   sketch=(f"{fit.profile.bottom('w'):.2f} W x {fit.profile.bottom('t'):.2f} T"
                                           if fit else None)),
        "curve": Decision(cur["name"], "designer", "W and T around the finger follow the designer rings of the "
                          f"'{archetype}' archetype", cur["source"]),
        "edge_round": Decision(float(S["edge_round"]), "designer", S["edge_round"].rule, S["edge_round"].source),
    }
    if dec_t is not None:
        dec["bottom_t"] = dec_t
    # round 1 (blind, analysis/DESIGN_INTENT.md): measured on a bore that is not squashed, the sketch's band section
    # matched the designer's (W 0.1-8 %) where the archetype rule was 27 % narrow: a sketch section inside the
    # designer's plausible range wins, scaled from the sketch's own bore to the order
    if fit is not None and fit.id_mm and (overrides or {}).get("band_section") != "designer":
        k_id = id_mm / fit.id_mm
        # structural minimums stay: a statement head's shank never thins to a wire, a solitaire's T stays classic
        w_min = wb if archetype == "split_pear_cocktail" else 0.0
        t_min = tb if dec_t is not None else floor
        for key, cur_v, lo, hi, vmin in (("w", wb, *SKETCH_BAND_W, w_min), ("t", tb, *SKETCH_BAND_T, t_min)):
            sv = fit.profile.bottom(key) * k_id
            if not math.isfinite(sv):
                continue
            if key == "w" and S["family"].value == "thin":
                # a thin fashion band is a stock half-shank (CONV §2: 1.28-1.62 on 9/9 rose-gold files); a wider
                # sketch wire is Tripo thickening a wire it cannot resolve (H2: sketch 1.80, designer 1.23)
                sv = min(sv, THIN_STOCK_W_MAX)
            if key == "w" and train_w_max(archetype, spec):
                # never wider than every training ring of the archetype (rings.json; the blind files feed no rule)
                sv = min(sv, max(train_w_max(archetype, spec) * id_mm, cur_v))
            if lo <= sv / cur_v <= hi and max(sv, vmin) != cur_v:
                f_ = max(sv, vmin, floor) / cur_v
                if key == "w":
                    w, wb, wt = [v * f_ for v in w], wb * f_, wt * f_
                else:
                    t, tb, tt = [max(floor, v * f_) for v in t], tb * f_, tt * f_
                dec[f"bottom_{key}_sketch"] = Decision(round(cur_v * f_, 3), "sketch",
                                                       f"the sketch's bottom {key.upper()} {sv:.2f} is inside "
                                                       f"{lo}-{hi} x the designer's {cur_v:.2f}: the photo's own band",
                                                       "DESIGN_INTENT.md round 1", sketch=round(sv, 3),
                                                       designer=round(cur_v, 3))
    if (overrides or {}).get("band_width") == "wide":
        # the judge: the photo's band is wide (H1), the build's medium: the designers' wide band, domed (a wide flat
        # strip reads as a plate), widening into the head (fit_flare, once the head is placed)
        f_ = max(1.0, WIDE_OVER_ID * id_mm / wb)
        w, wb, wt = [v * f_ for v in w], wb * f_, wt * f_
        dec["band_width"] = Decision(round(wb, 3), "compare", f"the judge: a wide band; bottom W {wb:.2f} "
                                     f"({WIDE_OVER_ID} x ID), D-domed, widening into the head",
                                     "shank.FAMILIES['wide']; engine/cad/compare.py", photo="wide")
    asked = (overrides or {}).get("band")  # the customer's own wish (engine/changes.py)
    if asked:
        # a thinner band stops at the metal's minimum, and a narrower one at the pave row it carries
        def resized(values, bottom, key, least):
            to = asked.get(f"{key}_mm") or bottom * asked.get(key, 1.0)
            f_ = max(to, min(bottom, least)) / bottom
            return [max(min(v, least), v * f_) for v in values], f_
        w, f_w = resized(w, wb, "w", max(floor, row_width(spec, rec, floor) or 0.0))
        t, f_t = resized(t, tb, "t", floor)
        wb, wt, tb, tt = wb * f_w, wt * f_w, tb * f_t, max(floor, tt * f_t)
        dec["band_asked"] = Decision(f"{wb:.2f} W x {tb:.2f} T", "customer", f"the customer asked for {asked}",
                                     "engine/changes.py")
    path = {"theta": ANGLES, "w": [round(v, 3) for v in w], "t": [round(v, 3) for v in t],
            "y": [0.0] * len(ANGLES), "r_in": [r0] * len(ANGLES), "mirror": True}
    elements, joints = [], []
    hidden = list(tmpl.get("hidden", []))
    arms_n = int(tmpl.get("arms", 1))
    sk_arms = _arm_count(fit)
    fork = None
    if style in ("shank.split", "shank.bypass") or (sh and sh.open and style != "shank.plain"):
        lo, hi = tmpl.get("fork_deg", [40, 75]) if style == "shank.split" else (40, 90)
        sk = _fork_angle(fit)
        if sk is not None and lo <= sk <= hi + 20:
            fork, by, why = float(min(sk, hi)), "sketch", f"the sketch forks at {sk} deg, inside the designer range {lo}-{hi}"
        else:
            fork, by, why = float((lo + hi) / 2), "designer", (f"the sketch's fork ({sk}) is outside {lo}-{hi} deg" if sk
                                                                else "no fork in the sketch") + "; the range's middle"
        dec["fork_deg"] = Decision(fork, by, why, f"grammar.yaml shanks.{style}", photo=style, sketch=sk,
                                   designer=[lo, hi])
    said = reading_count(spec) if style in ("shank.split", "shank.bypass", "shank.wrap", "shank.wire_bundle") else None
    if said:
        arms_n, by, why = said, "reading", f"the reader counted {said} wires/bands"
    elif tmpl.get("arms_from_reading") and sk_arms >= 2:
        arms_n, by, why = sk_arms, "sketch", f"the sketch shows {sk_arms} wires"
    else:
        by, why = "designer", f"{style}: {arms_n} wire(s) by the template"
    if said and sk_arms and sk_arms != said:
        why += f"; the sketch shows {sk_arms}: the photo wins"
    dec["arms"] = Decision(arms_n, by, why, f"grammar.yaml shanks.{style}", photo=said or style, sketch=sk_arms)
    spiral = spiral_layout(spec, style, arms_n)
    rows = rows_layout(spec, style, arms_n) and not spiral
    ov = overrides or {}
    if ov.get("layout") in ("spiral", "rows", "split", "single"):  # the photo-vs-CAD judge's correction wins
        lay = ov["layout"]
        arms_n = int(ov["turns"]) if lay == "spiral" else 1 if lay == "single" else int(ov.get("arms") or arms_n)
        spiral, rows = lay == "spiral", lay == "rows"
        dec["arms"] = Decision(arms_n, "compare", f"the photo-vs-CAD judge: {lay}, "
                               + (f"{arms_n + 1} lines across the front" if spiral else f"{arms_n} line(s)"),
                               "engine/cad/compare.py", photo=lay)
    bypass = (style == "shank.bypass" or ov.get("layout") == "bypass") and not spiral and not rows
    if bypass:
        # a bypass (cad.shanks): two lines across the front frame an eye the head sits in (H2), one line is a band
        # whose shoulders meet the head offset (H6's twist). fit_bypass sizes both to the head once it is placed.
        from cad import shanks as SH
        lines = int(ov.get("arms") or arms_n) if ov.get("layout") == "bypass" else arms_n
        kind = "eye" if lines >= 2 else "twist"
        fork = None
        dec.pop("fork_deg", None)
        dec["layout"] = Decision(kind, "compare" if ov.get("layout") == "bypass" else "reading",
                                 f"a bypass with {lines} line(s) across the front: "
                                 + ("two passes framing an eye, each tip sweeping into the other pass" if kind == "eye"
                                    else "the shoulders meet the head offset along the finger"),
                                 "engine/cad/shanks.py", photo=style)
        params = {**rec.shank_kwargs(), "thickness_bottom": round(tb, 3), "thickness_top": round(tt, 3), "style": style,
                  "layout": kind, "profile": sh.profile if sh else None}
        if kind == "twist":
            params.update(twist_mm=round(TWIST_OVER_W * wt, 3), twist_deg=15.0, fade_deg=TWIST_FADE_DEG)
            path = {**path, "y": [round(float(v), 4) for v in SH.twist_y(ANGLES, params["twist_mm"], 15.0, TWIST_FADE_DEG)],
                    "mirror": "anti"}
        else:
            params.update(eye_open=3.0, eye_deg=35.0)
        elements.append(Element("shank", "shank", style, "shanks", params=params, path=path,
                                surface=_surface("shank", S), hidden=hidden, decisions=dec))
        if kind == "eye":
            elements.append(Element("arm_1", "shank", "shank.bypass.arm", "shanks",
                                    params={"wire_w": round(wt, 3), "wire_t": round(tt, 3), "layout": "eye"},
                                    path=SH.eye_strand(id_mm, wb, tb, wt, tt, 3.0, 35.0), surface=_surface("shank", S)))
    elif style == "shank.crossover":
        fork, arms_n = None, 2
        dec.pop("fork_deg", None)
        half = round(SX.strand_width(wb), 3)
        elements.append(Element("shank", "shank", style, "shanks",
                                params={**rec.shank_kwargs(), "thickness_bottom": round(tb, 3), "thickness_top": round(tt, 3),
                                        "style": style, "arms": arms_n, "layout": SX.LAYOUT, "band_w": round(wb, 3),
                                        "profile": sh.profile if sh else None},
                                path=path, surface=_surface("shank", S), hidden=hidden, decisions=dec))
        for i, strand in enumerate(SX.strand_paths(path, wb, half, SX.CROSS_DEG[0])):
            elements.append(Element(f"arm_{i + 1}", "shank", f"{style}.arm", "shanks",
                                    params={"wire_w": strand["w"][0], "wire_t": round(tb, 3), "layout": SX.LAYOUT,
                                            "offset_at_head": strand["y"][0]},
                                    path=strand, surface=_surface("shank", S)))
    elif arms_n == 1:
        elements.append(Element("shank", "shank", style, "shanks",
                                params={**rec.shank_kwargs(), "thickness_bottom": round(tb, 3), "thickness_top": round(tt, 3), "style": style,
                                        "profile": "profile.knife_edge" if style == "shank.knife_edge" else
                                        sh.profile if sh else None},
                                path=path, surface=_surface("shank", S), hidden=hidden, decisions=dec))
    elif spiral:
        # one wire coiling arms_n turns: arms_n + 1 passes across the front, each its own element from -180 to
        # +180 deg (the first from its top flower, the last to its bottom flower), meeting the next at the back
        aw = row_width(spec, rec, floor) or max(floor, float(tmpl.get("arm_w_over_bottom_w", 0.55)) * wb)
        n_pass = arms_n + 1
        pitch = round(aw * (1 + SPIRAL_GAP_OVER_W), 3)
        y_top = pitch * (n_pass - 1) / 2
        stag = [FLOWER_STAGGER_DEG[k % len(FLOWER_STAGGER_DEG)] for k in range(n_pass)]
        fork, wb, wt = None, aw, aw
        dec.pop("fork_deg", None)
        dec["layout"] = Decision("spiral", "reading", f"the reading describes a spiral wrap ({spec.notes[:80]}...): "
                                 f"{arms_n} turns of a {aw:.2f} wire at pitch {pitch:.2f}, {n_pass} lines across the "
                                 "front, open ends at the top and bottom flowers, bars at the back",
                                 "the founder's review of W1: '5 petals over 5 lines. Spiral design'", photo=style)
        elements.append(Element("shank", "shank", style, "shanks",
                                params={**rec.shank_kwargs(), "thickness_bottom": round(tb, 3), "thickness_top": round(tt, 3),
                                        "style": style, "arms": n_pass, "layout": "spiral", "row_w": aw, "pitch": pitch,
                                        "turns": arms_n, "bars_deg": [180.0, 140.0, -140.0], "profile": sh.profile if sh else None},
                                path=path, surface=_surface("shank", S), hidden=hidden + ["bars between the turns at the back"],
                                decisions=dec))
        for i in range(n_pass):
            lo = stag[0] if i == 0 else -180.0
            hi = stag[-1] if i == n_pass - 1 else 180.0
            th = [float(a) for a in np.arange(lo, hi + 1e-6, 5.0)]
            if th[-1] < hi:
                th.append(hi)
            ys = [round(float(v), 4) for v in helix_y(y_top, pitch, i, th)]
            elements.append(Element(f"arm_{i + 1}", "shank", f"{style}.arm", "shanks",
                                    params={"wire_w": aw, "wire_t": round(tb, 3), "offset_at_head": ys[th.index(min(th, key=abs))],
                                            "layout": "spiral", "pass": i, "flower_deg": stag[i]},
                                    path={"theta": th, "w": [aw] * len(th), "t": [round(tb, 3)] * len(th), "y": ys,
                                          "r_in": [r0] * len(th), "mirror": False},
                                    surface=_surface("shank", S)))
            if i:
                joints.append(Joint(f"arm_{i}", f"arm_{i + 1}", "continuous", 180.0, {},
                                    "one wire: pass i ends where pass i + 1 begins, at the back"))
    elif rows:
        # side by side along the finger all the way round, each as wide as its pave needs, one row width apart,
        # joined by bars at the back (the reading's construction): no fork, no shared bottom band
        aw = row_width(spec, rec, floor) or max(floor, float(tmpl.get("arm_w_over_bottom_w", 0.55)) * wb)
        gap = aw * ROW_GAP_OVER_W
        fork, wb, wt = None, aw, aw
        dec.pop("fork_deg", None)
        dec["layout"] = Decision("rows", "reading", f"the reading describes a wrap / stacked ring ({spec.notes[:80]}...): "
                                 f"{arms_n} rows {aw:.2f} wide, {gap:.2f} apart, bars at the back", "grammar.yaml shanks",
                                 photo=style)
        elements.append(Element("shank", "shank", style, "shanks",
                                params={**rec.shank_kwargs(), "thickness_bottom": round(tb, 3), "thickness_top": round(tt, 3),
                                        "style": style, "arms": arms_n, "layout": "rows", "row_w": aw,
                                        "bars_deg": [180.0, 140.0], "profile": sh.profile if sh else None},
                                path=path, surface=_surface("shank", S), hidden=hidden + ["bars between the rows at the back"],
                                decisions=dec))
        for i in range(arms_n):
            off = round((i - (arms_n - 1) / 2) * (aw + gap), 3)
            elements.append(Element(f"arm_{i + 1}", "shank", f"{style}.arm", "shanks",
                                    params={"wire_w": aw, "wire_t": round(tb, 3), "offset_at_head": off, "layout": "rows"},
                                    path={**path, "y": [off] * len(ANGLES), "w": [aw] * len(ANGLES)},
                                    surface=_surface("shank", S)))
            if i:
                joints.append(Joint(f"arm_{i}", f"arm_{i + 1}", "bar", 180.0, {"bars_deg": [180.0, 140.0]},
                                    "the reading: rows joined at the back"))
    else:
        # the wires share the bottom band below the fork and part toward the head
        gap_mul = float(np.mean(tmpl.get("arm_gap_over_w", [1.0])))
        aw = max(floor, float(tmpl.get("arm_w_over_bottom_w", 0.55)) * wb)
        fork_at = fork if fork is not None else 70.0
        # rope shoulders (W2: "split in two wires each side"): each arm is a slim rope wire, not half the band with a
        # rope laid on it, and the wires part soon after the fork, so an open teardrop shows between them
        rope = style == "shank.split" and any(t_.startswith("twisted_wire") for t_ in spec.techniques)
        if rope:
            aw = max(floor, ROPE_ARM_OD)
        elements.append(Element("shank", "shank", style, "shanks",
                                params={**rec.shank_kwargs(), "thickness_bottom": round(tb, 3), "thickness_top": round(tt, 3), "style": style, "arms": arms_n, "fork_deg": fork_at,
                                        "profile": sh.profile if sh else None},
                                path=path, surface=_surface("shank", S), hidden=hidden, decisions=dec))
        for i in range(arms_n):
            off = (i - (arms_n - 1) / 2) * (aw + gap_mul * wb)
            ys, ws = [], []
            for a, wv in zip(ANGLES, w):
                k = 0.5 - 0.5 * math.cos(math.pi * min(1.0, max(0.0, (fork_at - a) / max(fork_at, 1)))) if a < fork_at else 0.0
                if rope and a < fork_at:  # open by ROPE_OPEN_FRAC of the way to the head, then parallel
                    k = float(_smooth01((fork_at - a) / (ROPE_OPEN_FRAC * fork_at)))
                ys.append(round(off * k, 3))
                ws.append(round(wv if a >= fork_at else (1 - k) * wv + k * aw, 3))
            # a rope wire's carrier is the floor gauge: the rope on its crown is what shows
            ts = [round((1 - k_) * tv + k_ * floor, 3) for tv, k_ in zip(t, [(wv - wn) / max(wv - aw, 1e-9)
                                                                        for wv, wn in zip(w, ws)])] if rope else t
            elements.append(Element(f"arm_{i + 1}", "shank", f"{style}.arm", "shanks",
                                    params={"wire_w": round(aw, 3), "wire_t": round(floor if rope else tb, 3),
                                            "offset_at_head": round(off, 3), **({"rope": True} if rope else {})},
                                    path={**path, "y": ys, "w": ws, "t": ts}, surface=_surface("shank", S)))
            joints.append(Joint("shank", f"arm_{i + 1}", "fork", fork_at, {"inner_radius": G["joints"]["fork"]["inner_radius"]},
                                "grammar.yaml joints.fork"))
    report.append({"element": "shank", "photo": f"{style}, {sh.profile if sh else '?'}, {sh.width_class if sh else '?'}"
                   + (" (open)" if sh and sh.open else ""),
                   "sketch": (f"bottom {fit.profile.bottom('w'):.2f} W x {fit.profile.bottom('t'):.2f} T; "
                              f"{sk_arms} wire(s); fork {_fork_angle(fit)} deg" if fit else "no sketch"),
                   "intent": f"{arms_n} wire(s), bottom {wb:.2f} x {tb:.2f}, head end {wt:.2f} x {tt:.2f}, curve "
                             f"'{cur['name']}'" + (f", fork at {fork:.0f} deg" if fork else ""),
                   "why": dec["curve"].source})
    # the wires fit counts outside the head: a bypass's two ends overlap inside the head sector (H2: 1)
    arms_fit = 1 if style == "shank.bypass" else arms_n
    layout = "spiral" if spiral else "rows" if rows else (elements[0].params.get("layout") if bypass or style == "shank.crossover" else None)
    elements[0].covers += shank_covers(spec, style, layout, arms_n, bool(said or sk_arms >= 2))
    info = {"r0": r0, "wb": wb, "tb": tb, "wt": wt, "tt": tt, "w": w, "t": t, "arms": arms_n, "arms_fit": arms_fit,
            "fork": fork, "floor": floor, "layout": layout, "open_bands": arms_n > 1 or layout is not None}
    return elements, joints, info


ONE_BAND_STYLES = ("shank.plain", "shank.tapered", "shank.reverse_tapered", "shank.knife_edge")


def shank_covers(spec, style: str, layout: str | None, arms: int, counted: bool) -> list[str]:
    """What the built band answers of the reading: its section, and its style only when the band has that shape.
    shank.pave is claimed by the pave set on it (band_stones). counted: the arms come from the photo."""
    from cad.plan import PROFILES
    sh = spec.shank
    out = []
    if sh and sh.profile in PROFILES:
        out.append("shank.profile")
    several = arms > 1 or layout is not None
    if style in ONE_BAND_STYLES or (style in ("shank.split", "shank.bypass", "shank.crossover") and several) or \
            (style == "shank.wire_bundle" and several and counted):
        out.append("shank.style")
    if several:
        out += ["shank.open", "openwork"]
    return out


def _surface(kind: str, S=None) -> dict:
    g = dict(grammar()["surfaces"].get(kind, {}))
    if isinstance(g.get("edge_radius"), dict):  # per shank family: this piece's family, else the classic one
        fam = S["family"].value if S is not None else "classic"
        g["edge_radius"] = float(S["edge_round"]) if S is not None else g["edge_radius"].get(fam, 0.15)
        g["family"] = fam
    return g


# ---------------------------------------------------------------------------------------------------------
# Head
# ---------------------------------------------------------------------------------------------------------

def stone_dims(rec, i: int, g) -> tuple[float, float]:
    sz = rec.stones[i]["size"]
    W = float(sz["width"])
    L = float(sz.get("length") or W)
    if L <= W * 1.02 and g.shape in LENGTH_RATIO:
        L = W * LENGTH_RATIO[g.shape]
    return L, W


BUILT_WITHOUT_MOTIF = ("head.dome_pave", "head.signet_table")  # their builder makes the opening the reading saw
# the claw heads cad.heads.claw_head builds as the reading names them (count, tips, doubled claws); a trellis's crossed
# claws, a tulip's petals, a peg and an illusion plate are their own shapes and stay unclaimed
CLAW_HEADS = {"head.prong_3": {"prongs": 3}, "head.prong_4": {"prongs": 4}, "head.prong_4_claw": {"prongs": 4},
              "head.prong_6": {"prongs": 6}, "head.basket": {}, "head.v_prong": {}, "head.double_claw": {"double": True},
              "head.crown": {"prongs": 8, "double": "alternate"}, "head.compass": {"prongs": 4, "compass": True}}
CROWN_TIPS = 12  # a crown's twelve tips: eight places round the stone, every second one a pair (pairs/ring021)


def open_gallery(spec) -> list[str]:
    """Every claw, halo and cluster head here stands on posts with an open basket under it."""
    return ["head.gallery"] if spec.head and spec.head.gallery == "gallery.open" else []


def claw_params(g, hs: str | None, by_rule: int) -> dict:
    """The claws of a centre stone: the photo's count, else the head style's, else the bench rule's; doubled, on the
    axes or V-tipped as the style says."""
    want = CLAW_HEADS.get(hs or "", {})
    n = g.prongs or want.get("prongs")
    if not n:  # the bench rule's count, on a cut without that head the nearest the trade makes (a trillion's 3)
        n = min(H.CLAW_COUNTS.get(g.shape, (by_rule,)), key=lambda k: abs(k - by_rule))
    if hs == "head.crown" and n == CROWN_TIPS:
        n = want["prongs"]
    if want.get("double") is True and n in (8, 12):  # tips counted on the photo: a pair is one place
        n //= 2
    return {"prongs": int(n), "double": want.get("double", False), "compass": want.get("compass", False),
            "v_tips": hs == "head.v_prong"}


def claw_covers(spec, hs: str | None, claws: dict, rail: bool) -> list[str]:
    """A claw head claims the reading's head style only when it builds that style's claws."""
    want = CLAW_HEADS.get(hs or "")
    out = open_gallery(spec)
    if want is not None and all(claws[k] == v for k, v in want.items()):
        out.append("head.style")
    if rail and spec.head and spec.head.gallery == "gallery.rail":
        out.append("head.gallery")
    return out


def bead_set(g) -> list[str]:
    """A pave group its head sets in shared beads is the reading's bead-set technique."""
    return ["technique:pave.bead_set"] if g.setting == "pave" else []


def cluster_covers(spec, hs: str | None) -> list[str]:
    """A cluster is its own head style, and the leaf or berry motif its stones draw (H2's two rows of four)."""
    drawn = [f"motif:{m}" for m in spec.motifs if "leaf" in m]
    return (["head.style"] if hs == "head.cluster" else []) + drawn


def motif_element(spec, fit, hs, hp, id_mm: float, k_scale: float, overrides, report: list):
    """The openwork motif or the figure of the head: (element, its template, top over the finger, footprint)."""
    hidden = grammar()["heads"]["head.none_openwork"]
    hp = hp or {"top_id": 0.12, "x_id": 0.6, "y_id": 0.5}
    top = hp["top_id"] * id_mm
    outline = None
    if fit is not None and fit.silhouettes.get("head_top", {}).get("outline"):
        outline = np.round(np.asarray(fit.silhouettes["head_top"]["outline"], float) / k_scale, 3).tolist()
    figure = hs == "head.figurative"
    template = hs or "head.none_openwork"
    if not figure and any("butterfly" in m for m in spec.motifs):
        template = "ornament.butterfly"  # plate-walled wings, the band's ends rising into them (cad.ornaments, track E)
    el = Element("motif", "figure" if figure else "ornament", template, "sculpt" if figure else "ornaments",
                 {"motifs": spec.motifs, "techniques": spec.techniques, "frame": hidden["frame"],
                  "outline_top": outline, "top_above_finger": round(top, 3)},
                 None, _surface("motif"), list(hidden["hidden"]),
                 {"outline": Decision("sketch top silhouette" if outline else "designer proportions",
                                      "sketch" if outline else "designer",
                                      "a motif's outline is what the photo shows; its gauges are the designer's",
                                      "grammar.yaml heads.head.none_openwork; CONV §4")})
    # the traced outline alone is one bent wire, not the motif: only a builder that draws the motif claims it
    if figure:
        el.covers += ["head.style"] + [f"motif:{m}" for m in spec.motifs]
    if template == "ornament.butterfly":
        el.covers += ["head.style", "openwork", "technique:openwork.motif_frame"] + [f"motif:{m}" for m in spec.motifs if "butterfly" in m]
        if (overrides or {}).get("motif_tilt") is not None:
            el.params["tilt_deg"] = float(overrides["motif_tilt"])  # the judge's motif_pose (compare.py)
    motif = ", ".join(spec.motifs) or "openwork"
    report.append({"element": "motif", "photo": motif, "sketch": "top silhouette traced" if outline else "no sketch",
                   "intent": f"{motif}: outline wire 0.6-0.65, infill 0.25-0.30, top {top:.2f} above the finger",
                   "why": "CONV §4 gauge hierarchy"})
    return el, template, top, (hp["x_id"] * id_mm, hp["y_id"] * id_mm)


SIGNET_WORDS = {"octagon": "octagon", "oval": "oval", "round": "round", "circular": "round", "square": "square",
                "rectang": "rectangle", "cushion": "cushion", "shield": None, "heart": None}
SIGNET_OVER_ID = {"x_id": 0.62, "y_id": 0.56}  # a table's length across and along the finger when no training ring says


ROW_HEADS = {"head.shared_prong": RH.SHARED, "head.bar": RH.BAR}


def row_element(spec, rec, hs: str, bandinfo: dict, id_mm: float, report: list):
    """A row of large stones across the top (cad.row_head): (element, its stones, the row's layout), or None when the
    reading has no such row."""
    got = next(((i, g) for i, g in enumerate(spec.stones) if g.arrangement == "row" and g.setting in ("prong", "bead", "pave")), None)
    if got is None:
        return None
    i, g = got
    L, W = stone_dims(rec, i, g)
    east_west = g.orientation != "north_south"  # a row's fancy stones lie along it unless the reading turns them
    lay = RH.fitted(ROW_HEADS[hs], g.shape, g.count, L if east_west else W, W if east_west else L, id_mm)
    read = f"{L:.2f} x {W:.2f}"
    L, W = max(lay.row_mm, lay.across_mm), lay.width
    size = (round(L, 3), round(W, 3)) if L != W else (round(W, 3),)
    stones = [StoneIntent(g.shape, size, tuple(np.round(s.position, 4)), tuple(np.round(s.normal, 4)), "prong", "row", i,
                          tuple(np.round(s.along if east_west else (0.0, 1.0, 0.0), 6)) if L != W else None)
              for s in lay.seats]
    k = grammar()["heads"].get(hs, {})
    covers = ["head.style"] + (["shank.style"] if spec.shank and spec.shank.style == "shank.shared_prong" else [])
    el = Element("row", "head", ROW_HEADS[hs], "heads",
                 {"shape": g.shape, "count": g.count, "row_mm": lay.row_mm, "across_mm": lay.across_mm,
                  "girdle_above_finger": round(lay.girdle, 3)}, None, _surface("prongs"),
                 list(k.get("hidden", [])) or ["a light hole under every stone"], covers=covers)
    report.append({"element": "row", "photo": f"{g.count} x {g.shape} {g.setting} row ({g.setting_detail or '-'})",
                   "sketch": "-", "intent": f"{g.count} x {L:.2f} x {W:.2f} at pitch {lay.pitch:.2f}, to "
                   f"{lay.half_deg:.0f} deg both sides, head {lay.head_w:.2f} wide, girdle {lay.girdle:.2f} over the finger"
                   + ("" if read == f"{L:.2f} x {W:.2f}" else f"; read {read}, too large for {g.count} across the top"),
                   "why": "cad.row_head; pairs/adcad323, pairs/fivestone"})
    return el, stones, lay


def end_head_groups(spec) -> list:
    """The two stone groups a bypass band carries one on each end (a toi et moi), as (group index, group), the main one
    first; [] for any other ring."""
    if "ring.toi_et_moi" not in [spec.piece.type, *(spec.piece.subtypes or [])]:
        return []
    heads = [(i, g) for i, g in enumerate(spec.stones) if g.role in ("centre", "accent") and
             g.arrangement in ("single", "cluster", "cluster_hex", "row")]
    if len(heads) == 1 and heads[0][1].count == 2:  # "two pears": one group, a stone on each end
        return heads * 2
    if len(heads) != 2 or any(g.arrangement == "row" or (g.arrangement == "single") != (g.count == 1) for _, g in heads):
        return []
    return sorted(heads, key=lambda x: x[1].role != "centre")


def end_head_elements(spec, rec, groups: list, hs: str | None, id_mm: float, karat: int, report: list):
    """A head on each end of a bypass band (cad.end_heads): (elements, their stones, the layout)."""
    specs = []
    for i, g in groups:
        L, W = stone_dims(rec, i, g)
        cluster = g.arrangement != "single" and g.count > 2
        safer = rec.stones[i]["setting"].get("setting_changed_to")
        kind = "disc" if cluster else "bezel" if (safer.value if safer is not None else g.setting) == "bezel" else "claw"
        slots = [(0.0, 0.0)] if not cluster else [tuple(p) for p in cluster_slots(g.count, L, W)[0].round(4).tolist()]
        specs.append(EH.HeadSpec(kind, g.shape, round(L, 3), round(W, 3), tuple(slots)))
    lay = EH.layout(*specs, id_mm, karat)
    els, stones = [], []
    for k, ((i, g), hspec) in enumerate(zip(groups, specs)):
        name = f"end_{'ab'[k]}"
        size = (hspec.width,) if hspec.length == hspec.width else (hspec.length, hspec.width)
        covers = {"bezel": ["technique:setting.bezel_tube"], "disc": ["technique:pave.bead_set"], "claw": []}[hspec.kind] + open_gallery(spec)
        if hs == {"bezel": "head.bezel", "disc": "head.cluster"}.get(hspec.kind) or (hspec.kind == "claw" and hs in CLAW_HEADS):
            covers.append("head.style")
        els.append(Element(name, "head", EH.TEMPLATE, "heads",
                           {"which": k, "karat": karat, "heads": [asdict(s) for s in specs]}, None,
                           _surface("collet" if hspec.kind != "claw" else "prongs"),
                           ["open to the finger under the stones"], covers=covers))
        for pos, n in EH.stones(lay, k):
            stones.append(StoneIntent(g.shape, size, tuple(np.round(pos, 4)), tuple(np.round(n, 4)),
                                      "bezel" if hspec.kind == "bezel" else "prong", name, i,
                                      (0.0, 1.0, 0.0) if len(size) > 1 else None))
        e = lay.ends[k]
        report.append({"element": name, "photo": f"{g.count} x {g.shape} {g.setting} ({g.setting_detail or '-'})",
                       "sketch": "-", "intent": f"a {hspec.kind} head {2 * e.radius:.2f} mm across on the band's end, "
                       f"{e.theta_deg:.0f} deg round and {e.y:+.2f} mm along the finger", "why": "cad.end_heads; pairs/rg173"})
    return els, stones, lay


def signet_element(spec, bandinfo: dict, hp: dict, id_mm: float, report: list):
    """A signet's table (rg112, stark): its outline from the reading's words, its size from the training signets."""
    words = " ".join([spec.notes or "", spec.piece.type, *(spec.piece.subtypes or [])]).lower()
    said = next((k for k in SIGNET_WORDS if re.search(rf"\b{k}\w*", words)), None)
    shape = SIGNET_WORDS[said] if said else "cushion"
    if shape is None:
        raise PlanGap(f"head.style = head.signet_table: no builder for a {said} table")
    x = (hp or SIGNET_OVER_ID).get("x_id", SIGNET_OVER_ID["x_id"]) * id_mm
    y = (hp or SIGNET_OVER_ID).get("y_id", SIGNET_OVER_ID["y_id"]) * id_mm
    if shape in ("round", "square"):
        x = y = math.sqrt(x * y)
    top = max(bandinfo["tt"], (hp or {}).get("top_id", 0.0) * id_mm, SIGNET_PLATE_MM)
    el = Element("signet", "head", "head.signet_table", "heads",
                 {"outline": shape, "x": round(x, 3), "y": round(y, 3), "top_above_finger": round(top, 3)},
                 None, _surface("signet_table"), ["hollowed from the finger side to a 1.4 plate, walls 0.8"],
                 {"outline": Decision(shape, "reading" if said else "designer", f"the reading says '{said}'" if said else
                                      "no outline in the reading: the cushion table", "DesignSpec notes")},
                 covers=["head.style"])
    report.append({"element": "signet", "photo": "a signet table", "sketch": "-",
                   "intent": f"{shape} table {x:.1f} x {y:.1f}, top {top:.2f} over the finger", "why": "pairs/rg112, stark"})
    return el, top, (x, y)


SIGNET_PLATE_MM = 1.4  # a hollowed signet's plate under its table (seats.ROW signet_plate; rg112, stark 1.25-1.4)


DOME_COUNT_TOL = 0.25  # a pave dome's counted melee are the ones one photo shows (its crown and one side of each
#                        tile), a wide estimate: the dome is the reading's when it shows this near that count


def dome_element(spec, id_mm: float, karat: int, report: list):
    """A pave dome of tiles (engine/pave_dome.py, pairs/pavedome): the tiles are the designer's, the melee the size
    whose visible count is nearest the reading's. Returns (element, stones, top over the finger, footprint, count
    set or None when the dome cannot show the reading's count)."""
    import pave_dome as PD
    i, g = next((i, g) for i, g in enumerate(spec.stones) if g.arrangement == "pave_field")
    p = PD.params_for(id_mm)
    _, rep = PD.build(p, karat)
    p = PD.replace(p, stone_d=PD.size_for_count(p, rep, g.count, hi=DOME_MELEE_MAX_MM))
    frames, _ = PD.pave_layout(p, rep)
    crown, _ = PD.pave_layout(p, rep, sides=False)
    seen = len(crown) + (len(frames) - len(crown)) // 2
    stones = [StoneIntent("round", (p.stone_d,), tuple(np.round(f[:3, 3], 4)), tuple(np.round(f[:3, 2], 4)), "pave",
                          "dome", i) for f in frames]
    el = Element("dome", "head", "head.dome_pave", "heads", {"stone": p.stone_d, "count": len(stones)}, None,
                 _surface("motif"), ["tiles hollow and vented into the slits between them (engine/pave_dome.py)"],
                 {"melee": Decision(p.stone_d, "rule", f"shows {seen} stones from one side; the photo was counted at "
                                    f"{g.count}", "engine/pave_dome.size_for_count", photo=g.count)},
                 covers=["head.style", "openwork", "shank.style", "technique:pave.bead_set"]
                 + [f"motif:{m}" for m in spec.motifs if "rib" in m])
    report.append({"element": "dome", "photo": f"a pave dome, {g.count} melee counted", "sketch": "-",
                   "intent": f"{p.n_tiles} pave tiles over {p.arc_deg:.0f} deg, {len(stones)} x {p.stone_d}, "
                             f"{seen} of them in view", "why": "engine/pave_dome.py (pairs/pavedome)"})
    half = math.radians(min(90.0, p.arc_deg / 2))
    counted = len(stones) if abs(seen - g.count) <= DOME_COUNT_TOL * g.count else None
    return el, stones, p.height, (2 * (id_mm / 2 + p.height) * math.sin(half), p.head_width), counted


DOME_MELEE_MAX_MM = 1.2  # the largest melee on a pave dome's tiles (three rows across the narrowest tile's crown)


def head(spec, rec, fit, archetype: str, bandinfo: dict, report: list, overrides: dict | None = None) -> tuple[list, list, list, dict]:
    """Head elements, joints, stones (head groups only) and the head numbers."""
    import recommend as R_
    G = grammar()
    hs = spec.head.style if spec.head and spec.head.style else None
    tmpl = G["heads"].get(hs, {})
    if "same_as" in tmpl:
        tmpl = {**G["heads"][tmpl["same_as"]], **{k: v for k, v in tmpl.items() if k != "same_as"}}
    r0 = bandinfo["r0"]
    id_mm = 2 * r0
    groups = list(enumerate(spec.stones))
    centre = next(((i, g) for i, g in groups if g.role == "centre" and g.arrangement == "single"), None)
    if end_head_groups(spec):  # a head on each end of the band, not one over its top
        groups, centre = [], None
    halo = next(((i, g) for i, g in groups if g.role == "halo"), None)
    flowers = any("flower" in m or "petal" in m for m in spec.motifs)
    cluster = [(i, g) for i, g in groups if g.arrangement in ("cluster", "cluster_hex")
               and (hs == "head.cluster" or not flowers)]
    elements, joints, stones = [], [], []
    k_scale = fit.stone_scale if fit is not None else 1.0
    hp = head_proportions(archetype, spec)
    height_class = spec.head.height_class if spec.head else "low"
    lift = {"flush": 0.0, "low": 0.0, "medium": 0.5, "high": 1.5}.get(height_class, 0.0)
    culet = float(rec.head["culet_to_finger"]) if "culet_to_finger" in rec.head else 0.8
    dec = {}
    top = None
    footprint = (0.0, 0.0)

    drawn = reading_heads.design(hs, reading_heads.HeadContext(spec, rec, bandinfo, report, int(rec.metal["karat"].value)))
    if drawn is not None:  # a head with its own designer (cad.reading_heads); it stands on the band by itself
        info = {"top": drawn.top, "footprint": drawn.footprint, "on_band": True, "dome_count": None,
                "fit_band": drawn.fit_band, "row": None, "ends": None}
        return drawn.elements, drawn.joints, drawn.stones, info
    if centre is not None:
        i, g = centre
        L, W = stone_dims(rec, i, g)
        pav, crown = PAVILION.get(g.shape, 0.44) * W, CROWN.get(g.shape, 0.15) * W
        girdle_min = bandinfo["tt"] * 0.5 + culet + pav  # culet clears the finger and the shank top
        girdle = girdle_min + lift
        safer = rec.stones[i]["setting"].get("setting_changed_to")  # a stone too fragile for claws (stone_policy)
        setting = safer.value if safer is not None else g.setting
        over = 0.8 if setting == "prong" else 0.5
        above = (crown + 0.6) if setting == "prong" else over  # the head's top over the girdle
        floor_top = girdle_min + above  # the physical minimum: the culet clears the finger
        # a head the photo shows flush or low is SET INTO the band (H1, W3, H6; how designers build it): the band stops
        # at the gallery's sides and the culet drops between the shoulders, clear of the finger but not of the shank
        # top, so the floor drops by half the shank thickness (cad.plan notches the band under it: head_open_deg)
        judged_low = ((overrides or {}).get("head_height") or height_class) in ("flush", "low")
        # a centre so deep that even its physical minimum stands above every training ring of the archetype
        # (rings.json) is set into the band as those designers do: the culet pocketed between the shoulders
        deep = not judged_low and not (overrides or {}).get("head_height") and \
            floor_top > train_top_max(archetype, spec) * id_mm
        judged_low = judged_low or deep
        if judged_low:
            # the band is pocketed under the culet (plan.culet_pockets, a light hole when the floor runs out), so the
            # culet only clears the finger: designers' flush heads run it ~0.3 mm over, low ones ~0.5
            culet = min(culet, LOW_CULET_MM["flush" if ((overrides or {}).get("head_height") or height_class) == "flush"
                                             else "low"])
            girdle_min = culet + pav
            floor_top = girdle_min + above
        des_top = float(rec.head["height_above_finger"]) if "height_above_finger" in rec.head else None
        designer_top = max([v for v in (des_top, hp["top_id"] * id_mm if hp else None) if v] or [floor_top])
        sk_top = fit.head.top_mm * id_mm / fit.id_mm if fit is not None and fit.id_mm else None
        # round 1 (blind): designers set heads far above the physical minimum (0.59-0.71 x ID), and the sketch's head
        # height over its own bore was within 12 %: the sketch decides when plausible, else the designer's height
        judged = (overrides or {}).get("head_height")
        if judged:  # the photo-vs-CAD judge's height class sets the top itself (the lift alone moves it ~0.5 mm)
            top = {"flush": floor_top, "low": floor_top + 0.3, "medium": floor_top + HEAD_MEDIUM_MM}.get(
                judged, max(floor_top + lift, designer_top, sk_top or 0.0))
            by, why = "compare", f"the photo-vs-CAD judge: the head sits {judged}"
        elif judged_low:  # the reading sees a low head: set into the band, never the sketch's or designers' height
            top = floor_top + (0.0 if height_class == "flush" else 0.3)
            by, why = ("designer", f"the {W:.1f} mm centre's physical minimum is above every training ring of "
                       f"'{archetype}' (max {train_top_max(archetype, spec):.2f} x ID): set into the band") if deep \
                else ("photo", f"the photo reads the head {height_class}: set into the band")
        elif sk_top is not None and floor_top <= sk_top <= min(SKETCH_TOP_MAX, train_top_max(archetype, spec)) * id_mm:
            top, by, why = sk_top, "sketch", f"the sketch's head top over its own bore ({sk_top / id_mm:.2f} x ID)"
        elif sk_top is not None and floor_top <= sk_top <= SKETCH_TOP_MAX * id_mm:
            # higher than every training ring of the archetype (rings.json; the blind designer files never feed a
            # rule): the training designers' highest head, never under the physical floor
            hi = train_top_max(archetype, spec)
            top, by, why = max(floor_top, hi * id_mm), "designer", (f"the sketch's head top {sk_top / id_mm:.2f} x ID is "
                                                                     f"above every training ring of '{archetype}' (max "
                                                                     f"{hi:.2f} x ID): capped there")
        else:
            top = max(floor_top + lift, designer_top)
            by, why = "designer", f"the designers' head height ({designer_top / id_mm:.2f} x ID)"
        why += f"; floor: culet {culet} above the shank top + pavilion {PAVILION.get(g.shape, 0.44)} W + {'crown + prong tips 0.6' if setting == 'prong' else 'bezel lip'} = {floor_top:.2f}"
        girdle = top - above
        culet_above = girdle - pav  # the culet over the finger
        dec["height"] = Decision(round(top, 3), by, why, f"{CUT}; recommend head_params; rings.json; DESIGN_INTENT.md round 1",
                                 photo=height_class, sketch=round(sk_top, 2) if sk_top else None,
                                 designer=round(designer_top, 2))
        x_axis = (0.0, 1.0, 0.0)  # a fancy solitaire lies along the finger (GROUP_classic §1.5, R46)
        orient = (overrides or {}).get("orientation") or g.orientation
        if orient == "east_west":
            x_axis = (1.0, 0.0, 0.0) if L != W else (0.0, 1.0, 0.0)
        turn = ORIENT_TURN_DEG.get(orient or "", 0.0)
        if turn:  # kite: a square turned 45 deg about its table normal, its corners along and across the finger
            a_ = math.radians(turn)
            x_axis = (round(math.sin(a_), 6), round(math.cos(a_), 6), 0.0)
            dec["orientation"] = Decision(orient, "compare" if (overrides or {}).get("orientation") else "reading",
                                          f"the stone is turned {turn:.0f} deg about its table normal (kite set)",
                                          "DesignSpec stones[].orientation", photo=orient)
        pos = (0.0, 0.0, r0 + girdle)
        sname = "centre_setting"
        stones.append(StoneIntent(g.shape, (round(L, 3), round(W, 3)) if L != W else (round(W, 3),), pos, (0, 0, 1),
                                  "bezel" if setting == "bezel" else "prong", sname, i,
                                  x_axis if L != W or turn else None))
        if setting == "bezel":
            t = tmpl if hs == "head.bezel" else G["heads"]["head.bezel"]
            params = {"stone": [L, W], "shape": g.shape, **{k: rec.stones[i]["setting"][k].value for k in rec.stones[i]["setting"]
                                                          if k != "builder"}, "collet_bottom_above_finger": round(girdle - pav - 0.1, 3)}
            elements.append(Element(sname, "setting", "head.bezel", "heads", params, None, _surface("collet"),
                                    list(t.get("hidden", [])), dec,
                                    covers=["technique:setting.bezel_tube"]
                                    + (["head.style"] if hs == "head.bezel" or safer is not None else [])))
        else:
            claws = claw_params(g, hs, int(rec.stones[i]["setting"]["n_prongs"].value) if "n_prongs" in rec.stones[i]["setting"]
                                else SR.prong_count(W, g.shape, L))
            n = claws["prongs"]
            pt = tmpl.get("prongs", {}) if tmpl else {}
            params = {"stone": [L, W], "shape": g.shape, **claws,
                      "prong_style": "corner_v" if g.shape in ("princess", "asscher") else "round_claw",
                      "prong_d": rec.stones[i]["setting"].get("prong_d").value if "prong_d" in rec.stones[i]["setting"] else None,
                      "tip_above_girdle": float(np.mean(pt.get("tip_above_girdle", [0.6, 1.0]))),
                      "gallery_rail": {"wire": 1.1, "above_finger": 0.55}, "girdle_above_finger": round(girdle, 3)}
            if hs == "head.crown":  # opens like a tulip from a small ring on the band (cad.heads.Stance.crown)
                params["crown"] = True
            hr = (overrides or {}).get("head_rails")
            if hr is not None:  # the judge counted the basket's rails (H6's photo: the claws stand alone)
                params["rails"] = max(0, int(hr) - 1)           # under-girdle rails ...
                params["gallery_rail"] = params["gallery_rail"] if int(hr) >= 1 else False  # ... over the foot rail
            elements.append(Element(sname, "head", "head.prong_4" if n == 4 else "head.prong_6", "heads", params, None,
                                    _surface("prongs"), list(G["heads"]["head.prong_4"]["hidden"]), dec,
                                    covers=claw_covers(spec, hs, claws, bool(params["gallery_rail"]))))
        footprint = (W + 2 * 0.5, L + 2 * 0.5)
        report.append({"element": sname, "photo": f"{g.shape} centre, {setting}" + (f", {g.prongs} prongs" if g.prongs else ""),
                       "sketch": (f"head top {fit.head.top_mm:.2f} above the finger (÷ scale {k_scale:.2f} = "
                                  f"{fit.head.top_mm / k_scale:.2f})" if fit else "no sketch"),
                       "intent": f"{L:.2f} x {W:.2f} {g.shape} girdle {girdle:.2f} above the finger, top {top:.2f}",
                       "why": dec["height"].why})
        if halo is not None:
            hi, hg = halo
            hL, hW = stone_dims(rec, hi, hg)
            hW = min(hL, hW)
            gap = G["heads"]["head.halo"]["halo"]["gap_to_centre"]
            read_hW = hW
            for _ in range(12):  # the counted stones must fit at pitch >= stone + 0.05: shrink the melee, keep the count
                a, b = W / 2 + gap + hW / 2, L / 2 + gap + hW / 2
                fit_w = _perimeter(g.shape, a, b) / hg.count - 0.05
                if fit_w >= hW - 1e-6:
                    break
                want = fit_w
                while True:  # the largest calibrated melee that fits
                    snapped = R_.snap_stone(hg.shape, want, hg.colour in ("colourless", "white"))["width"]
                    if snapped <= fit_w + 1e-6 or want < 0.6:
                        break
                    want -= 0.02
                hW = snapped
            # the reading's count, spaced by arc length on the centre's outline grown by a halo stone
            pts = _outline(g.shape, a, b, hg.count)
            per = _perimeter(g.shape, a, b)
            pitch = per / hg.count
            z = r0 + girdle + crown - 0.15 * hW
            for u, v in pts:
                stones.append(StoneIntent(hg.shape, (round(hW, 3),), (round(float(u), 4), round(float(v), 4), round(z, 4)),
                                          (0, 0, 1), "pave", "halo", hi))
            photo_hW = rec.stones[hi]["size"].get("read_mm", read_hW)  # before the melee rule (melee_rule)
            hdec = {"count": Decision(hg.count, "reading", "the stones counted on the photo", "DesignSpec",
                                      designer=int(per // (hW + 0.05))),
                    "melee": Decision(hW, "rule" if hW != photo_hW else "reading",
                                      (f"read {read_hW} mm, but {hg.count} of them do not fit the outline at stone + 0.05:"
                                       f" the count is what the photo shows, so the melee is {hW}") if hW != read_hW else
                                      f"read {photo_hW} mm; the melee rule sets {hW} (grammar.yaml melee)"
                                      if hW != photo_hW else "the reading's melee fits", "CONV §3 pave pitch; UNDERSTANDING_CALIBRATION §3 (melee "
                                      "sizes read off a photo are the weak number)", photo=photo_hW),
                    "pitch": Decision(round(pitch, 3), "rule", "the outline's length over the count; a designer "
                                      "keeps pitch >= stone + 0.05", "CONV §3 pave pitch",
                                      designer=round(hW + 0.05, 3))}
            if pitch < hW + 0.05:
                hdec["count"].why += f"; pitch {pitch:.2f} is under stone + 0.05: the builder may grow the halo"
            elements.append(Element("halo", "setting", "head.halo", "heads",
                                    {"outline": g.shape, "a": round(a, 3), "b": round(b, 3), "stone": hW,
                                     "frame_t": G["heads"]["head.halo"]["halo"]["frame_t"],
                                     "od": rec.construction["halo_od"].value if "halo_od" in rec.construction else None,
                                     "beads_per_gap": 1, "z_table": round(z, 3)},
                                    None, _surface("halo_frame"), list(G["heads"]["head.halo"]["hidden"]), hdec,
                                    covers=(["head.style"] if hs == "head.halo" else []) + bead_set(hg) + open_gallery(spec)))
            elements.append(Element("under_gallery", "gallery", "head.halo.gallery", "heads",
                                    {"frames": 2, "frame_t": float(np.mean(G["heads"]["head.halo"]["under_gallery"]["frame_t"])),
                                     "between_z": [round(r0 + bandinfo["tt"], 3), round(z - 0.6, 3)]},
                                    None, _surface("shank"), ["open between the frames for light and weight"]))
            joints.append(Joint("halo", sname, "weld", None, {"sink": 0.1}, "grammar.yaml joints.weld"))
            footprint = (2 * a + hW + 0.4, 2 * b + hW + 0.4)
            report.append({"element": "halo", "photo": f"{hg.count} x {hg.shape} {hg.setting} halo",
                           "sketch": "melee not resolved by the sketch" if fit else "no sketch",
                           "intent": f"{hg.count} x {hW:.2f} on a {g.shape} outline {2 * a:.2f} x {2 * b:.2f}, pitch {pitch:.2f}",
                           "why": "grammar.yaml heads.head.halo; recommend halo OD"})
        jk = "cathedral" if height_class == "high" else "shoulder_blend"
        joints.append(Joint("shank", sname if halo is None else "under_gallery", jk,
                            round(math.degrees(math.atan2(footprint[0] / 2, r0 + bandinfo["tt"])), 1),
                            {"span_deg": float(np.mean(G["joints"]["shoulder_blend"]["span_deg"])),
                             "fillet": G["joints"]["shoulder_blend"]["fillet"]}, f"grammar.yaml joints.{jk}"))
        side_stones.add_side_settings(reading_heads.HeadContext(spec, rec, bandinfo, report, int(rec.metal["karat"].value)), elements, stones)

    elif cluster:
        i, g = max(cluster, key=lambda x: x[1].count)
        L, W = stone_dims(rec, i, g)
        src = "designer"
        # the sketch's layout in head-local (u = X, v = Y), divided by its consensus scale
        sk = [s for s in (fit.stones if fit else []) if s.group == i]
        share = len(sk) / max(1, g.count)
        env = None
        if fit is not None and fit.head.width_y_mm > 0:
            env = fit.head.width_x_mm / fit.head.width_y_mm
        # which way the packed cluster lies: the reading's own words first (W2: "an elongated diamond outline along
        # the finger"), else the sketch's stones (the orientation they fit best), else the sketch head's envelope,
        # else along the finger. The stones stay packed edge to edge: the sketch turns the layout, never moves a
        # stone (pulling each toward a sketch stone, then opening the cluster to undo the overlaps, left gaps
        # between every stone)
        words = " ".join([spec.notes or ""] + [x.setting_detail or "" for x in spec.stones]).lower()
        said = ("v" if re.search(r"along the (finger|hand)|north.south", words) else
                "u" if re.search(r"across the (finger|hand)|along the band|east.west", words) else None)
        rows_said = g.rows or None  # the reading's own row count, else its words ("two rows of 4 stones")
        m_rows = re.search(r"\b(two|three|four|2|3|4) rows\b", words)
        if rows_said is None and m_rows:
            rows_said = {"two": 2, "three": 3, "four": 4}.get(m_rows.group(1), None) or int(m_rows.group(1))
        layouts = {ax: cluster_slots(g.count, L, W, long_axis=ax, mirror=spec.symmetry == "mirror",
                                     max_across=rows_said) for ax in ("v", "u")}
        axis, how_axis, tried = said, (f"the reading: '{re.search(r'(along|across) the (finger|hand|band)', words).group(0)}'"
                                       if said else None), []
        if axis is None:
            geo = [s for s in sk if s.source != "photo"]  # stones the mesh itself shows (domes, plates, mirrors)
            for cand, label in ((geo, "mesh"), (sk, "mesh + photo")):
                if not cand or len(cand) / max(1, g.count) < SKETCH_MIN_SHARE or (tried and len(cand) == tried[-1][0]):
                    continue
                Pc = np.array([[s.position[0], s.position[1]] for s in cand]) / k_scale
                fits = {ax: align(sl, Pc, turns=(0, 180)) for ax, (sl, _) in layouts.items()}
                ax = min(fits, key=lambda a: fits[a][1])
                tried.append((len(cand), label, fits[ax][1]))
                if fits[ax][1] <= SKETCH_MISFIT * W:  # the sketch's stones are a cluster a designer would draw
                    axis, sk, src = ax, cand, "sketch+designer"
                    how_axis = f"the sketch's {len(cand)} stones ({label}, mean misfit {fits[ax][1]:.2f} mm)"
                    break
        if axis is None and env is not None:
            axis = "u" if env > ENVELOPE_ASPECT else "v"
            how_axis = f"the sketch head's envelope ({fit.head.width_x_mm:.1f} x {fit.head.width_y_mm:.1f})"
        if axis is None:
            axis, how_axis = "v", "no sketch: along the finger"
        slots, how = layouts[axis]
        how += f"; laid by {how_axis}"
        if tried and src == "designer":
            how += "; the sketch's stones misfit any " + f"{g.count}-stone layout (" + ", ".join(
                f"{n} {lab}: {m:.1f} mm" for n, lab, m in tried) + "): not used"
        R_dome = 0.9 * id_mm
        girdle = bandinfo["tt"] * 0.5 + culet + PAVILION.get(g.shape, 0.44) * W + lift
        zc = r0 + girdle
        for u, v in slots:
            d2 = u * u + v * v
            z = zc - d2 / (2 * R_dome)
            n = np.array([u / R_dome, v / R_dome, 1.0])
            n /= np.linalg.norm(n)
            stones.append(StoneIntent(g.shape, (round(L, 3), round(W, 3)) if L != W else (round(W, 3),),
                                      (round(float(u), 4), round(float(v), 4), round(float(z), 4)), tuple(np.round(n, 4)),
                                      "prong", "cluster", i, (0.0, 1.0, 0.0) if L != W else None, src))
        ext_u = float(np.ptp(slots[:, 0])) + W + 1.0
        ext_v = float(np.ptp(slots[:, 1])) + L + 1.0
        footprint = (ext_u, ext_v)
        top = girdle + CROWN.get(g.shape, 0.15) * W + 0.7
        cl = G["heads"]["head.cluster"]
        dec = {"layout": Decision(how, "sketch" if src != "designer" else "designer",
                                  f"{g.count} stones (reading); the sketch shows {len(sk)} ({share:.0%})",
                                  "grammar.yaml heads.head.cluster", photo=f"{g.count} x {g.shape}", sketch=len(sk)),
               "height": Decision(round(top, 3), "rule", "culet clears the finger; claws 0.7 above the crowns",
                                  f"{CUT}; grammar.yaml heads.head.cluster", photo=height_class,
                                  sketch=round(fit.head.top_mm / k_scale, 2) if fit else None,
                                  designer=round(hp["top_id"] * id_mm, 2) if hp else None),
               "dome_radius": Decision(round(R_dome, 2), "designer", "a cluster sits on a gentle dome (0.9 x ID) so "
                                       "the outer stones tilt out", "pairs/rg173; pairs/pavedome")}
        elements.append(Element("cluster", "head", "head.cluster", "heads",
                                {"stone": [L, W], "shape": g.shape, "count": g.count, "dome_radius": round(R_dome, 3),
                                 "claws": cl["claws"], "pitch_gap": 0.06, "girdle_above_finger": round(girdle, 3)},
                                None, _surface("cluster"), list(cl["hidden"]), dec,
                                covers=cluster_covers(spec, hs) + bead_set(g) + open_gallery(spec)))
        elements.append(Element("cluster_gallery", "gallery", "head.cluster.gallery", "heads",
                                {"rails": "under every row", "above_finger": 0.55, "wire": 0.8}, None, _surface("shank"),
                                ["open basket under the cluster"]))
        joints.append(Joint("cluster_gallery", "cluster", "weld", None, {"sink": 0.1}, "grammar.yaml joints.weld"))
        joints.append(Joint("shank", "cluster_gallery", "shoulder_blend",
                            round(math.degrees(math.atan2(ext_u / 2, r0 + bandinfo["tt"])), 1),
                            {"fillet": 0.3}, "grammar.yaml joints.shoulder_blend"))
        report.append({"element": "cluster", "photo": f"{g.count} x {g.shape} {g.setting}, {g.setting_detail or ''}",
                       "sketch": (f"{len(sk)} stones found ({', '.join(sorted({s.source for s in sk}))}), sizes x{k_scale:.2f} "
                                  "the reading's" if fit else "no sketch"),
                       "intent": f"{g.count} x {L:.2f} x {W:.2f} {g.shape}, {how}, footprint {ext_u:.1f} x {ext_v:.1f}",
                       "why": dec["layout"].why})
    # a figure or an openwork motif stands beside the stones, never instead of them, and never dropped for them
    if hs in ("head.none_openwork", "head.figurative") or (spec.openwork and centre is None and not cluster and
                                                           hs not in BUILT_WITHOUT_MOTIF and not bandinfo["open_bands"]):
        el, hs, m_top, m_foot = motif_element(spec, fit, hs, hp, id_mm, k_scale, overrides, report)
        elements.append(el)
        joints.append(Joint("shank", "motif", "weld", None, {"sink": 0.1}, "grammar.yaml joints.weld"))
        if top is None:
            top, footprint = m_top, m_foot
    if hs == "head.signet_table":
        el, top, footprint = signet_element(spec, bandinfo, hp, id_mm, report)
        elements.append(el)
        joints.append(Joint("shank", el.name, "shoulder_blend", None, {}, "pairs/rg112, pairs/stark"))
    row = row_element(spec, rec, hs, bandinfo, id_mm, report) if hs in ROW_HEADS and not bandinfo["open_bands"] else None
    if row is not None:
        el, st, lay = row
        elements.append(el)
        stones += st
        joints.append(Joint("shank", el.name, "continuous", None, {}, "the row stands in the band itself (cad.row_head)"))
        top, footprint = lay.girdle + CROWN.get(lay.shape, 0.15) * lay.width + 0.3, (2 * lay.r_in * math.sin(math.radians(lay.half_deg)), lay.head_w)
    pair = end_head_groups(spec) if not elements else []
    ends = None
    if pair:
        els, st, ends = end_head_elements(spec, rec, pair, hs, id_mm, int(rec.metal["karat"].value), report)
        elements += els
        stones += st
        joints += [Joint("shank", e.name, "continuous", None, {}, "the band's end finishes in the head (cad.end_heads)")
                   for e in els]
        top, footprint = ends.top, ends.footprint
    dome_count = None
    if hs == "head.dome_pave" and not bandinfo["open_bands"] and any(g.arrangement == "pave_field" for _, g in groups):
        el, st, top, footprint, dome_count = dome_element(spec, id_mm, int(rec.metal["karat"].value), report)
        elements.append(el)
        stones += st
        joints.append(Joint("shank", el.name, "continuous", None, {}, "engine/pave_dome.py"))
    if top is None:
        top = float(rec.head["height_above_finger"]) if "height_above_finger" in rec.head else 0.1 * id_mm
        footprint = (bandinfo["wt"], bandinfo["wt"])
    info = {"top": top, "footprint": footprint, "on_band": bool(elements), "dome_count": dome_count,
            "row": row[2] if row else None, "ends": ends}
    if hs == "ornament.butterfly":  # the band stops under the wings, its two ends rise into them (a bypass)
        from cad import ornaments as O
        info["open_deg"] = O.butterfly_open_deg(id_mm)
    if centre is not None and judged_low and culet_above < bandinfo["tt"]:
        # the culet dips below the band's top: the band bridges on under the head and the culet sits in a closed
        # pocket cut from above (cad.plan.culet_pockets), never a slot through the band (the coordinator, after H1 /
        # W3 read "on stilts" over the notch)
        info["culet_pocket"] = round(float(bandinfo["tt"] - culet_above), 3)
    turn = ORIENT_TURN_DEG.get(((overrides or {}).get("orientation") or (centre[1].orientation if centre else None))
                               or "", 0.0)
    if turn and centre is not None:  # the halo follows its turned centre (plan builds it in the centre's frame)
        a_ = math.radians(turn)
        c_, s_ = math.cos(a_), math.sin(a_)
        for st in stones:
            if st.part == "halo":
                u, v, z = st.position
                st.position = (round(c_ * u + s_ * v, 4), round(-s_ * u + c_ * v, 4), z)
    return elements, joints, stones, info


# ---------------------------------------------------------------------------------------------------------
# Stones on the band (pave shoulders, rows on wires, eternity) and motifs on the band
# ---------------------------------------------------------------------------------------------------------

def sh_profile_domed(spec) -> bool:
    """A band whose top falls away from the centre line (D, court, half round): off-centre pave sits lower."""
    prof = (spec.shank.profile if spec.shank and spec.shank.profile else "") or ""
    return any(k in prof for k in ("d_shape", "court", "half_round", "round"))


ROW_ARRANGEMENTS = ("row", "graduated_row", "eternity", "line", "pave_field")
ONE_CARRIER = re.compile(r"\b(upper|top|lower|bottom|one) (band|strand|arm|wire)\b")


def row_carriers(g, elements: list) -> list:
    """The bands a row runs on: every arm of a split shank, or the one the reading names ("along the upper band"),
    else the shank."""
    arms = [e for e in elements if e.name.startswith("arm_")]
    if not arms:
        return [e for e in elements if e.name == "shank"]
    said = ONE_CARRIER.search((g.setting_detail or "").lower())
    if not said:
        return arms
    by_y = sorted(arms, key=lambda e: float(e.path["y"][0]))
    return [by_y[0] if said.group(1) in ("lower", "bottom") else by_y[-1]]


def is_half_eternity(spec) -> bool:
    return "ring.eternity.half" in {spec.piece.type, *(spec.piece.subtypes or [])}


def is_full_round(spec, g) -> bool:
    """A row that runs all the way round: a full eternity (the reading's arrangement, or its piece type)."""
    if is_half_eternity(spec):
        return False
    return g.arrangement == "eternity" or (g.arrangement in ("row", "line") and
                                           "ring.eternity.full" in {spec.piece.type, *(spec.piece.subtypes or [])})


def field_rows(count: int, d: float, w_band: float, arc_mm: float) -> int:
    """A pave field on a band (one row when no arc is left for it): the fewest rows side by side that hold the count over `arc_mm`, as many as the width
    takes at most."""
    most = max(1, int((w_band - 2 * PAVE_WALL_MM + PAVE_ROW_GAP_MM) // (d + PAVE_ROW_GAP_MM)))
    if arc_mm <= 0:
        return 1
    return min(most, max(1, math.ceil(count * (d + PAVE_PITCH_ADD_MM) / arc_mm)))


def _spiral_row(g, i: int, d: float, pitch: float, carriers: list, r0: float) -> list:
    """Pave along each pass of a spiral across the visible front, on the helix."""
    out = []
    for c, n in zip(carriers, RW.split(g.count, len(carriers))):
        th = np.asarray(c.path["theta"], float)
        track = RW.Track(c.path, lift=-PAVE_SEAT_DROP * d)
        prev, k = None, 0
        for a in np.arange(max(th.min(), -SPIRAL_PAVE_DEG), min(th.max(), SPIRAL_PAVE_DEG), 0.05):
            if k >= n:
                break
            p = track.point(a)
            if prev is None or np.linalg.norm(p - prev) >= pitch:
                out.append(StoneIntent(g.shape, (round(d, 3),), tuple(np.round(p, 4)), tuple(np.round(_radial(a), 4)),
                                       "pave", c.name, i))
                k, prev = k + 1, p
    return out


def _judged_row(g, d: float, pitch: float, start: float, bandinfo: dict, ov: dict) -> tuple[float, float, int]:
    """The photo judge's corrections to a pave row on the band: (stone, pitch, how many per side)."""
    w_band, r_top = float(bandinfo["wb"]), bandinfo["r0"] + bandinfo["tt"]
    n_side = max(1, math.ceil(g.count / 2))
    if ov.get("pave_fill"):  # the photo's pave fills the band (H6), not a 0.07 x ID guess
        d = round(max(PAVE_MIN_MM, min(ov["pave_fill"] * w_band, w_band - 2 * PAVE_WALL_MM)), 2)
        pitch = round(d + PAVE_PITCH_ADD_MM, 3)
    if not (ov.get("pave_to_deg") or ov.get("pave_per_side")):
        return d, pitch, n_side
    to = float(ov.get("pave_to_deg") or (start + math.degrees(n_side * pitch / r_top)))
    arc = math.radians(max(0.0, to - start)) * r_top
    if not ov.get("pave_per_side"):
        return d, pitch, max(1, int(arc // pitch) + 1)
    n_side = int(ov["pave_per_side"])  # the judge counted them: that many over the arc, stones sized to fit
    caps = [arc / n_side - PAVE_CLAW_GAP_MM, w_band - 2 * PAVE_WALL_MM]
    if ov.get("pave_fill"):
        caps.append(ov["pave_fill"] * w_band)
    return round(max(PAVE_MIN_MM, min(caps)), 2), round(arc / n_side, 3), n_side


def _beside(headinfo: dict, r_top: float) -> float:
    """Where a row beside a head starts: just past the head's side, degrees."""
    return math.degrees(math.atan2(headinfo["footprint"][0] / 2 + 0.3, r_top)) + 2


def grade(angles: list, d: float, graduated: bool) -> list[float]:
    """Each stone's size along a row: one size, or falling evenly from the middle to GRADE_END x at the ends."""
    if not graduated or len(angles) < 3:
        return [round(d, 3)] * len(angles)
    far = max(abs(a) for a in angles)
    return [round(d * (1 - (1 - GRADE_END) * abs(a) / far), 3) for a in angles]


def band_stones(spec, rec, bandinfo: dict, headinfo: dict, elements: list, report: list, used: set,
                overrides: dict | None = None, corrected: dict | None = None) -> list:
    """The melee rows and fields set straight into the band (cad.rows lays them): the reading's count, exactly.
    corrected: {group: count} of the groups the photo judge recounted (written here)."""
    ov = overrides or {}
    out = []
    r0 = bandinfo["r0"]
    split_arms = any(e.name.startswith("arm_") for e in elements)
    shank = next(e for e in elements if e.name == "shank")
    shared = band_field.sharing(spec, used, elements)
    if shared and headinfo.get("on_band"):
        out += band_field.lay(spec, rec, shared, shank, _beside(headinfo, r0 + bandinfo["tt"]),
                              sh_profile_domed(spec), report)
        used.update(shared)
    for i, g in enumerate(spec.stones):
        if i in used or g.arrangement not in ROW_ARRANGEMENTS:
            continue
        L, W = stone_dims(rec, i, g)
        d = min(L, W)
        pitch = float(rec.stones[i]["setting"]["pitch"].value) if "pitch" in rec.stones[i]["setting"] else d + 0.1
        carriers = row_carriers(g, elements)
        used.add(i)
        photo = f"{g.count} x {g.shape} {g.setting} {g.arrangement}" + (f" ({g.setting_detail})" if g.setting_detail else "")
        if bandinfo.get("layout") == "spiral":
            laid = _spiral_row(g, i, d, pitch, carriers, r0)
            out += laid
            report.append({"element": f"stones[{i}] {g.role}", "photo": photo,
                           "sketch": "melee rows are below the sketch's resolution",
                           "intent": f"{len(laid)} x {d:.2f} at pitch {pitch:.2f} along {len(carriers)} spiral passes, "
                                     f"-{SPIRAL_PAVE_DEG:.0f}..{SPIRAL_PAVE_DEG:.0f} deg across the front",
                           "why": "CONV §3 pave pitch; the front of every pass, as the photo"})
            continue
        full = is_full_round(spec, g)
        beside_head = headinfo.get("on_band") and bandinfo.get("layout") != "rows" and not full
        start = _beside(headinfo, r0 + bandinfo["tt"]) if beside_head else None
        count = g.count
        if not split_arms and beside_head and any(ov.get(k) for k in ("pave_fill", "pave_to_deg", "pave_per_side")):
            d, pitch, n_side = _judged_row(g, d, pitch, start, bandinfo, ov)
            count = 2 * n_side
        n_rows = int(ov.get("pave_rows") or g.rows or 1) if not split_arms else 1
        if ov.get("pave_rows") and not split_arms:
            count *= n_rows
        w_band = float(bandinfo["wb"])
        if g.arrangement == "pave_field" and not split_arms and n_rows == 1:
            arc = 2 * math.radians(RW.CENTRED_END_DEG - (start or 0.0)) * (r0 + bandinfo["tt"])
            n_rows = field_rows(count, d, w_band, arc)
        if n_rows > 1:  # rows side by side across the band (H6's two), staggered by half a pitch
            d = round(max(PAVE_MIN_MM, min(d, (w_band - 2 * PAVE_WALL_MM - (n_rows - 1) * PAVE_ROW_GAP_MM) / n_rows)), 2)
            pitch = max(pitch, d + PAVE_PITCH_ADD_MM)
        if count != g.count and corrected is not None:
            corrected[i] = count
        lines = [(c, (k - (n_rows - 1) / 2) * (d + PAVE_ROW_GAP_MM), k) for c in carriers for k in range(n_rows)]
        shares = RW.split(count, len(lines))
        where = {"start": start, "full": full}
        tracks = [RW.Track(c.path, oy, sh_profile_domed(spec), -PAVE_SEAT_DROP * d) for c, oy, _ in lines]
        fit = min(RW.fitting_pitch(t, n, pitch, PAVE_MIN_MM + PAVE_PITCH_ADD_MM, **where)
                  for t, n in zip(tracks, shares) if n)
        if fit < pitch:  # the count is what the photo shows: the stones step down until it fits
            d, pitch = round(min(d, max(PAVE_MIN_MM, fit - PAVE_PITCH_ADD_MM)), 2), fit
        ends = [0.0]
        placed = 0
        for (c, _oy, k), t, n in zip(lines, tracks, shares):
            shift = (k % 2) * math.degrees(0.5 * pitch / (r0 + bandinfo["tt"]))
            angles = RW.lay(t, n, pitch, **{**where, "start": None if start is None else start + shift})
            if start is None and shift:  # a staggered row beside a centred one, or round the ring
                angles = [a + shift for a in angles]
            for a, size in zip(angles, grade(angles, d, g.arrangement == "graduated_row")):
                out.append(StoneIntent(g.shape, (size,), tuple(np.round(t.point(a), 4)),
                                       tuple(np.round(t.normal(a), 4)), "flush" if g.setting == "flush" else "pave",
                                       c.name, i))
            placed += len(angles)
            ends += [abs(a) for a in angles]
        if g.setting == "pave":  # the pave the reading's shank.pave and pave.bead_set name
            shank.covers += ["technique:pave.bead_set"] + (["shank.style"] if shank.template == "shank.pave" else [])
        report.append({"element": f"stones[{i}] {g.role}", "photo": photo,
                       "sketch": "melee rows are below the sketch's resolution",
                       "intent": f"{placed} of {count} x {d:.2f} at pitch {pitch:.2f} in {len(lines)} row(s), "
                                 + ("all the way round" if full else f"{start:.0f}-{max(ends):.0f} deg from the head, "
                                    "both sides" if start is not None else f"through the top to {max(ends):.0f} deg"),
                       "why": "the reading's count; CONV §3 pave pitch = stone + 0.05; grammar.yaml shanks.shank.pave"})
    return out


def motif_stones(spec, rec, bandinfo, elements, report, used, fit=None, overrides: dict | None = None) -> tuple[list, list]:
    """Small motifs of stones on the band (W1's five-petal flowers: 5 petals + a centre, shared beads) and outline
    pave on an openwork motif."""
    out, extra = [], []
    r0 = bandinfo["r0"]
    carriers = [e for e in elements if e.name.startswith("arm_")] or [e for e in elements if e.name == "shank"]
    for i, g in enumerate(spec.stones):
        if i in used:
            continue
        L, W = stone_dims(rec, i, g)
        d = min(L, W)
        if g.arrangement == "cluster" and any("flower" in m or "petal" in m for m in spec.motifs):
            ov = overrides or {}
            per = 6 if "five" in " ".join(spec.motifs) else 7
            if ov.get("petals"):
                per = int(ov["petals"]) + 1
            line = int(ov.get("petal_line") or PETAL_LINE_STONES)
            n_fl = max(1, g.count // per)
            spiral = bandinfo.get("layout") == "spiral"
            if spiral:  # one flower on every line across the front (the founder: "5 petals over 5 lines")
                n_fl = len(carriers)
            if ov.get("motifs"):
                n_fl = int(ov["motifs"])
            for f in range(n_fl):
                c = carriers[f % len(carriers)]
                a = -60 + 120 * (f + 0.5) / n_fl  # staggered across the front of the ring
                if spiral:
                    a = float(c.params["flower_deg"])
                ta = a if c.path.get("mirror") is False else abs(a)
                tt = float(np.interp(ta, c.path["theta"], c.path["t"]))
                yy = float(np.interp(ta, c.path["theta"], c.path["y"]))
                ctr = _radial(a) * (r0 + tt + 0.3) + np.array([0, yy, 0])
                e1 = np.array([math.cos(math.radians(a)), 0, -math.sin(math.radians(a))])
                e2 = np.array([0.0, 1.0, 0.0])
                nrm = _radial(a)
                dp = round(PETAL_STONE_OVER_ROW * d, 3)
                out.append(StoneIntent(g.shape, (dp,), tuple(np.round(ctr, 4)), tuple(np.round(nrm, 4)), "pave",
                                       f"flower_{f + 1}", i))
                for k in range(per - 1):
                    ang = 2 * math.pi * k / (per - 1) + math.pi / 2
                    for j in range(line):  # a petal is a line of stones out from the centre
                        rad = (dp + 0.08) + j * (dp + 0.05)
                        p = ctr + rad * (math.cos(ang) * e1 + math.sin(ang) * e2)
                        out.append(StoneIntent(g.shape, (dp,), tuple(np.round(p, 4)), tuple(np.round(nrm, 4)),
                                               "pave", f"flower_{f + 1}", i))
                extra.append(Element(f"flower_{f + 1}", "ornament", "ornament.flower", "ornaments",
                                     {"petals": per - 1, "petal_stone": dp, "petal_line": line,
                                      "centre": tuple(np.round(ctr, 3)),
                                      "carrier": c.name, "theta_deg": round(a, 1), "beads": "shared, 1 per petal gap"},
                                     None, _surface("motif"), ["a through-hole under every petal stone (CONV §3)"],
                                     covers=["technique:pave.bead_set", "openwork"]
                                     + (["head.style"] if spec.head and spec.head.style == "head.none_openwork" else [])
                                     + [f"motif:{m}" for m in spec.motifs if "flower" in m or "petal" in m]))
            used.add(i)
            report.append({"element": "flowers", "photo": f"{g.count} stones as {n_fl} flowers ({g.setting_detail})",
                           "sketch": "flower positions not resolved by the sketch",
                           "intent": f"{n_fl} flowers of {per - 1} petals, each a line of {line} "
                                     f"{PETAL_STONE_OVER_ROW * d:.2f} stones, + 1 centre, staggered over the front -60..60 "
                                     "deg on alternating wires",
                           "why": "the reading's motif; a petal is a line of stones (founder's review of W1: the "
                                  "reading's '1 stone per petal' is each line); CONV §3 pitch"})
        elif g.arrangement == "outline" and any(e.template == "ornament.butterfly" for e in elements):
            from cad import ornaments as O
            motif = next(e for e in elements if e.name == "motif")
            motif.covers += bead_set(g)
            size, _, pts = O.butterfly_pave(g.count, d)
            z = r0 + motif.params["top_above_finger"] - PAVE_SEAT_DROP * size
            out += [StoneIntent(g.shape, (size,), (round(float(x), 4), round(float(y), 4), round(z, 4)), (0, 0, 1),
                                "pave", "motif", i) for x, y in pts]
            used.add(i)
            report.append({"element": f"stones[{i}] outline", "photo": f"{g.count} x {g.shape} on the outline",
                           "sketch": "-", "intent": f"{len(pts)} x {size:.2f} along one side's two wings",
                           "why": "the reading's count; cad.ornaments.butterfly_pave"})
        elif g.arrangement == "outline":
            motif = next((e for e in elements if e.name == "motif"), None)
            o = np.asarray(motif.params["outline_top"], float) if motif and motif.params.get("outline_top") else None
            top = motif.params["top_above_finger"] if motif else 2.0
            if o is None or len(o) < 4:  # no sketch: one wing-sized lobe on +X (0.22 x 0.18 ID semi-axes)
                o = _outline("oval", 0.22 * 2 * r0, 0.18 * 2 * r0, 400) + [0.24 * 2 * r0, 0.0]
            # one wing (H3 reading: "one wing outlined with micro-pave"): the side where the sketch shows the stones
            side = 1.0
            if fit is not None:
                xs = [s_.position[0] for s_ in fit.stones if s_.group == i]
                side = -1.0 if xs and float(np.mean(xs)) < 0 else 1.0
            if motif is not None:
                motif.covers += bead_set(g)
            o = o * [side, 1.0]
            on = o[:, 0] > 0.3 * float(np.max(o[:, 0]))
            closed = bool(on.all())
            if not closed:  # start the loop where the wing ends, so the wing's run is one piece
                f = int(np.argmin(on))
                o, on = np.roll(o, -f, axis=0), np.roll(on, -f)
            half = np.r_[o, o[:1]] if closed else o[on]
            seg = np.linalg.norm(np.diff(half, axis=0), axis=1)
            cum = np.r_[0, np.cumsum(seg)]
            n = g.count
            pitch = d + PAVE_PITCH_ADD_MM
            spaces = n if closed else max(1, n - 1)
            if cum[-1] < spaces * pitch:  # the count is what the photo shows: the stones step down until it fits
                pitch = max(PAVE_MIN_MM + PAVE_PITCH_ADD_MM, cum[-1] / spaces - 0.02)
                d = round(min(d, pitch - PAVE_PITCH_ADD_MM), 3)
            fine = np.linspace(0, cum[-1], max(2, int(cum[-1] / 0.01)))
            xy = np.c_[np.interp(fine, cum, half[:, 0]), np.interp(fine, cum, half[:, 1])]
            picks = [0]
            for j in range(1, len(xy)):  # one pitch of chord from the last seat, and from the first on a closed loop
                if len(picks) >= n:
                    break
                if np.linalg.norm(xy[j] - xy[picks[-1]]) >= pitch and (
                        not closed or np.linalg.norm(xy[j] - xy[0]) >= pitch or len(picks) < 2):
                    picks.append(j)
            n = len(picks)
            for x, y in xy[picks]:
                x, y = float(x) * side, float(y)
                z = r0 + top - 0.15 * d
                out.append(StoneIntent(g.shape, (round(d, 3),), (round(x, 4), round(y, 4), round(z, 4)), (0, 0, 1), "pave",
                                       "motif", i))
            used.add(i)
            report.append({"element": f"stones[{i}] outline", "photo": f"{g.count} x {g.shape} on the outline",
                           "sketch": f"the head's top silhouette, {'+' if side > 0 else '-'}X wing" if motif and motif.params.get("outline_top") else
                           "no sketch: a wing-sized lobe", "intent": f"{n} x {d:.2f} at pitch {pitch:.2f} along a "
                           f"{cum[-1]:.1f} mm outline" + (f" ({g.count - n} fewer than read: the outline is full)"
                                                           if n < g.count else ""),
                           "why": "the reading's arrangement; CONV §3 pitch"})
    return out, extra


def ornaments(spec, bandinfo, elements, joints, report):
    """Techniques that live on the shank (rope / twisted wire, milgrain): their own elements on the shank's path."""
    G = grammar()
    out = []
    techs = set(spec.techniques)
    carriers = [e for e in elements if e.name.startswith("arm_")] or [e for e in elements if e.name == "shank"]
    if "twisted_wire.rope" in techs:
        for c in carriers:
            wire = round(max(0.5, 0.45 * float(np.min(c.path["w"]))), 3)
            if c.params.get("rope"):  # a rope shoulder: the rope is the wire's whole width (strands Ø wire / 2)
                wire = round(float(c.params["wire_w"]), 3)
            out.append(Element(f"rope_{c.name}", "ornament", "ornament.rope", "ornaments",
                               {"carrier": c.name, "strands": 2, "wire_d": wire, "twist_pitch": round(2.5 * wire, 3),
                                "from_deg": 0, "to_deg": bandinfo["fork"] or 90},
                               c.path, _surface("rope"), covers=["technique:twisted_wire.rope"]))
            joints.append(Joint(c.name, f"rope_{c.name}", "weld", None, {"sink": G["joints"]["weld"]["sink"]},
                                "grammar.yaml joints.weld"))
        report.append({"element": "rope", "photo": ", ".join(sorted(t for t in techs if t.startswith("twisted"))),
                       "sketch": "a lumpy band (texture not resolvable)",
                       "intent": f"a 2-strand rope wire on each of {len(carriers)} wire(s), pitch 2.5 x wire",
                       "why": "grammar.yaml surfaces.rope"})
    if "milgrain" in techs:
        out.append(Element("milgrain", "ornament", "ornament.milgrain", "ornaments", {"bead_d": 0.3, "on": "edges"},
                           None, {"edges": "crisp"}))
    return out


# ---------------------------------------------------------------------------------------------------------
# Expectations (in fit's terms) and the entry point
# ---------------------------------------------------------------------------------------------------------

def reimagine(spec, report: list):
    """Where the photo is unclear the reading leaves a field empty; a designer still completes the piece from what
    the rest of the reading shows (track H bar H6: 20 % of the photo masked). Returns a filled copy (the reading
    itself is never changed) and reports every field it filled."""
    import copy
    s = copy.deepcopy(spec)
    filled = []
    subs = set(s.piece.subtypes or []) | {s.piece.type}
    roles = {g.role for g in s.stones}
    centre = next((g for g in s.stones if g.role == "centre" and g.arrangement == "single"), None)
    cluster = any(g.arrangement in ("cluster", "cluster_hex") for g in s.stones)
    if s.shank is not None:
        if not s.shank.style:
            if s.shank.open or "ring.bypass" in subs:
                st, why = "shank.bypass", "the band's ends are open (or the type is a bypass)"
            elif any(g.setting == "pave" and g.role in ("accent", "melee") and g.arrangement == "row"
                     for g in s.stones):
                st, why = "shank.pave", "a pave row runs on the band"
            else:
                st, why = "shank.plain", "nothing else shows on the band"
            s.shank.style = st
            filled.append(("shank style", st, why))
        if not s.shank.profile:
            pf = "profile.flat" if s.shank.width_class == "thin" and not centre else "profile.d_shape"
            s.shank.profile = pf
            filled.append(("shank profile", pf, "designer default (CONV §2: D on classic, flat on stock fashion)"))
    if s.head is not None:
        if not s.head.style:
            if "halo" in roles:
                hs = "head.halo"
            elif centre is not None:
                hs = "head.bezel" if centre.setting == "bezel" else ("head.prong_6" if (centre.prongs or 4) >= 6
                                                                      else "head.prong_4")
            elif cluster:
                hs = "head.cluster"
            else:
                hs = "head.none_openwork"
            s.head.style = hs
            filled.append(("head style", hs, "from the stones the reading still shows"))
        if not s.head.gallery and s.head.style in ("head.prong_4", "head.prong_6", "head.halo", "head.cluster"):
            s.head.gallery = "gallery.open"
            filled.append(("gallery", "gallery.open", "designer default: an open gallery for light and weight"))
    for k, v, why in filled:
        report.append({"element": "reading", "photo": f"{k}: not readable", "sketch": "-", "intent": v,
                       "why": f"reimagined: {why}"})
    return s


# Hidden sides and joins (track H bar H2): a designer specifies what the photo never shows (the back of the band,
# the underside of the head, the gallery) and how every part meets the next. complete_sides() fills them from the
# elements the intent already has; nothing here changes an element's geometry.
BACK_FREE_DEG = 135.0   # the back from here to 180 deg stays a plain sizing segment (CONV §2 resize rule)
CRISP_EDGES = ("crisp",)  # grammar surfaces with flat walls and sharp breaks; claws and rope strands are round wires
CRISP_EDGE_MM = 0.05    # a crisp edge's radius: a polished break, not a roll (halo frame, collet lip, bright cut)


def _theta(p) -> float:
    return math.degrees(math.atan2(abs(p[0]), p[2]))


def motif_outlines(it: DesignIntent, spec, report: list):
    """A motif the reading names but no ornament builds is the outline of the stones that the reading says carry it
    (H2: custom:leaf, 'leaf-shaped cluster': the cluster's navette outline is the leaf). In place: the head element
    records the motif, so the builder and the report know what the outline stands for."""
    built = " ".join(e.template + " " + " ".join(e.params.get("motifs") or []) for e in it.elements)
    for m in spec.motifs:
        w = m.split(":", 1)[-1].split(".")[-1]
        if w in built or w.replace("_", " ") in built:
            continue
        for i, g in enumerate(spec.stones):
            if w.replace("_", " ") not in (g.setting_detail or "").replace("_", " ").lower():
                continue
            part = next((s.part for s in it.stones if s.group == i), None)
            el = next((e for e in it.elements if e.name == part), None)
            if el is None:
                continue
            el.params["motif"] = m
            el.decisions["motif"] = Decision(m, "reading", f"the reading's '{g.setting_detail}': the {el.name}'s "
                                             "outline is the motif", "DesignSpec stones[%d].setting_detail" % i, photo=m)
            report.append({"element": el.name, "photo": m, "sketch": "-", "intent": f"{m} as the {el.name}'s outline",
                           "why": g.setting_detail})
            break


def complete_sides(it: DesignIntent, spec, report: list):
    """Specify the back, the underside and the gallery, join every element to the piece, and mark every surface
    crisp or flowing. In place."""
    by = {e.name: e for e in it.elements}
    shank = by.get("shank")
    heads = [e for e in it.elements if e.role in ("head", "setting") and not e.template.endswith(".gallery")]
    galleries = [e for e in it.elements if e.role == "gallery" or e.template.endswith(".gallery")]
    joined = {n for j in it.joints for n in (j.a, j.b)}

    def join(a, b, kind, why):
        it.joints.append(Joint(a, b, kind, None, dict(grammar()["joints"].get(kind) or {}).get("sink") and
                               {"sink": grammar()["joints"][kind]["sink"]} or {}, f"grammar.yaml joints.{kind}"))
        joined.update((a, b))
        report.append({"element": f"{b} joint", "photo": "hidden", "sketch": "-", "intent": f"{kind} to {a}",
                       "why": why})

    # joins: every element meets the piece through a shaped joint (grammar.yaml joints: never a butt)
    for e in it.elements:
        if e.name == "shank" or e.name in joined and not e.template.endswith((".arm", ".gallery")):
            continue
        if e.template.endswith(".arm"):
            chain = sum(e.name in (j.a, j.b) and j.kind == "continuous" for j in it.joints)
            if shank is not None and not any({j.a, j.b} == {"shank", e.name} for j in it.joints) and chain < 2:
                join("shank", e.name, "fork", "a split / bypass wire (or a spiral's first / last pass) leaves the "
                     "band in a Y with a radius")
            head = (galleries or heads or [None])[0]
            if head is not None and not any({j.a, j.b} == {head.name, e.name} for j in it.joints):
                join(head.name, e.name, "shoulder_blend", "the wire flows into the head's underside")
        elif e.template.endswith(".gallery"):
            head = next((h for h in heads if h.name in e.name or e.name.startswith(h.name)), heads[0] if heads else None)
            if head is not None and not any({j.a, j.b} & {h.name for h in heads} and e.name in (j.a, j.b)
                                            for j in it.joints):
                join(head.name, e.name, "weld", "the gallery carries the head's settings from below")
        elif e.template.startswith("ornament."):
            carrier = e.params.get("carrier")
            join(carrier if carrier in by else "shank", e.name, "weld", "an ornament sits on its carrier, sunk 0.1")
        elif shank is not None:
            join("shank", e.name, "weld", "the part sits on the band")
    # one piece: anything not reached from the shank is welded to it
    if shank is not None:
        seen, todo = {"shank"}, ["shank"]
        while todo:
            n = todo.pop()
            for j in it.joints:
                for a, b in ((j.a, j.b), (j.b, j.a)):
                    if a == n and b not in seen:
                        seen.add(b)
                        todo.append(b)
        for e in it.elements:
            if e.name in seen:
                continue
            join("shank", e.name, "weld", "an island would cast loose: welded to the band")
            todo = [e.name]
            while todo:  # the rest of its island is now on the piece too
                n = todo.pop()
                seen.add(n)
                todo += [b for j in it.joints for a, b in ((j.a, j.b), (j.b, j.a)) if a == n and b not in seen]

    # the back: a plain sizing segment, unless the design carries stones or bars there
    back_stones = [s for s in it.stones if _theta(s.position) > BACK_FREE_DEG]
    sides = {}
    if shank is not None:
        p = shank.params
        bars = p.get("bars_deg")
        sides["back"] = {
            "section": f"{p.get('width_bottom')} W x {p.get('thickness_bottom')} T, {p.get('profile') or 'profile.d_shape'}",
            "from_deg": BACK_FREE_DEG, "plain": not back_stones and not bars,
            "spec": ("plain solid sizing segment, flat bore, edges rounded "
                     f"{shank.surface.get('edge_radius')} (CONV §2 resize rule)" if not back_stones and not bars else
                     f"carries {len(back_stones)} stones / bars {bars} past {BACK_FREE_DEG:.0f} deg: sized by the "
                     "solid band under the fork (CONV §2)"),
            "source": "CONV §2"}
    # the underside: what is under the head, how far it clears the finger, how light gets in
    under = []
    for h in heads:
        hp = h.params
        clear = next((hp[k] for k in ("girdle_above_finger", "collet_bottom_above_finger", "top_above_finger")
                      if k in hp), None)
        under.append({"element": h.name, "above_finger_mm": clear,
                      "spec": "; ".join(h.hidden) or "closed underside, polished"})
    if not heads:
        under.append({"element": "shank", "spec": "the band's own underside: flat bore, comfort edges"})
    sides["underside"] = {"parts": under, "bore": "flat bore, comfort edges (CONV §2)",
                          "source": "grammar.yaml heads.*.hidden"}
    # the gallery: its own element, or what plays its part (a basket rail, a collet, an openwork frame)
    if galleries:
        g = galleries[0]
        sides["gallery"] = {"element": g.name, "spec": "; ".join(g.hidden) or g.template, "params": g.params}
    else:
        rail = next((h for h in heads if "gallery_rail" in h.params), None)
        motif = next((e for e in it.elements if e.template.startswith("ornament.") or
                      e.template == "head.none_openwork"), None)
        if rail is not None:
            sides["gallery"] = {"element": rail.name, "spec": f"gallery rail {rail.params['gallery_rail']} under "
                                "the basket; open between the prongs (grammar.yaml heads.head.prong_4)"}
        elif any(h.template == "head.bezel" for h in heads):
            sides["gallery"] = {"element": heads[0].name, "spec": "the collet is the gallery: open at the bottom"}
        elif motif is not None:
            sides["gallery"] = {"element": motif.name, "spec": "openwork: the motif's frame is the gallery, through-"
                                "openings between its wires (infill >= 0.25, outline 0.6, CONV §4)"}
        else:
            sides["gallery"] = {"element": "shank", "spec": "no head: the band's top is closed and polished"}
    sides["joins"] = [f"{j.a} - {j.b}: {j.kind}" for j in it.joints]
    it.sides = sides

    # every surface crisp or flowing (grammar.yaml surfaces), with the edge radius the build must show
    for e in it.elements:
        s = e.surface
        if "character" in s:
            continue
        crisp = s.get("edges") in CRISP_EDGES
        s["character"] = "crisp" if crisp else "flowing"
        if crisp:
            s.setdefault("edge_radius_max", CRISP_EDGE_MM)
        else:
            s.setdefault("edge_radius", 0.15)


# Melee sizing from the designer files (grammar.yaml melee): the photo ratio reads melee 0.2-0.5 mm large
# (UNDERSTANDING_CALIBRATION §3), and Tripo melts them into lumps, so a melee read from the photo is a guess. The
# designers' pavé / halo melee sit at 0.048-0.078 x ID (rg154 0.052, rg158 0.054-0.078, rg168 halo 0.055, pavedome
# 0.048-0.054, mermaid 0.066), a halo's at 15-20 % of its centre (proportions.yaml head_vs_band), a single row's at
# <= 0.75 x the band (proportions.yaml, rg154). Claw clusters are larger (0.058-0.092 x ID) and are not capped.
MELEE_MAX_MM = 2.0          # a round pavé / halo stone read under this is melee
MELEE_OVER_ID = 0.07        # the designers' pavé melee ceiling over the finger ID
MELEE_HALO_OVER_C = (0.15, 0.20)  # a halo's melee over its centre's width (centres >= 5 mm)
MELEE_ROW_OVER_W = 0.75     # a single pavé row's stone over its band width
MELEE_SURE = 0.85           # a reading confident at least this much (a scale cue in the photo) is kept


def melee_rule(spec, rec, id_mm: float, report: list) -> dict:
    """Size the melee by the designers' rule when the reading's size is uncertain: the reading's size capped at
    0.07 x ID, a halo's at 15-20 % of its centre, a row's at 0.75 x its band, snapped to a calibrated melee step.
    `rec.stones` is changed in place (every later step reads the size there). Returns {group: (read, decided)}."""
    import recommend as R
    import seats
    centre = next((i for i, g in enumerate(spec.stones) if g.role == "centre"), None)
    c_w = float(rec.stones[centre]["size"]["width"]) if centre is not None else None
    band_w = float(rec.shank["width_bottom"].value) if rec.shank and "width_bottom" in rec.shank else None
    out = {}
    for i, g in enumerate(spec.stones):
        sz = rec.stones[i]["size"]
        read = float(sz["width"])
        if g.shape != "round" or read > MELEE_MAX_MM or g.setting not in ("pave", "channel") or \
                g.role not in ("halo", "accent", "melee"):
            continue
        if (g.confidence or 0.0) >= MELEE_SURE or str(sz.get("how", "")).startswith("seat measured"):
            continue
        caps = [(MELEE_OVER_ID * id_mm, f"{MELEE_OVER_ID} x ID {id_mm:.2f}")]
        if g.role == "halo" and c_w and c_w >= 5.0:
            caps.append((MELEE_HALO_OVER_C[1] * c_w, f"{MELEE_HALO_OVER_C[1]:.0%} of the {c_w} centre"))
        if g.arrangement == "row" and band_w and (g.rows or 1) == 1:
            caps.append((MELEE_ROW_OVER_W * band_w, f"{MELEE_ROW_OVER_W} x the {band_w:.2f} band"))
        cap, why = min(caps)
        want = min(read, cap)
        if g.role == "halo" and c_w and c_w >= 5.0:
            want = max(want, MELEE_HALO_OVER_C[0] * c_w - 0.05)  # never a halo too fine to frame its centre
        d = seats.snap_stone(want)
        if d >= read:
            continue
        rec.stones[i]["size"] = {**sz, "length": d, "width": d, "read_mm": read,
                                 "rule": f"melee rule: the reading's {read} capped at {why}, snapped to {d}",
                                 "source": "grammar.yaml melee; " + str(sz.get("source", ""))}
        out[i] = (read, d)
        report.append({"element": f"stones[{i}] {g.role}", "photo": f"{g.count} x {read} (size_rel {g.size_rel})",
                       "sketch": "melee are below the sketch's resolution",
                       "intent": f"{d} mm", "why": f"melee rule: the photo ratio reads melee large; designers' "
                       f"pavé melee <= {why} (grammar.yaml melee)"})
    if centre is not None and out:
        halo = next((i for i, g in enumerate(spec.stones) if g.role == "halo"), None)
        if halo is not None and "halo_od" in rec.construction:
            h = float(rec.stones[halo]["size"]["width"])
            rec.construction["halo_od"] = R.V(c_w + 2 * h + 0.2, "mm", "halo OD = centre + 2 x halo stone + 0.2",
                                              rec.construction["halo_od"].source)
    return out


def expectations(it: DesignIntent, bandinfo: dict, headinfo: dict) -> dict:
    """What the built piece must measure, in the terms of engine/cad/fit.py (so the score stage can measure the
    designer's file the same way and compare)."""
    return {"id_mm": round(it.id_mm, 3), "bottom_w": round(bandinfo["wb"], 3), "bottom_t": round(bandinfo["tb"], 3),
            "head_top": round(float(headinfo["top"]), 3), "head_x": round(float(headinfo["footprint"][0]), 3),
            "head_y": round(float(headinfo["footprint"][1]), 3), "arms": bandinfo["arms_fit"],
            "stones": len(it.stones),
            "main_stone_mm": round(max((max(s.size_mm) for s in it.stones), default=0.0), 3)}


def statement_archetype(spec, rec, arch: str, id_mm: float) -> tuple[str, str | None]:
    """A statement head (a cocktail cluster: stones >= 3 mm covering >= 60 mm²) is never carried on a fashion wire:
    it would tip and bend. A designer gives it the cocktail shank (bottom W 0.22 x ID, T 1.9: pairs/r46, proportions
    split_pear_cocktail); `rec.shank` is replaced in place."""
    import dataclasses
    import recommend as R
    if arch not in ("fashion_thin", "wire"):
        return arch, None
    area = 0.0
    for i, g in enumerate(spec.stones):
        if g.arrangement in ("cluster", "cluster_hex", "single") and g.role in ("centre", "side", "station"):
            L, W = stone_dims(rec, i, g)
            if W >= 3.0:
                area += g.count * L * W
    cocktail = spec.piece.type.startswith("ring.cocktail") or "ring.cocktail" in (spec.piece.subtypes or [])
    if area < 60 and not (cocktail and area > 0):
        return arch, None
    s2 = dataclasses.replace(spec, piece=dataclasses.replace(spec.piece, type="ring.cocktail"))
    rec.shank = R.shank_params(s2, id_mm, 8.0)
    return rec.shank["archetype"].value, (f"a statement head ({area:.0f} mm² of stones >= 3 mm) on the '{arch}' wire "
                                          f"would tip and bend: the cocktail shank ({rec.shank['width_bottom'].rule})")


def spread_arms(elements: list, head_stones: list, report: list):
    """A split's arms pass along the head's sides (the judge saw W2's two rope shoulders framing its cluster where
    the CAD's arms met under it): each arm's offset at the head scaled so the outer arms run just outside the head's
    stones, the fork unchanged."""
    arms = [e for e in elements if e.name.startswith("arm_")]
    if len(arms) < 2:
        return
    half = max(abs(s.position[1]) + max(s.size_mm) / 2 for s in head_stones)
    outer = max(abs(float(e.params.get("offset_at_head") or 0.0)) for e in arms)
    if outer <= 1e-6:
        return
    aw = max(float(e.params.get("wire_w") or 1.0) for e in arms)
    r0 = float(arms[0].path["r_in"][0])
    target = min(half + aw / 2, SPREAD_MAX_ID * 2 * r0)  # shoulders frame a head 3-5 mm off centre, not its far stones
    k = target / outer
    if k <= 1.0:
        return
    for e in arms:
        e.path = {**e.path, "y": [round(v * k, 3) for v in e.path["y"]]}
        e.params = {**e.params, "offset_at_head": round(float(e.params.get("offset_at_head") or 0.0) * k, 3)}
    report.append({"element": "arms", "photo": "the judge: split shoulders along the head", "sketch": "-",
                   "intent": f"arms spread x{k:.2f}: the outer arms {target:.2f} mm off centre at the head",
                   "why": "engine/cad/compare.py"})


WIDE_OVER_ID = 0.27     # a wide band (the judge): bottom W this x ID (shank.FAMILIES['wide'] 4.0-6.1 at US 5-12)
CROWN_WIRE_MM = 1.1  # the wire of a crown's foot ring (pairs/ring021)
FLARE_FROM_DEG = 65.0   # a wide band widens into its head from this far from the head ...
FLARE_HEAD_FRAC = 0.8   # ... to this x the head's width where it meets the head's underside
ROPE_ARM_OD = 1.3       # a rope shoulder wire: Ø of the 2-strand rope (strands 0.65, ornaments GAUGE rope_strand 0.5-0.8)
ROPE_OPEN_FRAC = 0.6    # ... the two wires of a side are fully apart this fraction of the way from the fork to the head
TWIST_OVER_W = 0.5      # a bypass twist: each shoulder meets the head this x the band's head width off centre
TWIST_FADE_DEG = 90.0   # ... and is back on the centre line this far from the head (the bottom stays plain)
EYE_CLAW_MM = 0.50      # an eye bypass: the opening is the head's stones + this each side (their claws sink into the
#                         passes' inner edges, so the passes carry the head and frame it, as H2's photo)
EYE_GIRDLE_MM = 0.15    # ... and the passes rise to this under the head's lowest girdle (the stones sit in the eye)
EYE_TIP_PAST_MM = 4.5   # ... and each tip meets the other pass this far beyond the head's last stone (H2: the eye open past both ends)


def _smooth01(x):
    x = min(1.0, max(0.0, float(x)))
    return x * x * (3 - 2 * x)


def fit_flare(elements: list, headinfo: dict, report: list):
    """A wide band widens into its head (H1: "the band widens into the head with no gap"): from FLARE_FROM_DEG the
    width grows to FLARE_HEAD_FRAC x the head's width at the head's edge (cad.shanks.flare_w); D-domed."""
    from cad import shanks as SH
    sh = next((e for e in elements if e.name == "shank"), None)
    fp = headinfo.get("footprint") or (0.0, 0.0)
    if sh is None or min(fp) <= 0 or any(e.name.startswith("arm_") for e in elements):
        return
    r0 = float(sh.path["r_in"][0])
    tt = float(sh.params.get("thickness_top") or sh.path["t"][0])
    head_w = FLARE_HEAD_FRAC * float(fp[1])
    head_deg = math.degrees(math.atan2(float(fp[0]) / 2, r0 + tt))
    w = SH.flare_w(sh.path["theta"], sh.path["w"], head_w, FLARE_FROM_DEG, head_deg)
    sh.path = {**sh.path, "w": [round(float(v), 3) for v in w]}
    sh.params = {**sh.params, "flare": True, "profile": "profile.d_shape"}
    report.append({"element": "shank", "photo": "the judge: a wide band", "sketch": "-",
                   "intent": f"widens from {FLARE_FROM_DEG:.0f} deg to {head_w:.1f} mm at {head_deg:.0f} deg "
                             f"(the head's edge), D-domed", "why": "cad.shanks.flare_w"})


def pull_up(elements: list, heads: list, report: list):
    """The shoulders under a crown are pulled up into it (cad.shanks.pulled_up): a crown stands on the band by its small
    foot ring alone, and a round band under it left the head standing on a stalk."""
    from cad import heads as H
    from cad import shanks as SH
    sh = next((e for e in elements if e.name == "shank"), None)
    crown = next((e for e in heads if e.params.get("crown")), None)
    if sh is None or crown is None or any(e.name.startswith("arm_") for e in elements):
        return
    foot = 0.5 * (H.CROWN_FOOT * float(crown.params["stone"][1]) + CROWN_WIRE_MM)
    foot_deg = math.degrees(math.atan2(foot, float(sh.path["r_in"][0]) + float(sh.path["t"][0])))
    r = SH.pulled_up(sh.path["theta"], sh.path["r_in"], foot_deg)
    sh.path = {**sh.path, "r_in": [round(float(v), 4) for v in r]}
    report.append({"element": "shank", "photo": "a high crown head", "sketch": "-",
                   "intent": f"shoulders pulled up into the head from {SH.PULL_UP_DEG:.0f} deg, {max(r) - min(r):.2f} mm "
                             "off the finger under it", "why": "cad.shanks.pulled_up (pairs/ring021)"})


def fit_bypass(elements: list, head_stones: list, headinfo: dict, report: list):
    """A bypass sized to its head (cad.shanks): the eye's opening is the head's width (its outer claws sink
    EYE_CLAW_MM: the passes carry and frame the head, rising to its girdles) and its length runs EYE_TIP_PAST_MM
    past the head's last stone; a twist crosses over under the head's own length."""
    from cad import shanks as SH
    sh = next((e for e in elements if e.name == "shank"), None)
    if sh is None or sh.params.get("layout") not in ("eye", "twist"):
        return
    r0 = float(sh.path["r_in"][0])
    tt = float(sh.params.get("thickness_top") or sh.path["t"][0])
    if sh.params["layout"] == "twist":
        half_l = float(headinfo["footprint"][0]) / 2 if headinfo.get("footprint") else 0.0
        if half_l <= 0:
            return
        deg = round(max(8.0, math.degrees(math.atan2(half_l, r0 + tt)) * 0.8), 1)
        sh.params = {**sh.params, "twist_deg": deg}
        sh.path = {**sh.path, "y": [round(float(v), 4) for v in SH.twist_y(sh.path["theta"], sh.params["twist_mm"], deg,
                                                                       sh.params.get("fade_deg", TWIST_FADE_DEG))]}
        report.append({"element": "shank", "photo": "bypass twist", "sketch": "-",
                       "intent": f"shoulders +-{sh.params['twist_mm']:.2f} mm off centre at the head, crossing over "
                                 f"within +-{deg:.0f} deg (under the head)", "why": "cad.shanks.twist_y"})
        return
    if not head_stones:
        return
    P = np.array([s.position for s in head_stones], float)
    d = np.array([max(s.size_mm) for s in head_stones], float)
    half_w = float(np.max(np.abs(P[:, 1]) + d / 2))
    half_l = float(np.max(np.abs(P[:, 0]) + d / 2))
    arm = next(e for e in elements if e.name == "arm_1")
    wt, tt_ = float(arm.params["wire_w"]), float(arm.params["wire_t"])
    eye_open = round(max(1.0, 2 * (half_w + EYE_CLAW_MM)), 3)
    tt_ = max(tt_, round(float(np.min(P[:, 2])) - r0 - EYE_GIRDLE_MM, 3))
    arm.params = {**arm.params, "wire_t": tt_}
    eye_deg = round(math.degrees((half_l + EYE_TIP_PAST_MM) / (r0 + tt_)) / SH.EYE_TIP_END, 1)
    wb, tb = float(sh.path["w"][-1]), float(sh.path["t"][-1])
    arm.path = SH.eye_strand(2 * r0, wb, tb, wt, tt_, eye_open, eye_deg)
    sh.params = {**sh.params, "eye_open": eye_open, "eye_deg": eye_deg}
    report.append({"element": "arm_1", "photo": "bypass framing an eye", "sketch": "-",
                   "intent": f"eye {eye_open:.2f} mm open at the head (its stones {2 * half_w:.2f} wide, their claws "
                             f"in the passes), passes {tt_:.2f} deep at the head, tips {eye_deg:.0f} deg either side",
                   "why": "cad.shanks.eye_strand"})


def claim_framing(elements: list, spec, head_stones: list) -> None:
    """Strands opened round the head draw the reading's motif: a crossover's eye, a bypass's swirl (seen from above,
    its two passes curl round the head in an S)."""
    sh = next((e for e in elements if e.name == "shank"), None)
    word = {SX.LAYOUT: "eye", "eye": "swirl"}.get(sh.params.get("layout")) if sh is not None else None
    if word and head_stones:
        sh.covers += [f"motif:{m}" for m in spec.motifs if word in m]


EYE_CULET_MM = 0.8   # under an open eye no band runs below the head: the culet clears only the finger (VS-15 0.8)


def eye_tilt(elements: list) -> float | None:
    """The eye's axis in the top view, in degrees from the band's direction: the line through the midpoints of the
    two passes over the head (the bypass's S tilts the lens; H2's photo shows its leaf lying along that diagonal)."""
    arm = next((e for e in elements if e.name == "arm_1"), None)
    if arm is None or not arm.path:
        return None
    th, y = np.array(arm.path["theta"], float), np.array(arm.path["y"], float)
    r = float(arm.path["r_in"][0]) + float(arm.params.get("wire_t", 1.0))
    a_, b_ = (th > -60) & (th < 60), (th > 300) & (th < 420)
    if a_.sum() < 3 or b_.sum() < 3:
        return None
    tb, yb = th[b_] - 360.0, y[b_]
    o = np.argsort(tb)
    g = np.linspace(-30.0, 30.0, 13)
    mid = (np.interp(g, th[a_], y[a_]) + np.interp(g, tb[o], yb[o])) / 2.0
    return float(np.degrees(np.arctan(np.polyfit(np.radians(g) * r, mid, 1)[0])))


def nest_in_eye(elements: list, head_stones: list, headinfo: dict, report: list):
    """A cluster in an eye bypass lies along the eye's diagonal and low between the passes (H2's photo: the two-row
    leaf lies diagonally inside the eye, between the arms): its culets clear only the finger (no band runs under an
    open eye), its gallery drops with it, and the eye is fitted again to the turned cluster. In place."""
    sh = next((e for e in elements if e.name == "shank"), None)
    cl = next((e for e in elements if e.name == "cluster"), None)
    st = [s for s in head_stones if s.part == "cluster"]
    if sh is None or cl is None or not st or sh.params.get("layout") != "eye":
        return
    r0 = float(sh.path["r_in"][0])
    W = min(float(v) for v in st[0].size_mm)
    pav = PAVILION.get(st[0].shape, 0.44) * W
    girdle = float(cl.params["girdle_above_finger"])
    dz = round(girdle - (EYE_CULET_MM + pav), 3)
    if dz > 0:
        for s in st:
            s.position = (s.position[0], s.position[1], round(s.position[2] - dz, 4))
        cl.params["girdle_above_finger"] = round(girdle - dz, 3)
        headinfo["top"] = float(headinfo["top"]) - dz
        if "height" in cl.decisions:
            cl.decisions["height"].decided = round(float(cl.decisions["height"].decided) - dz, 3)
        gal = next((e for e in elements if e.name == "cluster_gallery"), None)
        if gal is not None:
            gal.params["above_finger"] = round(max(0.3, float(gal.params.get("above_finger", 0.55)) - dz), 3)
    def long_axis() -> float:  # the cluster's long axis in the top view, deg from the band's direction
        xy = np.array([s.position[:2] for s in st], float)
        xy -= xy.mean(0)
        w_, v_ = np.linalg.eigh(xy.T @ xy)
        return float(np.degrees(np.arctan2(v_[1, -1], v_[0, -1])))

    turned = 0.0
    for _ in range(3):  # the eye is fitted to the turned cluster, which moves the tilt a little
        tilt = eye_tilt(elements)
        if tilt is None:
            break
        delta = (tilt - long_axis() + 90.0) % 180.0 - 90.0  # the long axis onto the eye's axis, the short way round
        if abs(delta) < 0.5:
            break
        d = math.radians(delta)
        c_, s_ = math.cos(d), math.sin(d)
        for s in st:
            x, y, z = s.position
            nx, ny, nz = s.direction
            s.position = (round(c_ * x - s_ * y, 4), round(s_ * x + c_ * y, 4), z)
            s.direction = (round(c_ * nx - s_ * ny, 4), round(s_ * nx + c_ * ny, 4), nz)
            if s.x_axis is not None:
                ax, ay, az = s.x_axis
                s.x_axis = (round(c_ * ax - s_ * ay, 6), round(s_ * ax + c_ * ay, 6), az)
        turned += delta
        fit_bypass(elements, head_stones, headinfo, [])
    cl.params["turn_deg"] = round(turned, 1)
    cl.decisions["eye"] = Decision(round(turned, 1), "rule", f"the cluster lies along the eye's diagonal "
                                   f"({turned:.0f} deg from the band) and {max(dz, 0):.2f} mm lower, its culets "
                                   f"{EYE_CULET_MM} over the finger between the passes", "VS-15; cad.shanks.eye_strand")
    report.append({"element": "cluster", "photo": "a leaf lying diagonally inside the eye, low between the arms",
                   "sketch": "-", "intent": f"turned {turned:.0f} deg (its long axis onto the eye's, {eye_tilt(elements) or 0:.0f} deg from the band), lowered {max(dz, 0):.2f} mm "
                   f"(girdle {cl.params['girdle_above_finger']:.2f} over the finger), eye refitted "
                   f"{sh.params.get('eye_open')} mm open", "why": "the bypass's S tilts the eye; no band under it"})


def design_intent(spec, fit=None, *, id_mm: float | None = None, us_size=None, karat: int = 18,
                  overrides: dict | None = None, stone_type: str | None = None,
                  order: dict | None = None) -> DesignIntent:
    """The complete design intent of a piece from its reading and (optionally) the fit of its sketch, by its category's
    designer (cad.categories). `overrides`: the photo-vs-CAD judge's corrections (engine/cad/compare.py: layout, turns,
    arms, motifs, petals, petal_line). stone_type: the ordered stone (engine/stone_policy.py): a fragile one changes
    its own claws, walls and setting."""
    category = spec.piece.category
    kind = categories.of(category)
    sizes = {"order": order} if kind.sized_by_order else {}
    it = kind.designer()(spec, fit, id_mm=id_mm, us_size=us_size, karat=karat, overrides=overrides,
                         stone_type=stone_type, **sizes)
    if it.category != category:
        raise ValueError(f"the {category} designer returned a design for a {it.category}")
    return it


def designed_intent(it: DesignIntent, spec, rec, module, arch: str, report: list) -> DesignIntent:
    """The intent of a ring a design module draws whole (cad.shank_designs): its elements and stones, graded as any."""
    made = module.design(SD.Context(spec, rec, it.id_mm, it.karat, report))
    it.elements, it.joints, it.stones, it.archetype = made.elements, made.joints, made.stones, arch
    it.counts = coverage.counts(spec, made.stones)
    it.missing = coverage.gaps(spec, made.elements, it.counts, made.stones)
    complete_sides(it, spec, report)
    it.notes += [w for w in rec.warnings]
    it.expect = expectations(it, {"wb": made.band_w, "tb": made.band_t, "arms_fit": 1},
                             {"top": made.top, "footprint": made.footprint})
    return it


def ring_intent(spec, fit=None, *, id_mm: float | None = None, us_size=None, karat: int = 18,
                overrides: dict | None = None, stone_type: str | None = None) -> DesignIntent:
    """design_intent of a ring."""
    import recommend as R
    filled: list = []
    spec = reimagine(spec, filled)
    if id_mm is None and us_size is None:
        id_mm = fit.id_mm if fit is not None else 17.32
    rec = R.recommend(spec, us_size=us_size, id_mm=id_mm, karat=karat, stone_type=stone_type)
    id_mm = float(rec.size["id_mm"])
    main = spec.main_stone()
    c_mm = None
    if main is not None and main.role == "centre":
        c_mm = float(rec.stones[spec.stones.index(main)]["size"]["width"])
    arch = R.archetype(spec, c_mm)
    report = list(filled)
    from cad import dome as DM
    if DM.is_dome(spec):  # an oval dome / signet-cocktail plate (track J): its own elements, built by cad.dome
        return DM.dome_intent(spec, rec, id_mm, int(rec.metal["karat"].value), report, overrides)
    arch, why = statement_archetype(spec, rec, arch, id_mm)
    if why:
        report.append({"element": "archetype", "photo": spec.piece.type + (f" {spec.piece.subtypes}" if spec.piece.subtypes else ""),
                       "sketch": "-", "intent": arch, "why": why})
    melee_rule(spec, rec, id_mm, report)
    it = DesignIntent(spec.piece.type, id_mm, int(rec.metal["karat"].value), str(rec.metal["colour"].value),
                      spec.symmetry, report=report)
    if overrides:
        report.append({"element": "compare", "photo": "the photo-vs-CAD judge", "sketch": "-",
                       "intent": f"corrections {overrides}", "why": "engine/cad/compare.py"})
        if overrides.get("head_height") and spec.head is not None:  # the judge's height class over the reading's
            import copy
            spec = copy.deepcopy(spec)
            spec.head.height_class = overrides["head_height"]
    whole = SD.designer_for(spec)
    if whole is not None:
        return designed_intent(it, spec, rec, whole, arch, report)
    els, jts, binfo = band(spec, rec, fit, arch, report, overrides)
    ST.shape(spec, els, binfo, report)
    hels, hjts, hst, hinfo = head(spec, rec, fit, arch, binfo, report, overrides)
    ST.add_arches(spec, els, hels, report)
    if hinfo.get("culet_pocket") and not any(e.template.endswith(".arm") for e in els):
        for e in els:
            if e.name == "shank":
                e.params["culet_pocket"] = True
                report.append({"element": "shank", "photo": "the head sits low", "sketch": "-",
                               "intent": f"the culet dips {hinfo['culet_pocket']:.2f} into the band: the band bridges "
                                         "under the head, the culet in a closed pocket", "why": "cad.plan.culet_pockets"})
    if hinfo.get("open_deg") and not any(e.template.endswith(".arm") for e in els):
        for e in els:
            if e.name == "shank":
                e.params["head_open_deg"] = hinfo["open_deg"]
                report.append({"element": "shank", "photo": "the head sits low", "sketch": "-",
                               "intent": f"band notched ±{hinfo['open_deg']}° under the culet, the posts land beside it",
                               "why": "a low head's pavilion dips below the band's top"})
    if (overrides or {}).get("spread") and hst:
        spread_arms(els, hst, report)
    if hinfo.get("fit_band"):
        hinfo["fit_band"](els, report)
    if hinfo["ends"] is not None:
        els = [e for e in els if not e.template.endswith(".arm")]
        shank_el = next(e for e in els if e.name == "shank")
        shank_el.params = {**shank_el.params, "layout": "ends", "strand": EH.strand(hinfo["ends"], shank_el.path)}
        shank_el.path = {**shank_el.path, "y": [0.0] * len(shank_el.path["theta"]), "mirror": True}
    fit_bypass(els, hst, hinfo, report)
    SX.fit_to_head(els, hst, binfo["r0"], report)
    claim_framing(els, spec, hst)
    nest_in_eye(els + hels, hst, hinfo, report)
    if (overrides or {}).get("band_width") == "wide":
        fit_flare(els, hinfo, report)
    pull_up(els, hels, report)
    if hinfo["row"] is not None:
        shank_el = next(e for e in els if e.name == "shank")
        shank_el.path = RH.carry(hinfo["row"], shank_el.path, binfo["floor"])
        shank_el.params["shaped"] = True  # the row's section is the band's now: cad.plan sweeps it as it stands
    els += hels
    jts += hjts
    used = {s.group for s in hst}
    stones = list(hst)
    corrected = {s.group: hinfo["dome_count"] for s in hst if hinfo["dome_count"] and s.part == "dome"}
    stones += band_stones(spec, rec, binfo, hinfo, els, report, used, overrides, corrected)
    ms, extra = motif_stones(spec, rec, binfo, els, report, used, fit, overrides)
    stones += ms
    els += extra
    els += ornaments(spec, binfo, els, jts, report)
    it.elements, it.joints, it.stones = els, jts, stones
    flowers = {s.group for s in ms if s.part.startswith("flower_")}  # a read petal is a line of stones (PETAL_LINE_STONES)
    corrected.update({i: sum(s.group == i for s in ms) for i in flowers})
    it.counts = coverage.counts(spec, stones, corrected)
    it.missing = coverage.gaps(spec, els, it.counts, stones)
    it.archetype = arch
    motif_outlines(it, spec, report)
    complete_sides(it, spec, report)
    it.notes += [w for w in rec.warnings]
    if fit is not None:
        it.notes.append(f"sketch stone scale x{fit.stone_scale:.2f}: sketch layouts used in head-local coordinates ÷ that scale")
        it.notes += [f"fit: {n}" for n in fit.notes]
    it.expect = expectations(it, binfo, hinfo)
    return it
