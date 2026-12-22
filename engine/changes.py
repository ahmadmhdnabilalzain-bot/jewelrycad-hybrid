"""What a customer wants different about the design itself: "a thinner band", "a bigger stone", "without the halo".

    asked = read("a much thinner band")          # Wish: the edits it means, or None when it is about anything else
    plan  = settle(spec, wishes, ...)            # the edited reading and the design overrides; impossible wishes out
    said  = answers(plan, before, after)         # [{'text', 'applied', 'note'?}], from what was measured

Three rules:
- A wish is read strictly. Every word has to be understood, or the wish is not made and the customer is told so:
  "thinner prongs" is no thinner band, and "engrave Sara" is not read at all.
- A wish changes the reading (its stones) or overrides the design (band, head, flowers: cad.intent). The build, its
  minimum sizes and every quality check stay the same, so a wish can never make a piece that cannot be cast.
- A wish is `applied` only when `measure` finds it on the built piece, against the same piece built without wishes.

The order's own changes (karat, gold colour, stone type, size) never come here: contract.plan_changes makes them.
"""
from __future__ import annotations

import copy
import json
import re
from dataclasses import dataclass, field

import numpy as np

STEP = {'little': 0.10, 'normal': 0.20, 'much': 0.35}  # how far "a bit wider", "wider" and "much wider" go
HEIGHTS = ('flush', 'low', 'medium', 'high')           # design_spec.HEIGHT_CLASSES, lowest first
SMALL_ROLES = ('accent', 'melee', 'side', 'station')


ABSENT = "this design doesn't have that"


class Cannot(Exception):
    """The design cannot take a wish; the message is for the customer."""


@dataclass(frozen=True)
class Edit:
    what: str            # a key of PROPERTIES
    how: str             # 'scale' (value: factor) | 'set' (value: mm or a number) | 'step' (value: +1 / -1) | 'remove'
    value: float = 0.0


@dataclass
class Wish:
    text: str
    edits: tuple = ()
    note: str | None = None      # why it is not made, in the customer's words
    ok: bool = False             # the design takes it (its effect is still to be measured)


@dataclass
class Plan:
    spec: object                 # the reading with the wishes in it
    overrides: dict              # for cad.intent.design_intent
    wishes: list = field(default_factory=list)

    @property
    def edits(self) -> list:
        return [e for w in self.wishes if w.ok for e in w.edits]


# ---------------------------------------------------------------- the words

LESS = {'thinner', 'slimmer', 'narrower', 'smaller', 'lower', 'fewer', 'less', 'shorter', 'flatter', 'finer', 'daintier'}
MORE = {'thicker', 'wider', 'broader', 'chunkier', 'bigger', 'larger', 'higher', 'taller', 'more'}
SAME = {'thin': 'thinner', 'slim': 'slimmer', 'narrow': 'narrower', 'small': 'smaller', 'low': 'lower', 'thick': 'thicker',
        'wide': 'wider', 'big': 'bigger', 'large': 'larger', 'high': 'higher', 'tall': 'taller'}  # "make the band thin"
# the part's words -> what "smaller"/"bigger" of it changes. The longest name is looked for first
PARTS = {
    'band': 'band', 'shank': 'band',
    'centre stone': 'centre', 'center stone': 'centre', 'main stone': 'centre', 'middle stone': 'centre',
    'centre diamond': 'centre', 'center diamond': 'centre', 'main diamond': 'centre', 'stone': 'centre', 'diamond': 'centre',
    'small stones': 'small', 'small diamonds': 'small', 'side stones': 'small', 'side diamonds': 'small',
    'accent stones': 'small', 'little stones': 'small', 'tiny stones': 'small', 'band stones': 'small', 'pave': 'small',
    'melee': 'small', 'halo': 'halo',
    'head': 'head', 'setting': 'head', 'top': 'head',
    'flowers': 'flower', 'flower': 'flower', 'petals': 'petals',
}
BAND_WORDS = {'thinner': ('band_width', 'band_thickness'), 'slimmer': ('band_width', 'band_thickness'),
              'finer': ('band_width', 'band_thickness'), 'daintier': ('band_width', 'band_thickness'),
              'thicker': ('band_width', 'band_thickness'), 'chunkier': ('band_width', 'band_thickness'),
              'bigger': ('band_width', 'band_thickness'), 'larger': ('band_width', 'band_thickness'),
              'smaller': ('band_width', 'band_thickness'),
              'narrower': ('band_width',), 'wider': ('band_width',), 'broader': ('band_width',)}
HEIGHT_WORDS = {'lower', 'flatter', 'shorter', 'higher', 'taller'}
MUCH, LITTLE = {'much', 'lot', 'far', 'really', 'very', 'way'}, {'bit', 'little', 'slightly', 'touch', 'somewhat'}
NUMBERS = {w: i for i, w in enumerate('zero one two three four five six seven eight nine ten eleven twelve'.split())}
# words with no wish of their own; any other word left over makes the wish unread
FILLER = frozenset((
    'please make it to the a an of my this its on in i we want would like could can you change have has be with is are so '
    'as but ring piece design should need needs give me each one').split()) - {'one'}


def _amount(words: set) -> float:
    return STEP['much' if words & MUCH else 'little' if words & LITTLE else 'normal']


def read(text: str) -> tuple:
    """The edits one wish means, () when it is about anything else or not wholly understood."""
    t = re.sub(r"[^\w\s.'-]", ' ', text.lower().replace('pavé', 'pave').replace("i'd", 'i')).strip(' .')
    t = re.sub(r'(\d)\s*mm\b', r'\1 mm', t)
    part = None
    for name in sorted(PARTS, key=len, reverse=True):
        t, n = re.subn(rf'\b{name}\b', ' ', t, count=1)
        if n:
            part = PARTS[name]
            break
    words = [SAME.get(w, w) for w in t.split()]
    left = set(words) - FILLER
    if part is None:
        return ()
    if left & {'without', 'no', 'remove'} and part in ('small', 'halo'):
        return (Edit(f'{part}_count', 'remove'),) if len(left) == 1 else ()
    number = next((float(m) for m in words if re.fullmatch(r'\d+(\.\d+)?', m)),
                  next((float(NUMBERS[w]) for w in words if w in NUMBERS), None))
    left -= {w for w in words if re.fullmatch(r'\d+(\.\d+)?', w)} | set(NUMBERS)
    if number is not None:
        return _to_number(part, number, left)
    way = left & (LESS | MORE)
    if len(way) != 1 or left - way - MUCH - LITTLE - {'than', 'now'}:
        return ()
    word, amount = next(iter(way)), _amount(left)
    up = word in MORE
    factor = 1 + amount if up else 1 - amount
    if part == 'band':
        return tuple(Edit(p, 'scale', factor) for p in BAND_WORDS.get(word, ()))
    if part == 'head':
        return (Edit('head_height', 'step', 1 if up else -1),) if word in HEIGHT_WORDS else ()
    if part == 'flower' and word in ('bigger', 'larger', 'smaller'):
        return (Edit('flower_size', 'step', 1 if up else -1),)
    if part in ('flower', 'petals', 'small') and word in ('more', 'fewer', 'less'):
        return (Edit({'flower': 'flower_count', 'petals': 'petal_count', 'small': 'small_count'}[part],
                     'scale' if part == 'small' else 'step', factor if part == 'small' else 1 if up else -1),)
    if part in ('centre', 'small') and word in ('bigger', 'larger', 'smaller'):
        return (Edit(f'{part}_size', 'scale', factor),)
    return ()


def _to_number(part: str, number: float, left: set) -> tuple:
    """"a 2 mm band", "a band 1.6 mm thick", "six petals", "20 small stones"."""
    mm = 'mm' in left
    left = left - {'mm'}
    if part == 'band' and mm and left <= {'wider', 'thicker'} and len(left) < 2:
        return (Edit('band_thickness' if left == {'thicker'} else 'band_width', 'set', number),)
    if part in ('centre', 'small') and mm and not left:
        return (Edit(f'{part}_size', 'set', number),)
    if part in ('flower', 'petals', 'small') and not mm and not left and number == int(number) > 0:
        return (Edit({'flower': 'flower_count', 'petals': 'petal_count', 'small': 'small_count'}[part], 'set', number),)
    return ()


# ---------------------------------------------------------------- the design

def _groups(spec, what: str) -> list:
    stones = spec.stones
    if what.startswith('halo'):
        return [g for g in stones if g.role == 'halo']
    if what.startswith('small'):
        return [g for g in stones if g.role in SMALL_ROLES or (g.role != 'centre' and g.count > 3)]
    main = spec.main_stone()
    return [main] if main is not None and main.setting != 'pave' else []


def _base(overrides: dict, key: str, elements: list, param: str, default: int) -> int:
    """The number the design has now: an earlier wish's, else the first flower's of the design without wishes."""
    if overrides.get(key):
        return int(overrides[key])
    return next((int(e.params[param]) for e in elements if e.template == 'ornament.flower' and param in e.params), default)


LIMITS_MM = {'band_width': (1.0, 14.0), 'band_thickness': (1.0, 3.5), 'centre_size': (1.0, 16.0), 'small_size': (0.8, 4.0)}


def edit(spec, overrides: dict, e: Edit, elements=()) -> tuple:
    """(reading, overrides) with one edit made. Raises Cannot when the design has no such part, or it cannot go there."""
    if e.how == 'set' and e.what in LIMITS_MM:
        lo, hi = LIMITS_MM[e.what]
        if not lo <= e.value <= hi:
            raise Cannot(f'that can be {lo:g} to {hi:g} mm')
    spec, ov = copy.deepcopy(spec), copy.deepcopy(overrides)
    if e.what in ('band_width', 'band_thickness'):
        if spec.shank is None:
            raise Cannot(ABSENT)
        key = 'w' if e.what == 'band_width' else 't'
        band = dict(ov.get('band') or {})
        if e.how == 'set':
            band[f'{key}_mm'] = e.value
            band.pop(key, None)
        else:
            band[key] = band.get(key, 1.0) * e.value
        ov['band'] = band
    elif e.what == 'head_height':
        now = ov.get('head_height') or (spec.head.height_class if spec.head else None)
        if now not in HEIGHTS:
            raise Cannot(ABSENT)
        i = HEIGHTS.index(now) + int(e.value)
        if not 0 <= i < len(HEIGHTS):
            raise Cannot("it's already as " + ('low' if e.value < 0 else 'high') + ' as it can be')
        ov['head_height'] = HEIGHTS[i]
    elif e.what.startswith(('flower', 'petal')):
        flowers = [x for x in elements if x.template == 'ornament.flower']
        if not flowers:
            raise Cannot(ABSENT)
        key, param, default, lo = {'flower_size': ('petal_line', 'petal_line', 2, 1),
                                   'petal_count': ('petals', 'petals', 5, 4),
                                   'flower_count': ('motifs', '', len(flowers), 1)}[e.what]
        n = int(e.value) if e.how == 'set' else _base(ov, key, flowers if param else [], param, default) + int(e.value)
        if n < lo:
            raise Cannot("it can't be made any smaller" if e.what == 'flower_size' else 'that is too few')
        ov[key] = n
    else:
        groups = _groups(spec, e.what)
        if not groups:
            raise Cannot(ABSENT)
        for g in groups:
            if e.how == 'remove':
                spec.stones = [s for s in spec.stones if s is not g]
            elif e.what.endswith('_size'):
                _resize(g, e)
            else:
                _recount(g, e, sum(x.count for x in groups))
        if e.how == 'remove':
            _without_them(spec)
    return spec, ov


def _without_them(spec):
    """The reading's names for what stood on the removed stones: a halo head is its centre's own setting again, a pave
    band a plain one, and a piece without pave has no pave work."""
    main = spec.main_stone()
    if spec.head and spec.head.style == 'head.halo' and not any(g.role == 'halo' for g in spec.stones):
        spec.head.style = 'head.bezel' if main is not None and main.setting == 'bezel' else 'head.prong_4'
        if spec.head.style == 'head.bezel':
            spec.head.gallery = None
    if not any(g.role != 'centre' for g in spec.stones):
        if spec.shank and spec.shank.style in ('shank.pave', 'shank.channel'):
            spec.shank.style = 'shank.plain'
        spec.techniques = [t for t in spec.techniques if not t.startswith('pave.')]


def _resize(g, e: Edit):
    if g.size_ref == 'finger_id' and g.size_rel and e.how == 'scale':
        g.size_rel *= e.value
    elif g.size_mm_est and e.how == 'scale':
        g.size_mm_est *= e.value
    elif e.how == 'set':  # recommend reads size_mm_est when there is no size relative to the finger
        g.size_rel, g.size_mm_est = None, e.value
    else:
        raise Cannot(ABSENT)


def _recount(g, e: Edit, total: int):
    g.count = max(1, round(g.count * (e.value if e.how == 'scale' else e.value / total)))
    g.count_visible = g.field_rel = g.rows = g.per_row = None  # they counted the photo's stones, not the wish's


TRIES = 3


def settle(spec, wishes: list, design) -> Plan:
    """Every wish that the design takes, oldest first, in one plan. design(spec, overrides) → the design intent; it is
    asked after every wish: one that it cannot build, or that changes nothing, is left out with its reason."""
    plan = Plan(spec, {}, [])
    base = None
    for w in wishes:
        wish = Wish(w['text'], read(w['text']))
        plan.wishes.append(wish)
        if not wish.edits:
            continue
        try:
            base = base or design(plan.spec, plan.overrides)
            s, ov, it = plan.spec, plan.overrides, base
            for _ in range(TRIES):  # stones come in fixed sizes and two height classes can be one height on this piece:
                for e in wish.edits:  # a step that changes nothing is followed by the next
                    s, ov = edit(s, ov, e, base.elements)
                it = design(s, ov)
                stuck = _same(it, base) or (any(e.what in ('centre_size', 'small_size') for e in wish.edits)
                                            and _sizes(it) == _sizes(base))
                if not stuck or any(e.how in ('set', 'remove') for e in wish.edits):
                    break
        except Cannot as why:
            wish.note = str(why)
            continue
        except Exception:  # noqa: BLE001 - the designer cannot place it: the design stays as it was
            wish.note = "this design can't be made that way"
            continue
        if len(it.missing or ()) > len(base.missing or ()):  # the design lost a part it had
            wish.note = "this design can't be made that way"
        elif _same(it, base):
            wish.note = "it's already like that" if wish.edits[0].how == 'set' else "it's already as far as it can go"
        else:
            wish.ok, plan.spec, plan.overrides, base = True, s, ov, it
    return plan


def _sizes(it) -> list:
    return sorted(tuple(s.size_mm) for s in it.stones)


def _same(a, b) -> bool:
    def shape(it):  # what is built, without the reasons
        d = json.loads(it.to_json())
        return json.dumps([[{k: e.get(k) for k in ('name', 'template', 'params', 'path')} for e in d['elements']],
                           d['stones']], sort_keys=True)
    return shape(a) == shape(b)


# ---------------------------------------------------------------- the answer

# the judge's questions (cad.compare.QUESTIONS) that a wish answers otherwise than the photo, on purpose
JUDGED = {'band_width': ('band_width', 'head_vs_band', 'pave_size'), 'band_thickness': (), 'head_height': ('head_height',),
          'centre_size': ('head_vs_band', 'pave_size'), 'small_size': ('pave_size', 'pave_per_side', 'pave_rows'),
          'small_count': ('pave', 'pave_size', 'pave_extent', 'pave_per_side', 'pave_rows', 'stones_per_petal', 'head_outline'),
          'halo_count': ('head', 'pave', 'head_vs_band', 'head_outline'), 'flower_size': ('stones_per_petal', 'head_vs_band'),
          'flower_count': ('motifs',), 'petal_count': ('petals', 'stones_per_petal')}


def on_purpose(plan) -> set:
    """The judge's questions where the piece differs from the photo because the customer asked for it."""
    return {q for e in plan.edits for q in JUDGED[e.what]} if plan is not None else set()


UNIT = {'band_width': ('band', 'mm wide', 0.05), 'band_thickness': ('band', 'mm thick', 0.03),
        'head_height': ('top', 'mm above the finger', 0.10), 'centre_size': ('main stone', 'mm', 0.04),
        'small_size': ('small stones', 'mm', 0.04), 'small_count': ('small stones', '', 0.5),
        'halo_count': ('small stones', '', 0.5), 'flower_size': ('flowers', 'mm across', 0.10),
        'flower_count': ('flowers', '', 0.5), 'petal_count': ('stones in a flower', '', 0.5)}
BOTTOM_DEG = 14.0  # a band is measured at its bottom, within this angle, away from the head


def measure(mesh, gems, id_mm: float | None) -> dict:
    """What the wishes are about, measured on a built piece. The band and the height need a finger hole."""
    out = {}
    sizes = sorted((float(max(g.dims)) for g in gems), reverse=True)
    small = [s for s in sizes if s < 0.75 * sizes[0]]
    if sizes:
        out['centre_size'] = sizes[0]
    out['small_count'] = out['halo_count'] = len(small)
    if small:
        out['small_size'] = float(np.median(small))
    flowers = {}
    for g in gems:
        part = str((g.extra or {}).get('part') or '')
        if part.startswith('flower_'):
            flowers.setdefault(part, []).append(g)
    if flowers:
        across = [max(np.linalg.norm(np.subtract(a.position, b.position)) for a in f for b in f) + max(f[0].dims)
                  for f in flowers.values()]
        out |= {'flower_count': len(flowers), 'flower_size': float(np.median(across)),
                'petal_count': float(np.median([len(f) for f in flowers.values()]))}
    if id_mm:
        V = np.asarray(mesh.vertices)
        r = np.hypot(V[:, 0], V[:, 2])
        at = V[np.degrees(np.arctan2(np.abs(V[:, 0]), -V[:, 2])) < BOTTOM_DEG]
        rb = np.hypot(at[:, 0], at[:, 2])
        if len(at):
            out |= {'band_width': float(np.ptp(at[:, 1])), 'band_thickness': float(rb.max() - rb.min())}
        out['head_height'] = float(V[:, 2].max() - r.min())
    return out


def answers(plan: Plan, before: dict | None, after: dict | None) -> list[dict]:
    """[{'text', 'applied', 'note'?}] for every wish. before / after: `measure` of the piece without and with them."""
    out = []
    for w in plan.wishes:
        said = {'text': w.text, 'applied': False}
        parts = {UNIT[e.what][0] for e in w.edits}
        if w.ok and before is not None and after is not None:
            seen = [_seen(e, before, after) for e in w.edits]
            made = [note or '' for ok, note in seen if ok]
            said['applied'] = bool(made)
            w.note = f"the {parts.pop()}: {'; '.join(m for m in made if m)}" if any(made) else None
        if w.note:
            said['note'] = w.note
        out.append(said)
    return out


def _seen(e: Edit, before: dict, after: dict) -> tuple[bool, str | None]:
    """(is the edit on the built piece, what to say about it)"""
    _, unit, least = UNIT[e.what]
    a, b = before.get(e.what), after.get(e.what)
    if a is None or (b is None and e.how != 'remove'):
        return False, None
    b = b or 0
    if e.what == 'petal_count':  # measured in stones: a petal has as many as the design gives it
        return abs(b - a) >= least, None
    if e.how == 'set':
        moved = abs(a - e.value) - abs(b - e.value) >= least
    else:
        up = e.how != 'remove' and e.value > (1 if e.how == 'scale' else 0)
        moved = (b - a if up else a - b) >= least
    short = e.how == 'set' and abs(b - e.value) > max(least, 0.06 * e.value)
    show = (lambda v: f'{v:.0f}') if not unit else (lambda v: f'{v:.1f}' if abs(a - b) >= 0.1 else f'{v:.2f}')
    said = f'{show(b)} {unit}'.strip() + f' (it was {show(a)}' + (', and this is as near as the design allows)' if short else ')')
    return moved, said if moved else None
