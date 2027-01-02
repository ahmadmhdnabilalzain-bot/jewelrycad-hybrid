"""DesignSpec: the typed, JSON-serialisable description of a jewelry piece read from one photo (PLAN Phase 2,
pipeline step 1 "Understand").

A DesignSpec says WHAT the piece is, never how big: no millimetres except optional visual estimates. Every hidden
dimension is filled later by `engine/recommend.py` from the spec + the ordered size.

Vocabulary: ids come from `knowledge/expert/design_vocabulary/` (taxonomy.yaml: piece types, shanks, heads,
galleries, profiles, chains, bails, findings; techniques.yaml: techniques, motifs, styles). Two extra controlled
lists live here because the vocabulary leaves them free: stone shapes and setting families (the names used by
the gems & settings knowledge base, `knowledge/expert/gems_settings/`).

The spec also carries the Phase 3c split (`knowledge/expert/design_vocabulary/variation_grammar.yaml`):
`concept` = the attributes that make it this design (locked), `variable` = what a variation may change.
`classify_fields()` derives both from the piece's family.

Structure (JSON):
{
  "schema_version": 1,
  "piece": {"category": "ring", "type": "ring.halo", "subtypes": [...]},
  "view": {"angle": "three_quarter", "copies": 1, "photo_kind": "studio_render"},
  "styles": ["style.classic"], "motifs": ["motif.scroll"], "techniques": ["filigree"],
  "stones": [{"role": "centre", "shape": "round", "count": 1, "size_rel": 0.38, "size_ref": "finger_id",
              "arrangement": "single", "setting": "prong", "setting_detail": "head.prong_4", "prongs": 4,
              "colour": "colourless"}],
  "shank": {"style": "shank.plain", "profile": "profile.d_shape", "width_class": "medium", "taper": "none"},
  "head": {"style": "head.prong_4", "gallery": "gallery.open", "height_class": "high"},
  "symmetry": "mirror", "openwork": false,
  "metal": {"colour": "yellow", "secondary": null, "finish": ["high_polish"]},
  "findings": [{"type": "bail.v_rabbit_ear"}],
  "brand_markers": [], "concept": [...], "variable": [...], "confidence": 0.8, "notes": "..."
}
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from functools import lru_cache
from pathlib import Path

import yaml

SCHEMA_VERSION = 1
ROOT = Path(__file__).resolve().parents[1]
VOCAB_DIR = ROOT / "knowledge" / "expert" / "design_vocabulary"

CATEGORIES = ("ring", "pendant", "necklace", "earring", "bracelet")
ANGLES = ("front", "top", "side", "three_quarter", "back", "multi")
PHOTO_KINDS = ("studio_render", "cad_render", "product_photo", "lifestyle")
# stone shapes (gems_settings cuts_mm_carat.csv names); "mixed" for a group of several shapes
SHAPES = ("round", "princess", "cushion", "oval", "pear", "marquise", "emerald", "asscher", "radiant", "heart",
          "baguette", "trillion", "cabochon", "mixed")
ROLES = ("centre", "side", "accent", "halo", "melee", "station", "eye")
ARRANGEMENTS = ("single", "row", "graduated_row", "cluster_hex", "cluster", "halo", "pave_field", "line",
                "eternity", "scatter", "outline")
# how a single fancy stone lies on the ring, seen from above: its long side (or a square's sides) along the finger
# (north_south), across it (east_west), or a square turned 45 deg so its corners point along and across (kite)
ORIENTATIONS = ("north_south", "east_west", "kite")
# setting FAMILIES: the axis scored in calibration (PLAN Phase 2 exit "setting type >= 90%").
# pave = bead / micro-prong / french pave of melee; prong = individual or shared claws on a stone;
# bezel = a rim (incl. tube/collet); channel = rails; flush = gypsy / burnish; tension = held by the shank.
SETTINGS = ("prong", "bezel", "pave", "channel", "flush", "tension", "bar", "invisible")
SIZE_REFS = ("finger_id", "piece_width", "link_width")
SYMMETRY = ("mirror", "polar", "none")
WIDTH_CLASSES = ("thin", "medium", "wide", "very_wide")
TAPERS = ("none", "tapered", "reverse_tapered")
HEIGHT_CLASSES = ("flush", "low", "medium", "high")
METAL_COLOURS = ("yellow", "white", "rose", "two_tone", "platinum", "silver", "black_rhodium")
FINISHES = ("high_polish", "satin", "brushed", "hammered", "sandblast", "florentine", "oxidised")
# multi-part pieces (issue #68, engine/parts.py): the rigid parts and how each joins its parent
PART_ROLES = ("head", "body", "link", "drop", "bail", "post", "clip", "circle", "clasp")
PART_BUILDS = ("sculpted", "engineered", "bought")  # sculpted = AI image-to-3D; engineered = code; bought = finding
PART_SHAPES = ("bar_link", "pave_link", "drop", "pave_drop", "clip_bail", "circle", "cluster_link", "box_clasp")  # engineered builders
JOINTS = ("jump_ring", "interlock", "hinge", "pin", "weld", "post", "bail", "chain")
NET_PATTERNS = ("grid", "diamond")  # engine/envelope.lattice_dome
NET_PROFILES = ("strip", "brightcut")  # engine/lattice.py bar profiles
# findings not named in taxonomy.yaml (clasps are owned by sizing_findings/findings.csv)
CONFIDENCE_FIELDS = ("piece", "metal")  # + one entry per stone group (StoneGroup.confidence), #337
EXTRA_FINDINGS = ("clasp.lobster", "clasp.box", "clasp.spring_ring", "clasp.toggle", "clasp.hook",
                  "jump_ring", "post", "chain_station", "safety_catch")


# ---------------------------------------------------------------------------------------------------------
# Vocabulary
# ---------------------------------------------------------------------------------------------------------

@lru_cache(maxsize=None)
def _yaml(name: str) -> dict:
    with open(VOCAB_DIR / name, encoding="utf-8") as f:
        return yaml.safe_load(f)


@lru_cache(maxsize=None)
def vocabulary() -> dict[str, frozenset]:
    """Controlled id sets, by kind, read from the design_vocabulary knowledge base."""
    tax, tech = _yaml("taxonomy.yaml"), _yaml("techniques.yaml")

    chains = frozenset(k for k in tax["chains"] if k.startswith("chain."))
    bails = frozenset(k for k in tax["bails"] if k.startswith("bail."))
    findings = frozenset(k for k in tax["findings"] if k.startswith("finding."))
    return {
        "piece_type": frozenset(tax["piece_types"]),
        "bench_kind": frozenset(tax["bench_kinds"]),  # named by a reading so that it is refused, never built here
        "profile": frozenset(k for k in tax["profiles"] if k.startswith("profile.")),
        "shank": frozenset(tax["shanks"]),
        "head": frozenset(tax["heads"]),
        "gallery": frozenset(tax["galleries"]),
        "technique": frozenset(k for k, x in tech["techniques"].items() if isinstance(x, dict)),
        "motif": frozenset(tech["motifs"]),
        "style": frozenset(tech["styles"]),
        "finding": chains | bails | findings | frozenset(EXTRA_FINDINGS),
    }


# a second word for a type that is here already: read as its twin, so every builder knows it by one name
TWINS = {"anklet.chain": "bracelet.anklet"}


class BenchKind(RuntimeError):
    """A kind only the bench path makes (taxonomy bench_kinds). Not a ValueError: a model is not asked again, since a
    second answer could name a kind that does get built here."""


def bench_only(piece_type: str) -> str:
    return f"piece.type {piece_type}: the older path builds nothing for it, it goes to the bench path (the jeweller agent)"


def piece_category(piece_type: str) -> str:
    """The category a type is ordered and built in. A brooch has none of its own: it goes as a pendant, as at the bench
    (bench.reading.ORDER_FAMILIES); its type keeps saying that it takes a pin and a catch and no bail."""
    family = TWINS.get(piece_type, piece_type).split(".", 1)[0]
    return {"brooch": "pendant"}.get(family, family)


# ---------------------------------------------------------------------------------------------------------
# Typed schema
# ---------------------------------------------------------------------------------------------------------

@dataclass
class Piece:
    category: str  # CATEGORIES
    type: str  # taxonomy piece_types id, e.g. "ring.halo"; must belong to `category` (necklace may use pendant.*)
    subtypes: list[str] = field(default_factory=list)  # further taxonomy ids that also apply


@dataclass
class View:
    angle: str = "three_quarter"
    copies: int = 1  # how many copies of the piece the photo shows (pairs of earrings = 2)
    photo_kind: str = "studio_render"


@dataclass
class StoneGroup:
    role: str  # ROLES
    shape: str  # SHAPES
    count: int  # stones in this group over the WHOLE piece (hidden side inferred from symmetry; per earring)
    arrangement: str  # ARRANGEMENTS
    setting: str  # SETTINGS family
    size_rel: float | None = None  # estimated stone width / size_ref (rings: / finger inner diameter)
    size_ref: str = "finger_id"
    size_mm_est: float | None = None  # optional direct visual estimate (non-rings, or when a scale cue exists)
    setting_detail: str | None = None  # taxonomy head id or free detail (shared_prong, tube, micro_pave...)
    prongs: int | None = None  # prongs per stone for prong settings
    colour: str = "colourless"
    count_visible: int | None = None  # stones actually visible in the photo (count may extrapolate)
    # pavé extent edge to edge of the outer stones, in size_ref units: [along] (row), [along, across] (field),
    # optional 3rd value = fill fraction of that rectangle. The count is then derived (engine/stone_count.py)
    field_rel: list[float] | None = None
    # pavé grid counted by eye (rubric v6, #173): stone rows across the field, and stones in one full row along.
    # The count is then rows × per_row (× fill); field_rel and the melee size become a cross-check
    rows: int | None = None
    per_row: int | None = None
    # the reader's confidence 0-1 in this group's role, count, shape and setting (#337); None = the overall one
    confidence: float | None = None
    orientation: str | None = None  # ORIENTATIONS, for a single fancy stone; None = not read (the designer default)


@dataclass
class Shank:
    style: str | None = None  # taxonomy shanks id
    profile: str | None = None  # taxonomy profiles id
    width_class: str = "medium"
    taper: str = "none"
    open: bool = False  # bypass/open ends that do not close into a plain band


@dataclass
class Head:
    style: str | None = None  # taxonomy heads id
    gallery: str | None = None  # taxonomy galleries id
    height_class: str = "low"


@dataclass
class Metal:
    colour: str = "yellow"
    secondary: str | None = None  # second colour of a two-tone piece
    finish: list[str] = field(default_factory=lambda: ["high_polish"])


@dataclass
class Net:
    """The pierced net of an openwork head (a lattice dome), read on the photo: holes counted rim to rim along the
    head's length (the finger) and across it. Counts survive a 3/4 view; a period read off pixels does not.
    engine/envelope.py rebuilds such a head from it when the AI got the form wrong (escalate region `envelope`)."""
    pattern: str = "grid"  # NET_PATTERNS: grid = holes in aligned rows and columns; diamond = staggered rows
    holes_along: int = 0
    holes_across: int = 0
    profile: str = "strip"  # NET_PROFILES: strip = flat bars; brightcut = faces rolling once per cell
    skew_deg: float = 0.0


@dataclass
class Finding:
    type: str  # taxonomy chains/bails/findings id or EXTRA_FINDINGS
    detail: str = ""


@dataclass
class PartSpec:
    """One rigid part of a multi-part piece (tassel links, drops, a bail, the sculpted head). A tree: every part
    but the root names its `parent` and the `joint` that holds it (engine/parts.py builds and assembles them)."""
    id: str
    role: str  # PART_ROLES
    build: str = "engineered"  # PART_BUILDS
    shape: str | None = None  # PART_SHAPES, for engineered parts
    parent: str | None = None
    joint: str | None = None  # JOINTS
    size_mm_est: float | None = None  # length of the part along its hang
    width_mm: float | None = None
    stone: str | None = None  # SHAPES of the stone it carries
    stone_mm: float | None = None
    inlay: str | None = None  # onyx, red_lacquer, …
    detail: str = ""


@dataclass
class DesignSpec:
    piece: Piece
    view: View = field(default_factory=View)
    styles: list[str] = field(default_factory=list)
    motifs: list[str] = field(default_factory=list)  # motif.* ids; "custom:<word>" for a motif outside the vocabulary
    techniques: list[str] = field(default_factory=list)
    stones: list[StoneGroup] = field(default_factory=list)
    shank: Shank | None = None  # rings (and bangles) only
    head: Head | None = None
    symmetry: str = "mirror"
    openwork: bool = False
    metal: Metal = field(default_factory=Metal)
    findings: list[Finding] = field(default_factory=list)
    parts: list[PartSpec] = field(default_factory=list)  # multi-part pieces only; empty = one rigid piece
    net: Net | None = None  # openwork heads only: the net read on the photo
    brand_markers: list[str] = field(default_factory=list)  # ids in brand_markers.yaml, or free text: flag only
    concept: list[str] = field(default_factory=list)
    variable: list[str] = field(default_factory=list)
    confidence: float = 0.7
    # per-field confidence 0-1 (#337), CONFIDENCE_FIELDS keys; a missing key falls back to `confidence`
    field_confidence: dict[str, float] = field(default_factory=dict)
    notes: str = ""
    schema_version: int = SCHEMA_VERSION

    # ----- derived facts used by calibration and recommend -----
    @property
    def stone_count(self) -> int:
        return sum(g.count for g in self.stones)

    @property
    def setting_types(self) -> list[str]:
        return sorted({g.setting for g in self.stones})

    def main_stone(self) -> StoneGroup | None:
        order = {r: i for i, r in enumerate(("centre", "station", "side", "eye", "halo", "accent", "melee"))}
        return min(self.stones, key=lambda g: (order.get(g.role, 9), -(g.size_rel or g.size_mm_est or 0)),
                   default=None)

    def to_dict(self) -> dict:
        return asdict(self)

    def to_json(self, **kw) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False, **kw)

    def compare_dict(self) -> dict:
        """The DesignSpec-like dict `engine/judge.py:compare_spec` scores."""
        return {"piece_type": self.piece.category, "stone_count": self.stone_count,
                "stone_pattern": self.main_stone().arrangement if self.stones else "none",
                "setting_types": self.setting_types, "motifs": self.motifs,
                "symmetric": self.symmetry != "none", "openwork": self.openwork,
                "shank_profile": self.shank.profile if self.shank else None,
                "shank_style": self.shank.style if self.shank else None, "techniques": sorted(self.techniques)}


def reading_confidence(spec: DesignSpec) -> dict[str, float]:
    """The reader's confidence per field (#337): piece, metal and one entry per stone group
    ("stones[i] <role> <shape>"). A field the reader gave no own value falls back to the overall `confidence`."""
    out = {k: float(spec.field_confidence.get(k, spec.confidence)) for k in CONFIDENCE_FIELDS}
    for i, g in enumerate(spec.stones):
        out[f"stones[{i}] {g.role} {g.shape}"] = float(spec.confidence if g.confidence is None else g.confidence)
    return out


def from_dict(d: dict) -> DesignSpec:
    d = dict(d)
    d.pop("schema_version", None)
    piece = Piece(**d.pop("piece"))
    piece.type = TWINS.get(piece.type, piece.type)
    view = View(**d.pop("view", {}) or {})
    stones = [StoneGroup(**g) for g in d.pop("stones", []) or []]
    shank = Shank(**d["shank"]) if d.get("shank") else None
    head = Head(**d["head"]) if d.get("head") else None
    net = Net(**d["net"]) if d.get("net") else None
    d.pop("shank", None), d.pop("head", None), d.pop("net", None)
    metal = Metal(**d.pop("metal", {}) or {})
    findings = [Finding(**f) if isinstance(f, dict) else Finding(f) for f in d.pop("findings", []) or []]
    keys = set(PartSpec.__dataclass_fields__)
    parts = [PartSpec(**{k: v for k, v in p.items() if k in keys}) for p in d.pop("parts", []) or []]
    return DesignSpec(piece=piece, view=view, stones=stones, shank=shank, head=head, metal=metal,
                      findings=findings, parts=parts, net=net, **d)


def load(path) -> DesignSpec:
    with open(path, encoding="utf-8") as f:
        return from_dict(json.load(f))


# ---------------------------------------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------------------------------------

def validate(spec: DesignSpec) -> list[str]:
    """Every problem with the spec, as text. An empty list means valid."""
    v, e = vocabulary(), []

    def check(val, allowed, what):
        if val is not None and val not in allowed:
            e.append(f"{what}: {val!r} not in vocabulary")

    p = spec.piece
    check(p.category, CATEGORIES, "piece.category")
    if p.type in v["bench_kind"]:
        e.append(bench_only(p.type))
    else:
        check(p.type, v["piece_type"], "piece.type")
    if p.type in v["piece_type"]:
        cat = piece_category(p.type)
        if cat != p.category and not (p.category == "necklace" and cat == "pendant"):
            e.append(f"piece.type {p.type} is not a {p.category}")
    for s in p.subtypes:
        check(s, v["piece_type"] | v["shank"] | v["head"], "piece.subtypes")
    check(spec.view.angle, ANGLES, "view.angle")
    check(spec.view.photo_kind, PHOTO_KINDS, "view.photo_kind")
    if spec.view.copies < 1:
        e.append("view.copies must be >= 1")
    for s in spec.styles:
        check(s, v["style"], "styles")
    for m in spec.motifs:
        if not m.startswith("custom:"):
            check(m, v["motif"], "motifs")
    for t in spec.techniques:
        check(t, v["technique"], "techniques")
    for i, g in enumerate(spec.stones):
        w = f"stones[{i}]"
        check(g.role, ROLES, f"{w}.role")
        check(g.shape, SHAPES, f"{w}.shape")
        check(g.arrangement, ARRANGEMENTS, f"{w}.arrangement")
        check(g.setting, SETTINGS, f"{w}.setting")
        check(g.orientation, ORIENTATIONS, f"{w}.orientation")
        check(g.size_ref, SIZE_REFS, f"{w}.size_ref")
        if g.count < 1:
            e.append(f"{w}.count must be >= 1")
        if g.size_rel is not None and not 0 < g.size_rel < 2:
            e.append(f"{w}.size_rel {g.size_rel} outside (0, 2)")
        if g.field_rel is not None and not (1 <= len(g.field_rel) <= 3 and all(x > 0 for x in g.field_rel)
                                            and (len(g.field_rel) < 3 or g.field_rel[2] <= 1)):
            e.append(f"{w}.field_rel {g.field_rel} must be [along], [along, across] or [along, across, fill<=1]")
        for k in ("rows", "per_row"):
            if getattr(g, k) is not None and getattr(g, k) < 1:
                e.append(f"{w}.{k} must be >= 1")
        if g.setting == "prong" and g.prongs is not None and not 2 <= g.prongs <= 12:
            e.append(f"{w}.prongs {g.prongs} outside 2..12")
    if spec.shank:
        check(spec.shank.style, v["shank"], "shank.style")
        check(spec.shank.profile, v["profile"], "shank.profile")
        check(spec.shank.width_class, WIDTH_CLASSES, "shank.width_class")
        check(spec.shank.taper, TAPERS, "shank.taper")
    elif p.category == "ring":
        e.append("a ring needs a shank")
    if spec.net is not None:
        check(spec.net.pattern, NET_PATTERNS, "net.pattern")
        check(spec.net.profile, NET_PROFILES, "net.profile")
        if spec.net.holes_along < 1 or spec.net.holes_across < 1:
            e.append("net.holes_along and net.holes_across must be >= 1")
    if spec.head:
        check(spec.head.style, v["head"], "head.style")
        check(spec.head.gallery, v["gallery"], "head.gallery")
        check(spec.head.height_class, HEIGHT_CLASSES, "head.height_class")
    check(spec.symmetry, SYMMETRY, "symmetry")
    check(spec.metal.colour, METAL_COLOURS, "metal.colour")
    check(spec.metal.secondary, METAL_COLOURS, "metal.secondary")
    for f in spec.metal.finish:
        check(f, FINISHES, "metal.finish")
    for f in spec.findings:
        check(f.type, v["finding"], "findings")
    ids = {pt.id for pt in spec.parts}
    if len(ids) != len(spec.parts):
        e.append("parts: duplicate ids")
    roots = [pt for pt in spec.parts if pt.parent is None]
    if spec.parts and len(roots) != 1:
        e.append(f"parts: {len(roots)} roots (one part has no parent)")
    for pt in spec.parts:
        w = f"parts[{pt.id}]"
        check(pt.role, PART_ROLES, f"{w}.role")
        check(pt.build, PART_BUILDS, f"{w}.build")
        check(pt.shape, PART_SHAPES, f"{w}.shape")
        check(pt.joint, JOINTS, f"{w}.joint")
        check(pt.stone, SHAPES, f"{w}.stone")
        if pt.parent is not None and pt.parent not in ids:
            e.append(f"{w}.parent {pt.parent!r} is not a part")
        if pt.parent is not None and pt.joint is None:
            e.append(f"{w} needs a joint to its parent")
        if pt.build == "engineered" and pt.shape is None:
            e.append(f"{w}: an engineered part needs a shape")
    if not 0 <= spec.confidence <= 1:
        e.append("confidence outside 0..1")
    for k, c in spec.field_confidence.items():
        if k not in CONFIDENCE_FIELDS:
            e.append(f"field_confidence: {k!r} not one of {CONFIDENCE_FIELDS}")
        elif not isinstance(c, (int, float)) or not 0 <= c <= 1:
            e.append(f"field_confidence.{k} outside 0..1")
    for i, g in enumerate(spec.stones):
        if g.confidence is not None and not 0 <= g.confidence <= 1:
            e.append(f"stones[{i}].confidence outside 0..1")
    for k in spec.concept + spec.variable:
        check(k, ATTRIBUTES, "concept/variable")
    return e


# ---------------------------------------------------------------------------------------------------------
# Concept vs variable fields (Phase 3c), from variation_grammar.yaml
# ---------------------------------------------------------------------------------------------------------

ATTRIBUTES = tuple(_yaml("variation_grammar.yaml")["attributes"])


def grammar_family(piece_type: str) -> str | None:
    """The most specific `families` entry of variation_grammar.yaml that covers this piece type."""
    fams = _yaml("variation_grammar.yaml")["families"]
    t = piece_type
    while t:
        if t in fams:
            return t
        t = t.rpartition(".")[0]
    # eternity.full/half → ring.eternity; halo.double → ring.halo (handled by the loop above)
    return None


def classify_fields(spec: DesignSpec) -> tuple[list[str], list[str]]:
    """(concept, variable) attribute names for this spec.

    Base classes come from `attributes` (concept vs free/bounded; families fall back to them). Designs whose
    signature IS a normally-variable attribute lock it, as the grammar's notes say: split/bypass/crossover
    shanks, a signet's tapering shank, a six-prong solitaire's setting. Stone attributes are dropped when the
    piece has no stones (adding stones is a new design, not a variation)."""
    g = _yaml("variation_grammar.yaml")
    attrs = g["attributes"]
    concept = [k for k, a in attrs.items() if a["class"] == "concept"]
    variable = [k for k, a in attrs.items() if a["class"] in ("free", "bounded") and k != "size"]

    def lock(k):
        if k in variable:
            variable.remove(k)
            concept.append(k)

    if spec.shank and (spec.shank.style in ("shank.split", "shank.bypass", "shank.crossover", "shank.wire_bundle")
                       or spec.shank.open):
        lock("shank_style")  # "split/bypass/crossover are concept-level for designs that use them"
    if spec.piece.type.startswith("ring.signet"):
        lock("shank_style")  # families.ring.signet concept: "tapering shank"
    if (spec.head and spec.head.style == "head.prong_6") and spec.piece.type.startswith("ring.solitaire"):
        lock("setting_style")  # six-prong high-set solitaire: the setting is the signature (tiffany.setting)
    if not spec.stones:
        for k in ("stone_colour", "stone_shape", "stone_size", "stone_count", "setting_style"):
            if k in variable:
                variable.remove(k)
    if spec.piece.category != "ring":
        variable = [k for k in variable if k != "shank_style"]
    return concept, variable


def finalize(spec: DesignSpec) -> DesignSpec:
    """Fill the derived concept/variable lists in place (only when the reader left them empty)."""
    if not spec.concept and not spec.variable:
        spec.concept, spec.variable = classify_fields(spec)
    return spec


# ---------------------------------------------------------------------------------------------------------
# JSON schema (for structured output of a vision provider)
# ---------------------------------------------------------------------------------------------------------

# Structured outputs take at most 16 union-typed fields on Claude 5.5 and earlier
# (platform.claude.com/docs/en/build-with-claude/structured-outputs/earlier-models#complexity-limits), so only the three
# whole objects (shank, head, net) are nullable; every other "not known" is one of these values.
_UNKNOWN = {"integer": (-1, {"type": "integer"}), "number": (-1, {"type": "number"}),
            "string": ("", {"type": "string"}), "numbers": ([], {"type": "array", "items": {"type": "number"}})}


def _unknown(sentinel) -> str:
    return f"Write {json.dumps(sentinel)} when this does not apply or cannot be read."


def from_wire(value, schema: dict | None = None):
    """An answer written to json_schema(), with each "not known" value back as None."""
    schema = schema or json_schema()
    if value is None:
        return None
    if "anyOf" in schema:
        return from_wire(value, schema["anyOf"][0])
    sentinel = next((s for s in ("none", "", -1, []) if schema.get("description") == _unknown(s)), None)
    if sentinel is not None:
        said = value.lower() if isinstance(value, str) else value    # Claude 5.5 may change an enum's capitals
        if said == sentinel:
            return None
    if schema.get("type") == "object":
        return {k: from_wire(x, schema["properties"][k]) if k in schema["properties"] else x for k, x in value.items()}
    if schema.get("type") == "array":
        return [from_wire(x, schema["items"]) for x in value]
    return value


def json_schema() -> dict:
    v = vocabulary()

    def known(kind):
        """A field that may be unknown, written as an ordinary value: from_wire turns it back into None."""
        sentinel, extra = _UNKNOWN[kind]
        return {**extra, "description": _unknown(sentinel)}

    def enum(vals, nullable=False):
        if not nullable:
            return {"type": "string", "enum": sorted(vals)}
        return {"type": "string", "enum": [*sorted(vals), "none"], "description": _unknown("none")}

    def obj(props, required=None):
        return {"type": "object", "properties": props, "required": required or list(props),
                "additionalProperties": False}

    stone = obj({
        "role": enum(ROLES), "shape": enum(SHAPES), "count": {"type": "integer"},
        "count_visible": known("integer"),
        "arrangement": enum(ARRANGEMENTS), "setting": enum(SETTINGS),
        "size_rel": known("number"), "size_ref": enum(SIZE_REFS),
        "size_mm_est": known("number"),
        "setting_detail": known("string"),
        "prongs": known("integer"), "colour": {"type": "string"},
        "field_rel": known("numbers"),
        "rows": known("integer"),
        "per_row": known("integer"),
        "confidence": known("number"),
        "orientation": enum(ORIENTATIONS, True)})
    return obj({
        "piece": obj({"category": enum(CATEGORIES), "type": enum(v["piece_type"] | v["bench_kind"]),
                      "subtypes": {"type": "array", "items": {"type": "string"}}}),
        "view": obj({"angle": enum(ANGLES), "copies": {"type": "integer"}, "photo_kind": enum(PHOTO_KINDS)}),
        "styles": {"type": "array", "items": enum(v["style"])},
        "motifs": {"type": "array", "items": {"type": "string"}},
        "techniques": {"type": "array", "items": enum(v["technique"])},
        "stones": {"type": "array", "items": stone},
        "shank": {"anyOf": [obj({"style": enum(v["shank"], True), "profile": enum(v["profile"], True),
                                 "width_class": enum(WIDTH_CLASSES), "taper": enum(TAPERS),
                                 "open": {"type": "boolean"}}), {"type": "null"}]},
        "head": {"anyOf": [obj({"style": enum(v["head"], True), "gallery": enum(v["gallery"], True),
                                "height_class": enum(HEIGHT_CLASSES)}), {"type": "null"}]},
        "symmetry": enum(SYMMETRY), "openwork": {"type": "boolean"},
        "metal": obj({"colour": enum(METAL_COLOURS), "secondary": enum(METAL_COLOURS, True),
                      "finish": {"type": "array", "items": enum(FINISHES)}}),
        "findings": {"type": "array", "items": obj({"type": enum(v["finding"]), "detail": {"type": "string"}})},
        "parts": {"type": "array", "items": obj({
            "id": {"type": "string"}, "role": enum(PART_ROLES), "build": enum(PART_BUILDS),
            "shape": enum(PART_SHAPES, True), "parent": known("string"),
            "joint": enum(JOINTS, True), "size_mm_est": known("number"),
            "width_mm": known("number"), "stone": enum(SHAPES, True),
            "stone_mm": known("number"),
            "inlay": known("string"), "detail": {"type": "string"}})},
        "net": {"anyOf": [obj({"pattern": enum(NET_PATTERNS), "holes_along": {"type": "integer"},
                               "holes_across": {"type": "integer"}, "profile": enum(NET_PROFILES),
                               "skew_deg": {"type": "number"}}), {"type": "null"}]},
        "brand_markers": {"type": "array", "items": {"type": "string"}},
        "confidence": {"type": "number"},
        "field_confidence": obj({k: {"type": "number"} for k in CONFIDENCE_FIELDS}),
        "notes": {"type": "string"},
    })
