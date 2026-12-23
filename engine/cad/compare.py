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

No agent grades its own build (ledger #66 rule R2). Every answer records who judged it: `judge` (JUDGES) and
`judge_id` (the judging session's id, or the API run's id). `accepted` refuses an answer with no judge id, one
marked unverified, and one whose judge id is the building session's own; the job then stops with a request, as if
there were no answer. The answers recorded before R2 are migrated as judge "unverified-self" (judge_id null), so
none of them decides a build until a separate session or the API judge answers its sheet again. The format stays
backward compatible: `photo`, `cad`, `notes` as before, plus `judge`, `judge_id` and, from the API judge
(tools/judge_sheets.py, workflow judge.yml), `rubric` (engine/judge.py rubric v3 on the same sheet).

    sheet(photo, renders, out); m = mismatches(answers); corrections(m) -> overrides
"""
from __future__ import annotations

import base64
import hashlib
import json
import time
from pathlib import Path
import preprocess

ROOT = Path(__file__).resolve().parents[2]
ANSWERS = ROOT / "analysis" / "compare" / "answers.json"
ROUNDS = 3
# who judged an answer: a separate Claude session (daily checks), the calibrated API judge (scoreboard numbers), or
# an answer recorded before rule R2 by the session that built the ring (never accepted)
JUDGES = ("session", "anthropic-v3", "unverified-self")
SESSION_ENV = ("JC_SESSION_ID", "CLAUDE_CODE_REMOTE_SESSION_ID", "CLAUDE_CODE_SESSION_ID")


def session_id() -> str | None:
    """This Claude session's id (JC_SESSION_ID overrides), normalised: cse_X and session_X are the same session."""
    import os
    for k in SESSION_ENV:
        if os.environ.get(k):
            return norm_id(os.environ[k])
    return None


def norm_id(i) -> str | None:
    if not i:
        return None
    i = str(i).strip()
    for p in ("cse_", "session_"):
        if i.startswith(p):
            return "session_" + i[len(p):]
    return i


def accepted(rec: dict, builder_id: str | None) -> tuple[bool, str]:
    """May this answer decide a build made by `builder_id`? (rule R2: no agent grades its own build)."""
    judge, jid = rec.get("judge"), norm_id(rec.get("judge_id"))
    if judge == "unverified-self":
        return False, "unverified: recorded by the building session before rule R2"
    if judge not in JUDGES:
        return False, f"no judge recorded ({judge!r})"
    if not jid:
        return False, "no judge id"
    if builder_id and jid == norm_id(builder_id):
        return False, f"judged by the building session itself ({jid})"
    return True, "ok"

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
    "centre_orientation": (("none", "north_south", "east_west", "kite"),
                           "Seen from above, how does the main stone lie: its long side (or a square's sides) along the "
                           "finger (north_south), across it (east_west), or a square turned 45 degrees so its corners "
                           "point along and across the finger (kite); 'none' if there is no single main stone?"),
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
    "motif_pose": (("none", "lies", "tilted", "upright"), "How does the main motif sit: lies (flat on the band), "
                                                           "tilted (sits into the band at an angle), upright (stands "
                                                           "on top, pendant-like), or none (no motif)?"),
    "defects": ("str", "Look closely at every part: is anything broken, sliced, malformed, floating, missing or "
                       "asymmetric where it should match (claw tips, beads, seats without stones, gaps)? List each, "
                       "or 'none'. (For the photo: 'none'.)"),
}
PAVE_FILL = {"tiny": 0.33, "half": 0.5, "most": 0.75}             # a band's pave stone over the band's width
PAVE_TO_DEG = {"shoulders": 60.0, "half": 95.0, "most": 135.0, "full": 175.0}  # how far round from the head
# the answers that decide "the same ring"; motif_kind is free text, compared loosely
STRUCTURAL = ("front_lines", "band_layout", "head", "centre_stones", "motifs", "petals", "stones_per_petal", "pave",
              "head_height", "head_vs_band", "head_outline", "pave_size", "pave_extent", "band_width", "pave_per_side", "pave_rows", "head_rails",
              "motif_pose", "centre_orientation")


class Pending(Exception):
    """No answer yet for this sheet: the session (development) answers the request, then the job runs again."""

    def __init__(self, request: dict):
        super().__init__(f"compare: waiting for the session's answers to {request['sheet']}")
        self.request = request


ZOOM_GRID = 2            # the sheet's zoom rows: the subject split 2 x 2, each quarter enlarged
DETAIL_MIN_PX = 12.0     # below this many pixels across, a stone cannot be counted reliably: ask for a closer photo
#                          (H6: ~11 px, the founder could see its two pave rows, the session could not count them)
MELEE_MM = 0.8           # the smallest melee assumed when the reading's size is larger (readings overestimate it)


def subject_box(im, pad: float = 0.04):
    """The jewellery's box in a photo or render: pixels away from the border colour (a product photo's plain
    background, a render's black), padded."""
    import numpy as np
    a = np.asarray(im.convert("RGB"), float)
    border = np.median(np.r_[a[0], a[-1], a[:, 0], a[:, -1]], axis=0)
    m = np.abs(a - border).sum(axis=2) > 40
    if not m.any():
        return (0, 0, im.width, im.height)
    ys, xs = np.nonzero(m)
    x0, x1, y0, y1 = xs.min(), xs.max(), ys.min(), ys.max()
    px, py = pad * (x1 - x0), pad * (y1 - y0)
    return (max(0, int(x0 - px)), max(0, int(y0 - py)), min(im.width, int(x1 + px)), min(im.height, int(y1 + py)))


def zooms(im, n: int = ZOOM_GRID, overlap: float = 0.15):
    """The subject in n x n overlapping crops at the photo's own pixels (a plain resize to show them: nothing is
    invented, unlike an AI upscaler, which draws stones and claws that may not be there)."""
    x0, y0, x1, y1 = subject_box(im)
    w, h = (x1 - x0) / n, (y1 - y0) / n
    out = []
    for j in range(n):
        for i in range(n):
            out.append(im.crop((int(max(x0, x0 + i * w - overlap * w)), int(max(y0, y0 + j * h - overlap * h)),
                                int(min(x1, x0 + (i + 1) * w + overlap * w)), int(min(y1, y0 + (j + 1) * h + overlap * h)))))
    return out


# what the judge is told of the sheet's tiles: the photo's own zooms are the photo, never our CAD
SHEET_LAYOUT = ("One sheet of labelled tiles. Row 1: 'photo' is a customer's photo of a ring, the tiles 'CAD ...' after it "
                "are renders of our CAD model of it. Row 2, 'photo zoom ...': the customer's photo again, enlarged. "
                "Row 3, 'CAD hero zoom ...': our CAD render, enlarged.")


def sheet(photo, renders, out, size: int = 640):
    """The judge's sheet. Row 1: the photo, then the CAD renders. Row 2: the photo's subject in quarters at its own
    pixels (the founder saw H6's two pave rows that the whole photo hid). Row 3: the CAD hero in the same quarters.
    Returns (path, sha256)."""
    from PIL import Image, ImageDraw
    ph = preprocess.open_photo(photo).convert("RGB")
    rs = [(f"CAD {Path(r).stem}", Image.open(r).convert("RGB")) for r in renders]
    hero = next((im for lab, im in rs if lab.endswith("hero")), rs[0][1] if rs else ph)
    rows = [[("photo", ph)] + rs,
            [(f"photo zoom {k + 1} (own pixels)", z) for k, z in enumerate(zooms(ph))],
            [(f"CAD hero zoom {k + 1}", z) for k, z in enumerate(zooms(hero))]]
    cols = max(len(r) for r in rows)
    W = Image.new("RGB", (size * cols, (size + 28) * len(rows)), "white")
    d = ImageDraw.Draw(W)
    for ri, row in enumerate(rows):
        for i, (label, im) in enumerate(row):
            im = im.copy()
            k = min(size / im.width, size / im.height)
            im = im.resize((max(1, int(im.width * k)), max(1, int(im.height * k))), Image.LANCZOS)
            y = ri * (size + 28)
            W.paste(im, (size * i + (size - im.width) // 2, y + 28 + (size - im.height) // 2))
            d.text((size * i + 8, y + 8), label, fill="black")
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    W.save(out, quality=90)
    return out, hashlib.sha256(out.read_bytes()).hexdigest()[:16]


def detail(photo, spec, id_mm: float, mask=None) -> dict:
    """How many pixels the photo gives its smallest stone: the subject's width spans about the ring's outside
    diameter (ID + 2 x a 1.8 mm band), and the reading sizes the stones against the finger. Under DETAIL_MIN_PX the
    counts the judge makes are uncertain and the customer is asked for a closer photo (never invented by upscaling)."""
    import numpy as np
    im = preprocess.open_photo(photo)
    if mask is not None and np.asarray(mask).any():  # the job's own matte of the piece (engine/preprocess.py)
        ys, xs = np.nonzero(np.asarray(mask))
        x0, y0, x1, y1 = int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())
    else:
        x0, y0, x1, y1 = subject_box(im)
    # the width: in a three-quarter view it spans the ring's outside diameter; the height adds the head (H6's
    # princess made a height-based scale 1.5 x too fine)
    px_per_mm = (x1 - x0) / (id_mm + 2 * 1.8)
    sizes = []
    for g in getattr(spec, "stones", []) or []:
        if getattr(g, "size_mm_est", None):
            sizes.append(float(g.size_mm_est))
        elif getattr(g, "size_rel", None) and getattr(g, "size_ref", None) == "finger_id":
            sizes.append(float(g.size_rel) * id_mm)
    # melee no larger than MELEE_MM: readings overestimate it (H6's "0.07 x ID" pave is two rows of ~0.6 mm)
    d = min(min(sizes), MELEE_MM) if sizes else None
    px = round(d * px_per_mm, 1) if d else None
    coarse = px is not None and px < DETAIL_MIN_PX
    rep = {"photo_px": [im.width, im.height], "subject_px": [x1 - x0, y1 - y0], "px_per_mm": round(px_per_mm, 1),
           "smallest_stone_mm": round(d, 2) if d else None, "smallest_stone_px": px,
           "verdict": "warn" if coarse else "pass"}
    if coarse:
        rep["request"] = (f"The small stones are only about {px:.0f} pixels across in this photo, too few to count "
                          "them reliably. Please send a closer, sharper photo of the band and the small stones.")
    return rep


def build_digest(mesh, gems=()) -> str:
    """The build a sheet shows, independent of tessellation order (OCC and manifold3d do not repeat it run to run):
    the metal's volume (0.1 mm3), area (1 mm2) and bounding box (0.01 mm), and its stones. Two runs of the same
    build get the same answers; a change to the ring asks again."""
    import numpy as np
    key = [round(float(mesh.volume), 1), round(float(mesh.area)), *np.round(mesh.bounds, 2).ravel().tolist()]
    st = sorted((g.shape, tuple(np.round(g.size_mm, 2)), tuple(np.round(g.position, 2))) for g in gems)
    return hashlib.sha256(repr((key, st)).encode()).hexdigest()[:16]


def request(design: str, rnd: int, sheet_path, digest: str, builder_id: str | None = None,
            refused: str | None = None) -> dict:
    return {"design": design, "round": rnd, "sheet": str(sheet_path), "sheet_sha": digest,
            "builder_id": builder_id, **({"refused": refused} if refused else {}),
            "judge_rule": "answer from a different session than builder_id, or through judge.yml (rule R2)",
            "answer_into": str(ANSWERS), "questions": {k: {"values": v[0] if isinstance(v[0], tuple) else v[0],
                                                           "ask": v[1]} for k, v in QUESTIONS.items()},
            "format": {"photo": {k: "..." for k in QUESTIONS}, "cad": {k: "..." for k in QUESTIONS},
                       "notes": "anything else the CAD lacks or adds"}}


class SessionProvider:
    """Development judge: the answers recorded by a separate judging session or by the API judge, by design and
    sheet digest (a new build is a new sheet: never judged by an older build's answers). An answer `accepted`
    refuses (no judge id, unverified, the builder's own) is no answer: the job stops with a request.
    builder_id: the session building the ring (default: this session)."""
    name = "session"

    def __init__(self, path=ANSWERS, builder_id: str | None = None):
        self.path = Path(path)
        self.builder_id = norm_id(builder_id) or session_id()

    def answer(self, design: str, rnd: int, sheet_path, digest: str) -> dict:
        data = json.loads(self.path.read_text()) if self.path.exists() else {}
        rec = (data.get(design) or {}).get(digest)
        if rec is None:
            raise Pending(request(design, rnd, sheet_path, digest, self.builder_id))
        ok, why = accepted(rec, self.builder_id)
        if not ok:
            raise Pending(request(design, rnd, sheet_path, digest, self.builder_id, refused=why))
        return rec

    @staticmethod
    def record(design: str, digest: str, answers: dict, path=ANSWERS, judge_id: str | None = None,
               judge: str = "session", builder_id: str | None = None):
        """Record a judging session's answers. judge_id: that session's id (required); builder_id: the session that
        built the ring (the request's builder_id): the same id is refused."""
        if judge not in JUDGES:
            raise ValueError(f"judge must be one of {JUDGES}, got {judge!r}")
        rec = {**answers, "judge": judge, "judge_id": norm_id(judge_id)}
        if judge != "unverified-self":
            ok, why = accepted(rec, builder_id)
            if not ok:
                raise ValueError(f"refused: {why}")
        path = Path(path)
        data = json.loads(path.read_text()) if path.exists() else {}
        data.setdefault(design, {})[digest] = rec
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, indent=1, sort_keys=True))


class Refused(RuntimeError):
    """The live judge will not answer this sheet: asking again changes nothing."""


class AnthropicProvider:
    """Launch judge: the same questions through the API (ANTHROPIC_API_KEY). Not used in development."""

    def __init__(self, model: str = "claude-opus-5-6", client=None):
        self.model, self.name, self._client = model, f"anthropic-v3:{model}", client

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
        text = (SHEET_LAYOUT + " Answer every question for the photo and, separately, for the CAD:\n"
                + "\n".join(f"- {k}: {v[1]}" for k, v in QUESTIONS.items()))
        resp = self._client.messages.create(
            model=self.model, max_tokens=4000,
            output_config={"format": {"type": "json_schema", "schema": schema}},
            messages=[{"role": "user", "content": [
                {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": img}},
                {"type": "text", "text": text}]}])
        if getattr(resp, "stop_reason", None) == "refusal":
            raise Refused("the API judge refused the sheet")
        if getattr(resp, "stop_reason", None) == "schema_enforcement_failed":
            raise RuntimeError("the API judge gave an answer outside the questions' form")
        ans = json.loads(next(b.text for b in resp.content if b.type == "text"))
        return {**ans, "judge": "anthropic-v3", "judge_id": f"anthropic-v3:{self.model}:{getattr(resp, 'id', '')}"}


def ask(judge, design: str, rnd: int, sheet_path, digest: str, waits=None, sleep=time.sleep) -> dict:
    """The judge's answer. A live judge that cannot be reached or answers half is asked again after each of `waits`
    (default judge.WAITS): an outage says nothing about the piece. A missing recorded answer and a refusal stand."""
    if waits is None:
        from judge import WAITS as waits
    for wait in (*waits, None):
        try:
            return judge.answer(design, rnd, sheet_path, digest)
        except (Pending, Refused):
            raise
        except Exception as e:  # noqa: BLE001 - whatever the client raises
            if wait is None:
                raise
            print(f"compare: the judge gave no answer ({e!r:.200}); asked again in {wait} s")
            sleep(wait)


def migrate_unverified(path=ANSWERS) -> int:
    """Mark every answer recorded without a judge as judge 'unverified-self' (rule R2). Returns how many."""
    path = Path(path)
    data = json.loads(path.read_text())
    n = 0
    for recs in data.values():
        for rec in recs.values():
            if "judge" not in rec:
                rec["judge"], rec["judge_id"] = "unverified-self", None
                n += 1
    path.write_text(json.dumps(data, indent=1, sort_keys=True))
    return n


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
        elif lay == "bypass" and n >= 1:
            ov.update(layout="bypass", arms=n)  # two lines: an eye (H2); one: a twist past the head (H6)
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
    if "centre_orientation" in keys and _norm(photo.get("centre_orientation")) in ("north_south", "east_west", "kite"):
        ov["orientation"] = _norm(photo["centre_orientation"])  # cad.intent turns the centre (DesignSpec orientation)
    if "head_rails" in keys and isinstance(photo.get("head_rails"), int):
        ov["head_rails"] = photo["head_rails"]
    if "band_width" in keys and _norm(photo.get("band_width")) == "thin":
        ov["band_section"] = "designer"  # the sketch's blobby section loses to the designers' thin band
    elif "band_width" in keys and _norm(photo.get("band_width")) == "wide":
        ov["band_width"] = "wide"  # a wide shank that widens into its head (H1; cad.shanks.flare_w)
    if "motif_pose" in keys and _norm(photo.get("motif_pose")) in ("lies", "tilted", "upright"):
        from cad.ornaments import POSE_TILT
        ov["motif_tilt"] = POSE_TILT[_norm(photo["motif_pose"])]  # how far a motif stands up from the band (H3)
    # a mismatch is handled only when an override came of it; every other one stays open, by name
    answered = {k for k, made in CORRECTED_BY.items() if any(o in ov for o in made)}
    open_ += [m for m in found if m["key"] not in answered and m not in open_]
    return ov, open_


# the judge's question -> the overrides that answer it
CORRECTED_BY = {"band_layout": ("layout",), "front_lines": ("layout",), "motifs": ("motifs",), "petals": ("petals",),
                "stones_per_petal": ("petal_line",), "head_height": ("head_height",), "pave_size": ("pave_fill",),
                "pave_extent": ("pave_to_deg",), "pave_per_side": ("pave_per_side",), "pave_rows": ("pave_rows",),
                "centre_orientation": ("orientation",), "head_rails": ("head_rails",),
                "band_width": ("band_section", "band_width"), "motif_pose": ("motif_tilt",)}
