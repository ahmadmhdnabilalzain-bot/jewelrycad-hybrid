"""Photo vs CAD: is the built ring the ring in the photo? (the founder's review of W1, 2026-10-25: "if you didn't
figure it out it's a problem").

The job renders the CAD ring and puts it beside the customer's photo on one sheet; a vision judge answers the same
structural QUESTIONS for the photo and for the CAD (how many lines cross the front and how they run, the head, the
motifs and their petals, where the pave is, the head's proportions). Every disagreement is a finding; the ones a
designer would fix in the design intent become `corrections` (overrides for cad.intent.design_intent), the ring is
rebuilt and judged again, at most ROUNDS times; what is still different then is escalated, never delivered silently.

Judges (the founder: "use the session always for vision; when we launch then only we use api"):
- SessionProvider (development): the Claude session running the job looks at the sheet and records its answers in
  analysis/compare/answers.json; a job that finds no answer for its sheet stops the loop with a request
  (compare/request.json + the sheet) and the session answers it.
- AnthropicProvider (launch only): the same questions through the API, ANTHROPIC_API_KEY.

    sheet(photo, renders, out); m = mismatches(answers); corrections(m) -> overrides
"""
from __future__ import annotations

import base64
import hashlib
import io
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ANSWERS = ROOT / "analysis" / "compare" / "answers.json"
ROUNDS = 3

LAYOUTS = ("single", "split", "parallel", "spiral", "bypass")
# key: (type or allowed values, the question). Asked of the photo and of the CAD, the same words for both.
QUESTIONS = {
    "front_lines": ("int", "How many separate lines of metal (bands or wires) cross the front of the ring, counted "
                           "along the finger?"),
    "band_layout": (LAYOUTS, "How do those lines run round the finger: one band (single); several that join into one "
                             "band at the sides (split); separate rows side by side all round (parallel); one wire "
                             "coiling round the finger (spiral); two ends passing each other (bypass)?"),
    "head": (("none", "prong", "bezel", "halo", "cluster", "motif"), "What sits on top as the main setting?"),
    "centre_stones": ("int", "How many large stones does the head hold (0 if none)?"),
    "motifs": ("int", "How many repeated motifs (flowers, leaves, hearts, stars) sit on the ring?"),
    "motif_kind": ("str", "What is the motif (flower, butterfly, leaf, ...; 'none')?"),
    "petals": ("int", "Petals per flower motif (0 if no flowers)?"),
    "stones_per_petal": ("int", "Stones along one petal (0 if none)?"),
    "pave": (("none", "rows", "full", "halo", "motif_only"), "Where is the small-stone pave?"),
    "head_height": (("flush", "low", "medium", "high"), "How far does the head rise above the band?"),
    "head_vs_band": (("narrower", "same", "wider", "much_wider"), "How wide is the head against the band?"),
    "head_outline": (("none", "round", "oval", "marquise", "square", "rectangle", "cross", "irregular"),
                     "Seen from above, what outline do the head's stones make together?"),
    "pave_size": (("none", "tiny", "half", "most"), "How wide are the band's pave stones against the band they sit "
                                                     "on: tiny (a third or less), half, or most of its width?"),
    "pave_extent": (("none", "shoulders", "half", "most", "full"), "How far round the band does its pave run: the "
                                                                   "shoulders only, half way down, most of it, or all round?"),
    "head_rails": ("int", "How many horizontal rails (gallery wires) ring the head's basket under the stone (0 if the "
                          "claws stand alone)?"),
    "pave_rows": ("int", "How many rows of pave run side by side across the band's width (0 if none)?"),
    "pave_per_side": ("int", "Count the band's pave stones down one side, from the head to the last you can see "
                             "(0 if none)."),
    "band_width": (("thin", "medium", "wide"), "How wide is the band against the finger: thin (a wire, 2 mm or less), "
                                               "medium, or wide?"),
    "defects": ("str", "Look closely at every part: is anything broken, sliced, malformed, floating, missing or "
                       "asymmetric where it should match (claw tips, beads, seats without stones, gaps)? List each, "
                       "or 'none'. (For the photo: 'none'.)"),
}
PAVE_FILL = {"tiny": 0.33, "half": 0.5, "most": 0.75}             # a band's pave stone over the band's width
PAVE_TO_DEG = {"shoulders": 60.0, "half": 95.0, "most": 135.0, "full": 175.0}  # how far round from the head
# the answers that decide "the same ring"; motif_kind is free text, compared loosely
STRUCTURAL = ("front_lines", "band_layout", "head", "centre_stones", "motifs", "petals", "stones_per_petal", "pave",
              "head_height", "head_vs_band", "head_outline", "pave_size", "pave_extent", "band_width", "pave_per_side", "pave_rows", "head_rails")


class Pending(Exception):
    """No answer yet for this sheet: the session (development) answers the request, then the job runs again."""

    def __init__(self, request: dict):
        super().__init__(f"compare: waiting for the session's answers to {request['sheet']}")
        self.request = request


def sheet(photo, renders, out, size: int = 640):
    """The judge's sheet: the photo first, then the CAD renders, one row, labelled. Returns (path, sha256)."""
    from PIL import Image, ImageDraw
    tiles = [("photo", Image.open(photo).convert("RGB"))] + [(f"CAD {Path(r).stem}", Image.open(r).convert("RGB"))
                                                             for r in renders]
    W = Image.new("RGB", (size * len(tiles), size + 28), "white")
    d = ImageDraw.Draw(W)
    for i, (label, im) in enumerate(tiles):
        im.thumbnail((size, size))
        W.paste(im, (size * i + (size - im.width) // 2, 28 + (size - im.height) // 2))
        d.text((size * i + 8, 8), label, fill="black")
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    W.save(out, quality=90)
    return out, hashlib.sha256(out.read_bytes()).hexdigest()[:16]


def build_digest(mesh, gems=()) -> str:
    """The build a sheet shows, independent of tessellation order (OCC and manifold3d do not repeat it run to run):
    the metal's volume (0.1 mm3), area (1 mm2) and bounding box (0.01 mm), and its stones. Two runs of the same
    build get the same answers; a change to the ring asks again."""
    import numpy as np
    key = [round(float(mesh.volume), 1), round(float(mesh.area)), *np.round(mesh.bounds, 2).ravel().tolist()]
    st = sorted((g.shape, tuple(np.round(g.size_mm, 2)), tuple(np.round(g.position, 2))) for g in gems)
    return hashlib.sha256(repr((key, st)).encode()).hexdigest()[:16]


def request(design: str, rnd: int, sheet_path, digest: str) -> dict:
    return {"design": design, "round": rnd, "sheet": str(sheet_path), "sheet_sha": digest,
            "answer_into": str(ANSWERS), "questions": {k: {"values": v[0] if isinstance(v[0], tuple) else v[0],
                                                           "ask": v[1]} for k, v in QUESTIONS.items()},
            "format": {"photo": {k: "..." for k in QUESTIONS}, "cad": {k: "..." for k in QUESTIONS},
                       "notes": "anything else the CAD lacks or adds"}}


class SessionProvider:
    """Development judge: the answers the Claude session recorded, by design and sheet digest (a new build is a new
    sheet: never judged by an older build's answers)."""
    name = "session"

    def __init__(self, path=ANSWERS):
        self.path = Path(path)

    def answer(self, design: str, rnd: int, sheet_path, digest: str) -> dict:
        data = json.loads(self.path.read_text()) if self.path.exists() else {}
        rec = (data.get(design) or {}).get(digest)
        if rec is None:
            raise Pending(request(design, rnd, sheet_path, digest))
        return rec

    @staticmethod
    def record(design: str, digest: str, answers: dict, path=ANSWERS):
        path = Path(path)
        data = json.loads(path.read_text()) if path.exists() else {}
        data.setdefault(design, {})[digest] = answers
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, indent=1, sort_keys=True))


class AnthropicProvider:
    """Launch judge: the same questions through the API (ANTHROPIC_API_KEY). Not used in development."""

    def __init__(self, model: str = "claude-opus-5-5", client=None):
        self.model, self.name, self._client = model, f"anthropic:{model}", client

    def answer(self, design: str, rnd: int, sheet_path, digest: str) -> dict:
        if self._client is None:
            import anthropic
            self._client = anthropic.Anthropic()
        props = {k: ({"type": "integer"} if v[0] == "int" else {"type": "string"} if v[0] == "str"
                     else {"type": "string", "enum": list(v[0])}) for k, v in QUESTIONS.items()}
        side = {"type": "object", "properties": props, "required": list(QUESTIONS), "additionalProperties": False}
        schema = {"type": "object", "properties": {"photo": side, "cad": side, "notes": {"type": "string"}},
                  "required": ["photo", "cad", "notes"], "additionalProperties": False}
        img = base64.standard_b64encode(Path(sheet_path).read_bytes()).decode()
        text = ("The first image on this sheet is a customer's photo of a ring; the others are renders of our CAD "
                "model of it. Answer every question for the photo and, separately, for the CAD:\n"
                + "\n".join(f"- {k}: {v[1]}" for k, v in QUESTIONS.items()))
        resp = self._client.messages.create(
            model=self.model, max_tokens=4000,
            output_config={"format": {"type": "json_schema", "schema": schema}},
            messages=[{"role": "user", "content": [
                {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": img}},
                {"type": "text", "text": text}]}])
        return json.loads(next(b.text for b in resp.content if b.type == "text"))


def provider(spec=None):
    """'session' (development default) | 'anthropic' (launch) | an answers JSON path | a provider."""
    if spec is None or spec == "session":
        return SessionProvider()
    if spec == "anthropic":
        return AnthropicProvider()
    if isinstance(spec, (str, Path)):
        return SessionProvider(spec)
    return spec


def _norm(v):
    return v.strip().lower() if isinstance(v, str) else v


COUNT_TOL = {"pave_per_side": 0.2}  # counts a judge makes by eye: within 20 % is the same


def _same(key, a, b) -> bool:
    if key in COUNT_TOL and isinstance(a, int) and isinstance(b, int):
        return abs(a - b) <= max(1, COUNT_TOL[key] * max(a, b))
    return _norm(a) == _norm(b)


def mismatches(ans: dict) -> list[dict]:
    """The structural answers where the CAD is not the photo, and every defect the judge saw on the CAD."""
    p, c = ans.get("photo") or {}, ans.get("cad") or {}
    out = [{"key": k, "photo": p.get(k), "cad": c.get(k)} for k in STRUCTURAL
           if k in p and not _same(k, p.get(k), c.get(k))]
    d = c.get("defects")
    if d and _norm(d) not in ("none", "no", ""):  # a defect is never a matter of taste: it blocks until fixed
        out.append({"key": "defects", "photo": "none", "cad": d})
    return out


def corrections(found: list[dict], photo: dict) -> tuple[dict, list[dict]]:
    """Mismatches → design_intent overrides a designer would make, and the ones no override covers yet (escalated).
    The photo's answers are the truth; the CAD's only say what to change."""
    ov, open_ = {}, []
    keys = {m["key"] for m in found}
    lay = _norm(photo.get("band_layout"))
    n = photo.get("front_lines")
    if keys & {"band_layout", "front_lines"} and lay in LAYOUTS and isinstance(n, int):
        if lay == "spiral" and n >= 2:
            ov.update(layout="spiral", turns=n - 1)      # n lines across the front = n - 1 turns
        elif lay == "parallel" and n >= 2:
            ov.update(layout="rows", arms=n)
        elif lay == "split" and n >= 2:
            ov.update(layout="split", arms=n, spread=True)  # the arms pass along the head's sides (W2's shoulders)
        elif lay == "single":
            ov.update(layout="single", arms=1)
        else:
            open_ += [m for m in found if m["key"] in ("band_layout", "front_lines")]
    if "motifs" in keys and isinstance(photo.get("motifs"), int):
        ov["motifs"] = photo["motifs"]
    if "petals" in keys and isinstance(photo.get("petals"), int) and photo["petals"] > 0:
        ov["petals"] = photo["petals"]
    if "stones_per_petal" in keys and isinstance(photo.get("stones_per_petal"), int) and photo["stones_per_petal"] > 0:
        ov["petal_line"] = photo["stones_per_petal"]
    if "head_height" in keys and _norm(photo.get("head_height")) in ("flush", "low", "medium", "high"):
        ov["head_height"] = _norm(photo["head_height"])  # the reading's height class, which sets the head's lift
    if "pave_size" in keys and _norm(photo.get("pave_size")) in PAVE_FILL:
        ov["pave_fill"] = PAVE_FILL[_norm(photo["pave_size"])]
    if "pave_extent" in keys and _norm(photo.get("pave_extent")) in PAVE_TO_DEG:
        ov["pave_to_deg"] = PAVE_TO_DEG[_norm(photo["pave_extent"])]
    if "pave_per_side" in keys and isinstance(photo.get("pave_per_side"), int) and photo["pave_per_side"] > 0:
        ov["pave_per_side"] = photo["pave_per_side"]
    if "pave_rows" in keys and isinstance(photo.get("pave_rows"), int) and photo["pave_rows"] > 0:
        ov["pave_rows"] = photo["pave_rows"]
    if "head_rails" in keys and isinstance(photo.get("head_rails"), int):
        ov["head_rails"] = photo["head_rails"]
    if "band_width" in keys and _norm(photo.get("band_width")) == "thin":
        ov["band_section"] = "designer"  # the sketch's blobby section loses to the designers' thin band
    handled = {"band_layout", "front_lines", "motifs", "petals", "stones_per_petal", "head_height", "pave_size",
               "pave_extent", "band_width", "pave_per_side", "pave_rows", "head_rails"}
    open_ += [m for m in found if m["key"] not in handled]
    return ov, open_
