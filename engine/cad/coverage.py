"""What the reading asks for against what the design carries: nothing read off the photo is lost without a word.

Every field of a DesignSpec that names something to build is one *ask* (`asks`): the shank's style and section, the
head's style and gallery, every technique, every motif, openwork, and every stone group with its count. Every
`intent.Element` claims the asks it answers (`Element.covers`), and every `intent.StoneIntent` its group. What nobody
claims is a gap (`gaps`): the intent lists it in `DesignIntent.missing`, and cad.plan.build refuses the design with a
PlanGap that names it. Without this a signet was built as its bare shank and a counted row lost half its stones.

Keys are the reading's own words: `shank.style`, `shank.profile`, `head.style`, `head.gallery`, `openwork`,
`technique:<id>`, `motif:<id>`, `finding:<id>`, `part:<id>`, `stones[i]`. They are the same for every category.
"""
from __future__ import annotations

from dataclasses import dataclass

MELEE_SETTINGS = ("pave", "bead")
MELEE_ROLES = ("accent", "halo", "melee")
MELEE_LOSS = 0.05  # share of a melee group a builder may drop for a stated reason (a bead with no metal under it);
#                    a centre, side or claw-set stone is never dropped


@dataclass(frozen=True)
class Ask:
    """One thing the reading names. key: the field; what: its value, in the reading's words."""
    key: str
    what: str


def is_melee(group) -> bool:
    return group.setting in MELEE_SETTINGS and group.role in MELEE_ROLES


def asks(spec) -> list[Ask]:
    """Everything the reading asks the builders for, except the stones (`stone_gaps` counts them). A finding that is
    bought, not cast (a chain), is claimed by the element it hangs on."""
    out = []
    if spec.shank is not None:
        if spec.shank.style:
            out.append(Ask("shank.style", spec.shank.style))
        if spec.shank.profile:
            out.append(Ask("shank.profile", spec.shank.profile))
        if spec.shank.open:
            out.append(Ask("shank.open", "a band open at the head"))
    if spec.head is not None:
        if spec.head.style and spec.head.style != "head.none_band":  # a band with no head asks for no head
            out.append(Ask("head.style", spec.head.style))
        if spec.head.gallery:
            out.append(Ask("head.gallery", spec.head.gallery))
    out += [Ask(f"technique:{t}", t) for t in dict.fromkeys(spec.techniques)]
    out += [Ask(f"motif:{m}", m) for m in dict.fromkeys(spec.motifs)]
    if spec.openwork:
        out.append(Ask("openwork", "an openwork piece"))
    out += [Ask(f"finding:{f}", f) for f in dict.fromkeys(f.type for f in spec.findings)]
    out += [Ask(f"part:{p.id}", f"{p.role} {p.id}") for p in spec.parts]
    return out


def counts(spec, stones, corrected: dict[int, int] | None = None) -> list[dict]:
    """Per stone group: what the reading counted, what the design asks for (`corrected`: the photo judge's recount, or a
    documented rule such as a petal being a line of stones) and how many stones were laid. The sum of `asked` is the stone count the finished piece is graded on."""
    corrected = corrected or {}
    return [{"group": i, "role": g.role, "shape": g.shape, "arrangement": g.arrangement, "setting": g.setting,
             "melee": is_melee(g), "read": int(g.count), "asked": int(corrected.get(i, g.count)),
             "by": "correction" if i in corrected else "reading", "laid": sum(s.group == i for s in stones)}
            for i, g in enumerate(spec.stones)]


def allowed_loss(row: dict) -> int:
    """How many stones of a group a builder may leave out: whole melee stones within MELEE_LOSS, else none."""
    return int(MELEE_LOSS * row["asked"]) if row["melee"] else 0


def stone_gaps(rows: list[dict]) -> list[dict]:
    """The groups whose laid stones are not the asked ones."""
    return [{"key": f"stones[{r['group']}]",
             "what": f"{r['asked']} x {r['shape']} ({r['role']}, {r['arrangement']}, {r['setting']})",
             "why": f"{r['laid']} laid" if r["laid"] else "no layout rule for it"}
            for r in rows if not 0 <= r["asked"] - r["laid"] <= allowed_loss(r)]


def gaps(spec, elements, rows: list[dict]) -> list[dict]:
    """Every ask no element claims and every stone group not laid in full: [{key, what, why}]."""
    claimed = {k for e in elements for k in e.covers}
    out = [{"key": a.key, "what": a.what, "why": "no builder claims it"} for a in asks(spec) if a.key not in claimed]
    return out + stone_gaps(rows)


def expected_stones(intent: dict) -> int:
    """The stones a built intent (its dict) is graded on; a recorded intent without counts expects what it holds."""
    return int(intent["expected_stones"]) if intent.get("counts") else len(intent.get("stones") or [])


def sentence(missing: list[dict]) -> str:
    return "; ".join(f"{m['key']} = {m['what']}: {m['why']}" for m in missing)
