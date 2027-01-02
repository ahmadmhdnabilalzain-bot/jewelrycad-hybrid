"""Understand: one jewelry photo → DesignSpec (PLAN Phase 2, pipeline step 1).

Provider-pluggable, like `engine/judge.py`:
- `RecordedProvider` replays readings recorded as data (`analysis/understanding/readings.json`). During
  development the vision work is done by Claude sessions and their outputs are recorded (founder instruction
  #35, README decision log): this is the provider the engine uses until launch.
- `AnthropicProvider` reads the photo through the Anthropic API with READING_RUBRIC and a JSON-schema output.
  It is switched on only at launch (Phase 5); no key exists now, and nothing here calls it by default.

Every provider returns a validated `DesignSpec` with its concept/variable split filled
(`design_spec.finalize`). The recorded readings were made with exactly the rubric below, so a launch-time
provider is held to the same instructions that were calibrated in `analysis/UNDERSTANDING_CALIBRATION.md`.
"""
from __future__ import annotations

import base64
import io
import json
from pathlib import Path
from typing import Protocol

from PIL import Image

import design_spec as D
import preprocess
import stone_count
import model_answer

READINGS = D.ROOT / "analysis" / "understanding" / "readings.json"

# v1 = the procedure the blind readings in readings.json were made with (written down right after them).
# v2 = v1 + the lessons of analysis/UNDERSTANDING_CALIBRATION.md §4 (rule 11). v2 has not yet been tested on a
# blind set; the next blind readings must use it and be scored before it is called calibrated.
# v3 = v2 + rule 12: pavé and halo melee are measured, not counted (#91, engine/stone_count.py).
# v4 = v3 + rule 13: the setting family is decided by what holds the girdle, in a fixed order (#98; the setting
# misses of UNDERSTANDING_CALIBRATION.md §4 and the secondary-group disagreements of §6). Scored blind in §11.
# v5 = v4 + rule 12 for short rows: a single row of up to 20 stones keeps the eye count; only longer rows and 2-D
# fields are derived (#98, the two count misses of blind round v4, §11.3). Scored blind in §12.
# v6 = v5 + rule 12 grid: a pave field gives its counted grid, rows across x stones per row (#173: derived counts
# of large fields overshot 1.6-4.7x because the melee size was read 25-45 % small; the pitch model was exact).
# v7 = v6 + rule 10 per field: a confidence for the piece, the metal and each stone group (#337), which the job's
# reading check holds to READ_CONFIDENCE_MIN before any Tripo spend.
RUBRIC_VERSION = 7

# A reading whose weakest field is below this is re-read before image-to-3D (#337). Calibrated on the two blind
# readers of the 29 training pairs (analysis/understanding/confidence_calibration.py): every reading below 0.6
# missed the count, the setting or both against the designer truth; mermaid at 0.6 delivers on the gate.
READ_CONFIDENCE_MIN = 0.6
# the re-read ladder, in order: the primary photo with the customer's extra views, then a multiview reading
# (the primary + generated views of the hidden sides, retry.py's escalation ladder)
REREAD_STAGES = ("views", "multiview")

READING_RUBRIC = """\
You are a jewelry designer with 20 years of bench and CAD experience. Read ONE photo of a jewelry piece into
a DesignSpec: what the piece IS, never how it should be built. Never invent dimensions; the engine recommends
every dimension later from the spec and the ordered size.

Work in this order and fill the JSON schema exactly (ids come from the controlled vocabularies in the schema):

1. PIECE. category (ring / pendant / necklace / earring / bracelet) and the most specific taxonomy type
   (e.g. ring.halo, ring.eternity.half, pendant.solitaire, bracelet.tennis). Style (layout of stones and metal)
   and setting (how a stone is held) are separate axes: a halo is a style, pave is a setting. Add every other
   type that also applies to `subtypes` (a bypass cluster ring: type ring.cluster, subtypes [ring.bypass]).
   A pendant shown on a chain is a pendant; use necklace only when the chain itself is designed (drops,
   stations, a Y shape).
   Cufflinks and tie bars have their own types (cufflinks.*, tie_bar.*): name those, never an earring or a pendant
   (they are made elsewhere, so the category you must then give does not matter).
2. VIEW. angle (front / top / side / three_quarter / multi), how many copies of the piece are shown (a pair of
   earrings = 2, several views of one ring = the number of views), and the photo kind (studio_render: plain
   background product render; cad_render: CAD software render, often watermarked or empty seats; product_photo;
   lifestyle). Watermarks, chains of a pendant, ear wires and reflections are not part of the design.
3. STONES, one group per role. For each group:
   - role: centre, side, station (repeated focal stones along a bracelet/necklace), halo, accent, melee, eye.
   - shape: round, princess, cushion, oval, pear, marquise, emerald, asscher, radiant, heart, baguette,
     trillion, cabochon; `mixed` when one group mixes shapes.
   - count over the WHOLE piece (one earring of a pair). Count stones you can see one by one; for the hidden
     side assume the visible symmetry (mirror shoulders double, a 360 deg band continues). Put the number you
     actually saw in count_visible. Empty seats, cups and seat holes in a CAD render ARE stones.
   - size_rel: stone width / ring inner diameter (rings; the finger hole is the scale bar, a US 7 hole is
     17.3 mm). For other pieces give size_mm_est from the piece's own scale cues and size_ref piece_width or
     link_width. Melee is about 0.06 x ID; a 1 ct round centre is about 0.37 x ID.
   - arrangement: single, row, graduated_row, cluster_hex (1+6), cluster, halo, pave_field, line (a continuous
     line of linked stones), eternity, scatter, outline (stones following an outline).
   - setting family: prong (claws on a stone, incl. clusters with shared prongs, baskets, V-prongs, shared-prong
     blocks), bezel (a metal rim, tube or collet), pave (melee held by beads/grains or micro-prongs raised from
     the surface, incl. bead-set rows), channel (stones between two rails, no metal between stones), flush,
     tension, bar, invisible. Use setting_detail for the head type or a short description, prongs for prongs
     per stone.
   - orientation (a single fancy or square main stone only, else null), seen from above: north_south when its
     long side (or a square's sides) runs along the finger, east_west when the long side runs across the
     finger, kite when a square is turned 45 degrees so its corners point along and across the finger (its
     claws then sit on those axes). Round stones: null.
4. SHANK (rings): taxonomy shank style (plain, split, bypass, crossover, reverse_tapered, pave, wire_bundle...),
   profile (flat, d_shape, court, flat_court, knife_edge; designer bores are flat inside), width class (thin:
   wire-like fashion band ~1.2-1.6 mm; medium ~2-3.5; wide ~4-6; very_wide > 6), taper, open (ends do not
   close into a plain band).
5. HEAD and gallery from the taxonomy (head.prong_4, head.halo, head.cluster, head.bar, head.signet_table,
   head.figurative, head.none_openwork...), and height class (flush / low / medium / high above the finger).
6. ORNAMENT. motifs (vocabulary ids such as motif.scroll, motif.acanthus; `custom:<word>` for anything else,
   e.g. custom:butterfly), decorative techniques (filigree, granulation, openwork.lattice, relief.figurative,
   engraving.*, texture.*, pave.bead_set, setting.bezel_tube...), period/style markers, symmetry (mirror,
   polar for repeats around a band, none), openwork (light passes through the design).
7. METAL colour as seen (yellow, white, rose, two_tone with the second colour, silver...) and finish.
8. FINDINGS: bails, jump rings, chains (type), clasps, ear wires. They are named for the spec sheet only.
9. BRAND MARKERS: name any recognisable brand, franchise or iconic design (flag only; never refuse).
10. confidence 0-1 for the reading as a whole, and notes: one or two sentences on what is uncertain (hidden
    side, counts estimated, ambiguous setting). Also give field_confidence for the piece type and the metal
    colour, and a confidence on each stone group for its role, count, shape and setting together (v7). Say
    below 0.6 when you would not build from that field: the engine then re-reads with more views first.
11. LESSONS FROM CALIBRATION (v2; analysis/UNDERSTANDING_CALIBRATION.md §4):
    - Count SEATS, not visible stones: designers fill a pave row along its whole arc, also under an overlapping
      leaf or motif. Extend a row to where its rail or band visibly ends.
    - In a CAD render without stones, only a cup, a bore, a collet or claws around an empty stone-shaped space is
      a stone. A grid of solid pins whose dark circles are the GAPS between pins is a decorative lattice: 0 stones.
    - A tall claw head with nothing in it and inner posts that would block a pavilion may be a stoneless
      decorative crown: read it as a stone only if a seat ledge or bearing is visible; say so in notes.
    - A single row of melee held by shared beads or shared prong tips between neighbours (inside rails or on a
      shank) is ONE family: pave (a bead-set row). prong is for stones with their own claws, or clusters whose
      claws stand between stones.
    - Illusion halo / cluster disc: the centre held by the halo's beads is pave, not prong.
    - Repeats around a band: count them from the visible angular spacing (120 deg apart = 3), never assume 4.
    - Size stones from their WIDTH across the finger; an east-west stone's long side is along the band only if
      it reads so in the photo.
12. PAVE MELEE IS MEASURED, NOT COUNTED (v3; issue #91: eye counts of fields missed by 30-55 %).
    - For a pave field or bead-set row give field_rel: its extent edge to edge of the outermost stones, in the
      same units as size_rel (rings: / finger ID): [along] for one row, [along, across] for a field, plus a
      third value, the fill fraction of that rectangle, when the outline is not rectangular (ellipse 0.785).
      Along a curved band, `along` is the arc length on the outer surface (fraction of the circumference x
      pi x (ID + 2 x band thickness)). Give the melee size_rel carefully: the count follows from both. Non-rings:
      give size_rel against the same size_ref as field_rel, besides size_mm_est, so the field can be scaled.
    - Put your eye estimate in count; the engine replaces it by the count of the pitch rule (stone + 0.05,
      hex packing), the way the field is built. EXCEPTION (v5): a single row of up to 20 stones keeps your
      count, so count such a row stone by stone (every table, not the beads or bars between them; a row with a
      bead at each end has one bead more than stones) and still give field_rel edge to edge of the outer
      STONES, not of the plate or rail; the engine only cross-checks it. Separate fields (two pave shoulders) are separate groups,
      each with its own field_rel.
    - GRID (v6, #173): for every pave field and bead-set row ALSO give rows (stone rows across the field: 1 for a
      single row, 2-6 for a field; count them across the widest part) and per_row (stones in ONE full row along,
      counted table by table on the clearest row, not beads; a row longer than ~25 stones: count the stones over
      a part you can mark, e.g. a quarter of the shoulder, and scale, saying so in notes). The engine then counts
      rows x per_row (x fill); field_rel and size_rel become a cross-check, so still give both. Check before you
      write: along / per_row should be about one stone width; if it is twice your size_rel, one of them is wrong.
    - Halos stay counted (they are few): count the visible half one by one and mirror it.
13. SETTING FAMILY: DECIDE BY WHAT HOLDS THE GIRDLE (v4; issue #98: setting type was the weakest field, 70-78 %).
    For each group look at the metal that touches the stone's girdle and take the FIRST rule that applies:
    a. bezel: a continuous metal wall around the girdle (tube, collet, rubover, a cup wall that rises above the
       girdle), also a rubover eye, a collet drop, a rose-cut halo stone in its own rim, a half-bezel on two sides.
    b. flush: the table sits at or below the surrounding metal, no wall or retainer above it (gypsy, star set).
    c. channel: two parallel walls hold a row of stones girdle to girdle, no metal between neighbours.
       bar: a metal bar between each pair of neighbours, sides open, no walls along the row.
    d. tension: the stone is gripped between the two ends of an open shank, nothing under it.
    e. pave: small round beads or grains raised from the surrounding surface, shared between neighbours (a field,
       a bead-set row inside rails, a beaded halo plate, an illusion plate holding a centre).
    f. prong: claws (wires) that rise from below the girdle and fold over the crown, per stone or shared between
       stones whose claws stand up from a gallery or basket (cluster, claw halo, shared-prong row).
    When e and f both look possible, decide by height: stones sunk into a surface with retainers between them
    are pave; stones raised above the surface on their own claws or basket are prong. Name the other candidate in
    notes. The piece's setting set is the union over its groups: a prong centre with a beaded halo is
    {prong, pave}; never add a family for a group you did not list.
14. PARTS (multi-part pieces only; issue #68). When the piece is several rigid parts that move against each other
    (tassels, hanging drops, links, a bail on a jump ring, hinged parts), list them in `parts`, one entry per part
    of ONE copy: the figurative part is build `sculpted` (it alone goes to image-to-3D, cropped to one copy);
    links, drops, bars and bails are `engineered` with a shape (bar_link, pave_link, drop, pave_drop, clip_bail);
    posts and clips are `bought`. Every part but the root names its parent and the joint (jump_ring, interlock,
    hinge, pin, weld, post, bail), its length along the hang in size_mm_est and its width, from the photo ratios
    and the scale anchor. A one-piece casting has no parts.
"""


class UnderstandProvider(Protocol):
    name: str

    def read(self, image: Image.Image | None, key: str | None = None) -> D.DesignSpec: ...


def parse_spec(data: dict) -> D.DesignSpec:
    """dict → validated, finalized DesignSpec (raises ValueError listing every problem). Pavé counts the
    reader measured instead of counting (`field_rel`) are derived here (#91)."""
    spec = D.from_dict(data)
    if spec.piece.type in D.vocabulary()["bench_kind"]:
        raise D.BenchKind(D.bench_only(spec.piece.type))
    spec = D.finalize(spec)
    errors = D.validate(spec)
    if errors:
        raise ValueError("invalid DesignSpec: " + "; ".join(errors))
    stone_count.apply(spec)
    return spec


class RecordedProvider:
    """Replays recorded readings: {"readings": {key: {"spec": {...}, "photo": ..., ...}}} or {key: spec}."""

    def __init__(self, path_or_dict=READINGS, name: str = "recorded"):
        self.name = name
        if isinstance(path_or_dict, dict):
            data = path_or_dict
        else:
            with open(path_or_dict, encoding="utf-8") as f:
                data = json.load(f)
        self.meta = data.get("meta", {})
        self.data = data.get("readings", data)

    def keys(self) -> list[str]:
        return list(self.data)

    def record(self, key: str) -> dict:
        return self.data[key]

    def read(self, image=None, key: str | None = None) -> D.DesignSpec:
        if key not in self.data:
            raise KeyError(f"no recorded reading for {key!r}")
        rec = self.data[key]
        return parse_spec(rec.get("spec", rec))

    def read_views(self, images=None, key: str | None = None, stage: str = "views") -> D.DesignSpec:
        """A re-read with more views (#337): the reading recorded under `rereads.<stage>` of `key`."""
        rec = self.data.get(key)
        rereads = rec.get("rereads", {}) if isinstance(rec, dict) else {}
        if stage not in rereads:
            raise KeyError(f"no recorded {stage} re-read for {key!r}")
        return parse_spec(rereads[stage])


def _png_b64(im: Image.Image, max_side: int = 1568) -> str:
    im = preprocess.open_photo(im).convert("RGB")
    im.thumbnail((max_side, max_side))
    buf = io.BytesIO()
    im.save(buf, "PNG")
    return base64.standard_b64encode(buf.getvalue()).decode()


class AnthropicProvider:
    """Launch-time provider: Claude through the Anthropic API with READING_RUBRIC as the system prompt and
    `design_spec.json_schema()` as the structured output. Needs ANTHROPIC_API_KEY (a GitHub secret, only at
    launch). The `anthropic` package is imported lazily so the offline engine never depends on it."""

    def __init__(self, model: str = "claude-opus-5-5", effort: str = "high", client=None):
        self.model, self.effort, self.name = model, effort, f"anthropic:{model}"
        self._client = client

    def _get_client(self):
        if self._client is None:
            import anthropic
            self._client = anthropic.Anthropic()
        return self._client

    def build_request(self, image: Image.Image, order_note: str = "") -> dict:
        content = [{"type": "image", "source": {"type": "base64", "media_type": "image/png",
                                                "data": _png_b64(image)}},
                   {"type": "text", "text": "Read this jewelry photo into a DesignSpec." +
                    (f" Customer note: {order_note}" if order_note else "")}]
        return {
            "model": self.model, "max_tokens": 16000, "system": READING_RUBRIC,
            "thinking": {"type": "adaptive"},
            "output_config": {"effort": self.effort, "format": {"type": "json_schema", "schema": D.json_schema()}},
            "messages": [{"role": "user", "content": content}],
        }

    def read(self, image: Image.Image, key: str | None = None) -> D.DesignSpec:
        return self._ask(self.build_request(image))

    def read_views(self, images, key: str | None = None, stage: str = "views") -> D.DesignSpec:
        """A re-read of the primary photo with more views (#337): the first image is the photo to read, the
        others show the same piece from other sides (the customer's views, or generated views for `multiview`)."""
        req = self.build_request(images[0])
        more = [{"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": _png_b64(im)}}
                for im in images[1:]]
        what = "generated views of its hidden sides" if stage == "multiview" else "the customer's other photos"
        note = {"type": "text", "text": f"The next {len(more)} images show the SAME piece ({what}). Your first "
                "reading of it was unsure; read it again using every view, and give your confidence per field."}
        req["messages"][0]["content"] += [note] + more
        return self._ask(req)

    def _ask(self, req: dict) -> D.DesignSpec:
        return model_answer.ask(self._get_client().messages.create, req,
                                lambda text: parse_spec(D.from_wire(json.loads(text))), "vision reader")[0]


def understand(image_path: str | Path | None = None, key: str | None = None,
               provider: UnderstandProvider | None = None) -> D.DesignSpec:
    """Photo → DesignSpec with the given provider (default: the recorded readings, by key)."""
    provider = provider or RecordedProvider()
    image = preprocess.open_photo(image_path) if image_path else None
    return provider.read(image, key=key)


def low_fields(spec: D.DesignSpec, threshold: float = READ_CONFIDENCE_MIN) -> dict[str, float]:
    """The fields of a reading whose confidence is below the threshold (#337); empty = the reading is accepted."""
    return {k: round(c, 3) for k, c in D.reading_confidence(spec).items() if c < threshold}


def _summary(spec: D.DesignSpec) -> dict:
    return {"piece": spec.piece.type, "metal": spec.metal.colour,
            "stones": [f"{g.count} {g.role} {g.shape} {g.setting}" for g in spec.stones],
            "confidence": D.reading_confidence(spec)}


def check_reading(spec: D.DesignSpec, provider=None, key: str | None = None, photo=None, extra_views=(),
                  multiview=None, threshold: float = READ_CONFIDENCE_MIN) -> tuple[D.DesignSpec | None, dict]:
    """Hold a reading to `threshold` before anything is built from it (#337, ledger #50).

    A reading whose weakest field is below the threshold is read again: first the primary photo with the
    customer's extra views (only when there are any), then a multiview reading, the primary with generated views
    of the hidden sides (`multiview`: a callable → image paths, or a list of paths; None = no such views). The
    first re-read that clears the threshold is the job's spec. → (spec, report); spec is None when no reading
    clears it: the job escalates (reason 'reading'), it never asks for a photo, because the photo gate passed
    the photo, and only the gate may say its quality is the cause."""
    low = low_fields(spec, threshold)
    report = {"threshold": threshold, "first": {**_summary(spec), "low": low}, "rereads": []}
    if not low:
        return spec, {**report, "accepted": "first", "verdict": "pass"}
    has_views = getattr(provider, "read_views", None) is not None
    for stage in REREAD_STAGES:
        rec = {"stage": stage}
        report["rereads"].append(rec)
        if stage == "views" and not extra_views:
            rec["status"] = "n/a: no extra views"
            continue
        if not has_views:
            rec["status"] = f"unavailable: provider {getattr(provider, 'name', provider)!r} cannot re-read"
            continue
        if stage == "multiview":
            try:
                views = list(multiview() if callable(multiview) else multiview or [])
            except Exception as e:  # noqa: BLE001 - no generated views is a rung skipped, not a crash
                rec["status"] = f"unavailable: multiview views failed: {type(e).__name__}: {e}"
                continue
            if not views:
                rec["status"] = "n/a: no multiview views"
                continue
        else:
            views = list(extra_views)
        paths = ([photo] if photo else []) + views
        rec["images"] = [Path(v).name for v in paths]
        try:
            images = [preprocess.open_photo(v) for v in paths]
            again = provider.read_views(images, key=key, stage=stage)
        except KeyError as e:  # recorded provider: this re-read was never recorded
            rec["status"] = f"unavailable: {e}"
            continue
        except (RuntimeError, ValueError, OSError) as e:
            rec["status"] = f"failed: {type(e).__name__}: {e}"
            continue
        rec |= {**_summary(again), "low": low_fields(again, threshold)}
        if not rec["low"]:
            rec["status"] = "accepted"
            return again, {**report, "accepted": stage, "verdict": "pass"}
        rec["status"] = "still low"
    return None, {**report, "accepted": None, "verdict": "fail",
                  "reason": f"reading below {threshold} after every re-read: {sorted(low)}"}
