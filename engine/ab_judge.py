"""Blind A/B judge for launch gate part C (founder ledger #54, issue #196): two pieces of the same design, shown
side by side unlabelled and in random order, and a vision judge picks the better one for a gold factory and for a
buyer, and says which has the better finish. A second rubric compares our render with public high-jewelry
catalogue shots (Van Cleef & Arpels, Cartier, Graff, Bulgari) on finish and render quality only.

Same provider pattern as engine/judge.py (ledger #35): during development the judgments are made in Claude
sessions and recorded as data (`RecordedABProvider`); the launch run uses `AnthropicABProvider`.

The order is a pure function of the pair id and a salt (`order`), so the sheet is reproducible but the judge cannot
know which side is the engine: the key lives only in the run's result JSON, never on the sheet.
"""
from __future__ import annotations

import base64
import hashlib
import io
import json
from dataclasses import dataclass, field
from pathlib import Path

from PIL import Image, ImageDraw
import model_answer

CHOICES = ("A", "B", "tie")
QUESTIONS = ("factory", "buyer", "finish")
SALT = "part-c-v1"

AB_RUBRIC = """You see two gold jewelry pieces, A (left) and B (right), made to the SAME design. One was built by a
senior CAD designer, the other by software; you are not told which. Judge as the head of CAD at a high-jewelry house
(Van Cleef & Arpels level) would.

factory: which file would a gold factory rather cast and finish: clean, castable construction, even walls, crisp
         seats/prongs/beads, nothing to fix at the bench?
buyer:   which piece would a buyer rather receive: looks more precious, better proportioned, more refined?
finish:  which has the better surface finish: mirror polish without lumps or ripples, crisp intentional edges,
         machine-even beads/milgrain/prong tips, true symmetry where the design is symmetric?

Answer "A", "B" or "tie" for each (tie only when you genuinely cannot tell them apart), with a short reason.
Return JSON: {"factory": "A|B|tie", "buyer": "A|B|tie", "finish": "A|B|tie", "reason": "..."}"""

HOUSE_RUBRIC = """Image 1 is our render of a gold piece. The other images are catalogue photographs of high-jewelry
gold pieces from houses such as Van Cleef & Arpels, Cartier, Graff and Bulgari. They are a QUALITY reference only:
ignore the design, judge only finish and render quality.

finish: 1-5, our metal surface against theirs (5 = as flawless: mirror polish, crisp edges, even beads; 3 = clearly
        lower: soft edges or visible lumps; 1 = rough or blobby).
render: 1-5, our image against theirs (5 = could sit on their catalogue page; 3 = clearly a lesser render; 1 = poor).
indistinguishable: true only if a jeweller could not tell our piece's finish from theirs.
Return JSON: {"finish": 1-5, "render": 1-5, "indistinguishable": true|false, "reason": "..."}"""


def order(pair_id: str, salt: str = SALT) -> dict:
    """{'A': 'engine'|'designer', 'B': the other}: a hash of the id, so about half the pairs put the engine left."""
    left = "engine" if int(hashlib.sha256(f"{salt}:{pair_id}".encode()).hexdigest(), 16) % 2 == 0 else "designer"
    return {"A": left, "B": "designer" if left == "engine" else "engine"}


def sheet(img_a, img_b, out: Path, cell: int = 1024) -> Path:
    """The A/B sheet: two images side by side, labelled only A and B, on white."""
    ims = [Image.open(p).convert("RGBA") if not isinstance(p, Image.Image) else p.convert("RGBA")
           for p in (img_a, img_b)]
    W = Image.new("RGB", (2 * cell + 30, cell + 60), "white")
    d = ImageDraw.Draw(W)
    for i, im in enumerate(ims):
        im.thumbnail((cell, cell))
        bg = Image.new("RGBA", im.size, "white")
        bg.alpha_composite(im)
        x = i * (cell + 30) + (cell - im.width) // 2
        W.paste(bg.convert("RGB"), (x, 50 + (cell - im.height) // 2))
        d.text((i * (cell + 30) + cell // 2 - 6, 12), "AB"[i], fill="black")
    out.parent.mkdir(parents=True, exist_ok=True)
    W.save(out, quality=92)
    return out


@dataclass
class ABJudgment:
    choices: dict                     # question → A / B / tie
    reason: str = ""
    provider: str = ""

    def preferred(self, key: dict) -> dict:
        """question → engine / designer / tie, decoded with the pair's order key."""
        return {q: ("tie" if c == "tie" else key[c]) for q, c in self.choices.items()}


def parse_ab(data: dict, provider: str = "") -> ABJudgment:
    ch = {}
    for q in QUESTIONS:
        c = data.get(q)
        if c not in CHOICES:
            raise ValueError(f"{q}={c!r}: one of {CHOICES}")
        ch[q] = c
    return ABJudgment(ch, data.get("reason", ""), provider)


@dataclass
class HouseJudgment:
    finish: int
    render: int
    indistinguishable: bool
    reason: str = ""
    provider: str = ""
    refs: list = field(default_factory=list)


def parse_house(data: dict, provider: str = "") -> HouseJudgment:
    f, r, ind = int(data["finish"]), int(data["render"]), data["indistinguishable"]
    if not (1 <= f <= 5 and 1 <= r <= 5) or not isinstance(ind, bool):
        raise ValueError(f"bad house judgment {data}")
    return HouseJudgment(f, r, ind, data.get("reason", ""), provider, list(data.get("refs") or []))


class RecordedABProvider:
    """Replays A/B and house judgments recorded as data: {"ab": {pair: {...}}, "house": {pair: {...}}}."""

    def __init__(self, path_or_dict, name: str = "recorded"):
        self.name = name
        d = path_or_dict if isinstance(path_or_dict, dict) else json.loads(Path(path_or_dict).read_text())
        self.ab, self.house = d.get("ab", {}), d.get("house", {})

    def judge_ab(self, sheet_image, key: str) -> ABJudgment:
        if key not in self.ab:
            raise KeyError(f"no recorded A/B judgment for {key!r}")
        rec = self.ab[key]
        return parse_ab(rec, rec.get("judge", self.name))

    def judge_house(self, ours, refs, key: str) -> HouseJudgment:
        if key not in self.house:
            raise KeyError(f"no recorded house judgment for {key!r}")
        rec = self.house[key]
        return parse_house(rec, rec.get("judge", self.name))


def _b64(im, max_side: int = 1568) -> str:
    im = (Image.open(im) if not isinstance(im, Image.Image) else im).convert("RGB")
    im.thumbnail((max_side, max_side))
    buf = io.BytesIO()
    im.save(buf, "PNG")
    return base64.standard_b64encode(buf.getvalue()).decode()


class AnthropicABProvider:
    """The launch run: Claude through the Anthropic API (ANTHROPIC_API_KEY), same rubric, JSON out."""

    def __init__(self, model: str = "claude-opus-5-6", client=None):
        self.model, self.name, self._client = model, f"anthropic:{model}", client

    def _ask(self, content, parse):
        if self._client is None:
            import anthropic
            self._client = anthropic.Anthropic()
        request = {"model": self.model, "max_tokens": 16000,            # thinking counts against it
                   "messages": [{"role": "user", "content": content}]}
        return model_answer.ask(
            self._client.messages.create, request,
            lambda text: parse(json.loads(text[text.index("{"): text.rindex("}") + 1]), self.name), "A/B judge")[0]

    def judge_ab(self, sheet_image, key: str) -> ABJudgment:
        content = [{"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": _b64(sheet_image)}},
                   {"type": "text", "text": AB_RUBRIC}]
        return self._ask(content, parse_ab)

    def judge_house(self, ours, refs, key: str) -> HouseJudgment:
        content = [{"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": _b64(ours)}}]
        content += [{"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": _b64(r, 768)}}
                    for r in refs]
        content.append({"type": "text", "text": HOUSE_RUBRIC})
        return self._ask(content, parse_house)
