"""The finished pieces, indexed from their own folders (agent/pieces/<id>/): which one is most like a new order?

    from bench import finished
    finished.most_like('ring', {'pave.bead_set', 'motif.serpent'}, without=('the_piece_under_exam',))
    python -m bench.finished        # the score of the hard set and of the museum pieces (met*)
    python -m bench.finished --public      # every other piece, one row each, from its sign_off.json

Nothing is listed here by hand. A folder with NOTES.md or sign_off.json is a piece; its family, parts, tools and skills
are read from NOTES.md, sign_off.json and its python files each time, so a new piece is found by itself.
The verdict is only the card reading in sign_off.json's "judged" block (bench.judging.record). A verdict in the notes, or
by hand ("hand_verdict"), does not count. A sign-off marked "withdrawn" counts for nothing until the piece is signed again,
which writes sign_off.json anew. A sign-off not made under the rules as they are now reads "outdated, sign again" and
scores as not signed; the piece is still offered as a lesson.
A pair signed one side at a time has "standard left"/"standard right" (and "lightweight left"/"lightweight right"): a
version is castable only when both sides are.
The words matched are those of bench.vocabulary; ELEMENT_WORDS adds only what cannot be derived from a term's name.
"""
from __future__ import annotations

import ast
import functools
import json
import math
import re
import sys
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

from . import judging, vocabulary
from .know import ROOT, SEALED, words
from .reading import OUTSIDE
from .refs import Line

PIECES = ROOT / 'agent/pieces'
SKILLS = ROOT / 'agent/skills'
ENGINE = ROOT / 'engine'
HARD_SET = ROOT / 'analysis/bench_complex/selection.json'      # bench-complex-v1, "the hard set" (agent/EXAM.md)
OUTDATED = 'outdated, sign again'          # a sign-off made under other rules (checklist.rules_version) says nothing

# Every build frames its piece, fits or draws through a camera, traces, signs off and exports: these say nothing about
# how one piece differs from another. bench.judging is how a verdict is counted, not a tool that builds.
EVERY_BUILD = frozenset({'bench.piece', 'bench.camera', 'bench.look', 'bench.trace', 'bench.checklist', 'bench.judging',
                         'export', 'final_check'})
TOOL_PACKAGES = ('bench', 'cad', 'joints', 'seats')             # dotted names looked for in prose

# ---- words ------------------------------------------------------------------------------------------------------------

FAMILY_WORDS = {
    'ring': r'(?<!jump )(?<!seat )(?<!gallery )(?<!rail )\b(?:ring|signet)s?\b',
    'bracelet': r'\b(?:bracelet|bangle|kada|cuff(?![ -]?link))s?\b',
    'necklace': r'\bnecklaces?\b',
    'pendant': r'\b(?:pendant|key)\b',
    'earring': r'\b(?:earrings?|studs)\b',
    'brooch': r'\bbrooch\b',
    'cufflinks': r'\bcuff ?links?\b',
    'tie_bar': r'\btie[ _-](?:bar|clip)s?\b',
    'head_ornament': r'\b(?:tiara|diadem|hair ?(?:comb|pin)|tikka|passa|hilal)s?\b',
}
WEAK_FAMILY_WORDS = {'ring': r'\b(?:band|shank)\b', 'bracelet': r'\bwrist\b'}       # only when no word above is found

# A term of these sections is an everyday adjective ("open", "box", "crown"): it counts only beside its noun.
NOUN_OF = {'shank': ('shank', 'band'), 'head': ('head', 'setting'), 'chain': ('chain',), 'profile': ('profile',),
           'gallery': ('gallery',), 'bail': ('bail',), 'engraving': ('engraving',), 'style': ('style',)}
NAMED_ALONE = ('head.basket', 'head.halo', 'head.bezel', 'head.trellis', 'shank.bypass', 'shank.crossover',
               'gallery.hidden_halo')
# words know.words() treats as one, which are different terms of the vocabulary
KEPT_APART = ('filigree', 'lettering')
# parts of a term's name that mean something else when alone ("a soft brush")
NOT_ALONE = frozenset({'brushed'})

# words for vocabulary ids that their names do not give
ELEMENT_WORDS = {
    'shank.split': ('split band',),
    'shank.tapered': ('tapering band', 'tapering shank'),
    'shank.twisted': ('rope shank', 'rope band'),
    'shank.pave': ('paved shank', 'paved band', 'pave ring'),
    'shank.figure': ('body as shank', 'body as the shank'),
    'head.prong_3': ('three prongs', '3 prongs'),
    'head.prong_4': ('four prongs', '4 prongs', 'four claws', '4 claws', 'four claw', '4 square claws'),
    'head.prong_6': ('six prongs', '6 prongs', 'six claws', '6 claws'),
    'head.cluster': ('cluster',),
    'head.flower_cluster': ('floral cluster', 'flower of rounds'),
    'head.signet_table': ('signet',),
    'head.dome_pave': ('paved dome',),
    'head.figurative': ('panther head', 'lion head', 'owl head', 'serpent head', 'tiger head', 'animal head',
                        'panther ring'),
    'finding.screw_back': ('threaded post',),
    'bail.jump_ring_fixed': ('jump ring',),
    'setting.bezel_tube': ('tube set', 'tube bezel'),
    'granulation': ('granules', 'granular', 'granulated', 'grain rows', 'grained bud', 'grains set in solder'),
    'twisted_wire.rope': ('rope', 'rope wire'),
    'twisted_wire.round_wire_loop': ('wire loop',),
    'pave.bead_set': ('paved', 'shared beads'),
    'engraving.hand': ('engraved', 'hand engraved', 'graver'),
    'relief.sigil': ('intaglio',),
    'relief.figurative': ('mermaid', 'human figure', 'head in profile'),
    'openwork.lattice': ('lattice', 'openwork'),
    'texture.oxidised': ('oxidized', 'patina', 'blackened'),
    'texture.scale': ('pave scales', 'scaled tail', 'scale rows', 'scale lines', 'scale edges', 'neck scales',
                      'each scale', 'overlapping scales'),
    'enamel.champleve': ('champleve',),
    'motif.serpent': ('snake',),
    'motif.lettering': ('letters', 'monogram'),
    'motif.leaf': ('two leaves', '2 leaves', 'crown leaves', 'grained leaves'),
    'motif.animal': ('panther', 'lion', 'tiger', 'owl', 'hedgehog', 'muzzle'),
    'motif.human': ('mermaid', 'human head', 'human figure', 'head in profile'),
    'motif.star_rosette': ('outer star', 'inner star'),
    'style.botanical': ('flower', 'floral', 'leaf', 'petals', 'acanthus'),
    'style.figurative_animal': ('panther', 'lion', 'tiger', 'serpent', 'owl', 'hedgehog', 'animal'),
    'style.figurative_human': ('mermaid', 'human figure', 'head in profile'),
}
# what follows these in a clause is not on the piece ("no stones", "the lace reads as wire loops")
NEGATORS = frozenset({'no', 'not', 'without', 'none', 'never', 'nobody', 'would', 'instead', 'read'})
SKIPPED_SECTIONS = re.compile(r'^#+.*\b(?:traps|rejected|did not work)\b', re.IGNORECASE)
HARD = re.compile(r'still differ|\bdiffers\b|still different|looks wrong|worst (?:difference|first|all)|differs most|'
                  r'\bworst[,:]|(?<!no )main elements?\b.*wrong|left over|named as weak', re.IGNORECASE)


@dataclass(frozen=True)
class Finished:
    id: str                                      # folder name
    family: str | None                           # ring | bracelet | necklace | pendant | earring | brooch
    elements: frozenset[str]                     # ids of vocabulary.parts() the piece has
    tools: tuple[str, ...]                       # engine modules it was built with
    skills: tuple[str, ...]                      # agent/skills/*.md it names, or whose first tool it used
    castable: bool | None                        # never True for a withdrawn sign-off
    judged: str                                  # 'same piece' | 'not the same piece' | 'not judged by the card'
    title: Line                                  # one line saying what the piece is
    hard: tuple[Line, ...]                       # what was hard, at most 3
    grams: float | None = None                   # the delivered casting, as signed off
    withdrawn: str | None = None                 # why the sign-off no longer holds
    tied: bool = False                           # the verdict is for the signed shape (bench.piece.shape_of)
    outdated: bool = False                       # signed under other rules: castable is what was said then, not now


# ---- reading a folder -------------------------------------------------------------------------------------------------

@functools.cache
def _rules_now() -> str:
    from .checklist import rules_version       # the measuring code is heavy: only when there is a sign-off to date
    return rules_version()


def _outdated(data: dict) -> bool:
    signed = {v['rules'] for v in (data, *data.values()) if isinstance(v, dict) and 'rules' in v}
    return bool(data) and signed != {_rules_now()}

def _rel(path: Path) -> str:
    return path.relative_to(PIECES.parent.parent).as_posix()


def _plain(text: str) -> str:
    """A line of markdown without its heading, list and bold marks."""
    return re.sub(r'^\s*(?:#+|\d+\.|[-*](?!\*))\s*', '', text).replace('**', '').strip()


def _sign_off(folder: Path) -> tuple[dict, str]:
    path = folder / 'sign_off.json'
    if not path.is_file():
        return {}, ''
    text = path.read_text(encoding='utf-8')
    try:
        data = json.loads(text)
    except json.JSONDecodeError as e:
        raise ValueError(f'{path}: not valid JSON ({e})') from e
    if not isinstance(data, dict):
        raise TypeError(f'{path}: expected an object, got {type(data).__name__}')
    return data, text


def _sources(folder: Path) -> dict[Path, ast.Module]:
    trees = {}
    for path in sorted(folder.glob('*.py')):
        try:
            trees[path] = ast.parse(path.read_text(encoding='utf-8'))
        except SyntaxError as e:
            raise ValueError(f'{path}:{e.lineno}: not valid python ({e.msg})') from e
    return trees


def _ordered_family(trees: dict[Path, ast.Module]) -> str | None:
    """The kind of the build's Order('ring', ...)."""
    for tree in trees.values():
        for node in ast.walk(tree):
            if not (isinstance(node, ast.Call) and node.args and isinstance(node.args[0], ast.Constant)):
                continue
            name = getattr(node.func, 'attr', getattr(node.func, 'id', None))
            kind = str(node.args[0].value).removesuffix('s')
            if name == 'Order' and kind in FAMILY_WORDS:
                return kind
    return None


def _named_family(lines: list[str]) -> str | None:
    """The family word that comes first in the notes."""
    for table in (FAMILY_WORDS, WEAK_FAMILY_WORDS):
        for line in lines:
            found = [(m.start(), family) for family, pattern in table.items() if (m := re.search(pattern, line, re.IGNORECASE))]
            if found:
                return min(found)[1]
    return None


def _title(folder: Path, lines: list[str], family: str | None) -> Line:
    numbered = [(n, s) for n, s in enumerate(lines, 1) if s.strip()]
    if not numbered:
        where = _rel(folder / 'NOTES.md') if (folder / 'NOTES.md').is_file() else _rel(folder / 'sign_off.json')
        return Line(folder.name, f'{where}:1', 'lesson')
    first = numbered[0]
    if not (first[1].startswith('#') or (family and re.search(FAMILY_WORDS[family], first[1], re.IGNORECASE))):
        first = next(((n, s) for n, s in numbered if _plain(s).startswith(('Object', 'Counted'))), first)
    return Line(_plain(first[1]), f'{_rel(folder / "NOTES.md")}:{first[0]}', 'lesson')


# ---- elements ---------------------------------------------------------------------------------------------------------

def _tokens(text: str) -> list[str]:
    """know.words, with plurals of words ending in e brought together and KEPT_APART kept apart."""
    text = text.lower()
    for word in KEPT_APART:
        text = text.replace(word, word + 'x')
    return [w.rstrip('e') if len(w) > 3 else w for w in words(text, keep=NEGATORS)]      # "no filigree" is not filigree


def _derived_phrases(term: vocabulary.Term) -> Iterator[str]:
    section = term.id.split('.')[0]
    name = re.sub(r'\(.*?\)', ' ', term.name)
    for said in filter(None, (s.strip().replace('-', ' ') for s in name.split('/'))):
        if said.lower() in NOT_ALONE:
            continue
        nouns = NOUN_OF.get(section, ())
        if term.id in NAMED_ALONE:
            yield re.sub(rf' (?:{"|".join(nouns)})$', '', said, flags=re.IGNORECASE)
        elif not nouns:
            yield said
        for noun in nouns:
            yield said if said.lower().endswith(noun) else f'{said} {noun}'


def _phrases() -> dict[str, list[list[str]]]:
    parts = vocabulary.parts()
    unknown = sorted((set(ELEMENT_WORDS) | set(NAMED_ALONE)) - set(parts))
    if unknown:
        raise ValueError(f'{__file__}: not in the design vocabulary: {unknown}')
    out = {}
    for term in parts.values():
        said = [*_derived_phrases(term), *ELEMENT_WORDS.get(term.id, ())]
        out[term.id] = [t for t in map(_tokens, said) if t]
    return out


def _clauses(lines: list[str]) -> Iterator[str]:
    skipping = False
    for line in lines:
        if line.startswith('#'):
            skipping = bool(SKIPPED_SECTIONS.match(line))
        if not skipping:
            yield from re.split(r'[;:!?(),]|\.(?!\d)', line)


def _elements(lines: list[str]) -> frozenset[str]:
    """The terms whose phrase stands in some clause with no negation before it."""
    return _elements_of(tuple(lines))


@functools.lru_cache(maxsize=1024)      # every order reads every finished piece again, and their notes say the same
def _elements_of(lines: tuple[str, ...]) -> frozenset[str]:
    begins: dict[str, list] = {}                         # a phrase is looked for only where its first word stands
    for term, phrases in _phrases().items():
        for phrase in phrases:
            begins.setdefault(phrase[0], []).append((term, phrase))
    found: set[str] = set()
    for clause in _clauses(list(lines)):
        tokens = _tokens(clause)
        for i, token in enumerate(tokens):
            found.update(term for term, phrase in begins.get(token, ()) if tokens[i:i + len(phrase)] == phrase)
            if token in NEGATORS:                        # nothing that begins after a negation counts
                break
    return frozenset(found)


# ---- tools and skills -------------------------------------------------------------------------------------------------

def _module(dotted: str) -> str | None:
    """The longest prefix of a dotted name that is a module or package of the engine."""
    names = dotted.split('.')
    while names:
        path = ENGINE.joinpath(*names)
        if path.with_suffix('.py').is_file() or (path / '__init__.py').is_file():
            return '.'.join(names)
        names.pop()
    return None


def _imported(trees: dict[Path, ast.Module]) -> Iterator[str]:
    for tree in trees.values():
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module:
                yield from (f'{node.module}.{a.name}' for a in node.names)
            elif isinstance(node, ast.Import):
                yield from (a.name for a in node.names)


def _mentioned(texts: list[str]) -> Iterator[str]:
    pattern = re.compile(rf'(?<![\w/.])(?:{"|".join(TOOL_PACKAGES)})\.[A-Za-z_][\w.]*')
    for text in texts:
        for clause in re.split(r'[;!?()]|\.\s', text):
            for m in pattern.finditer(clause):
                if not NEGATORS & set(re.findall(r'[a-z]+', clause[m.end():].lower())[:3]):   # "x was not run"
                    yield m[0].rstrip('.')


def _tools(trees: dict[Path, ast.Module], texts: list[str]) -> tuple[str, ...]:
    """What the build imports; without a build in the folder, what its notes and sign-off name."""
    names = _imported(trees) if trees else _mentioned(texts)
    return tuple(sorted({m for n in names if (m := _module(n)) and m not in EVERY_BUILD}))


def _lead_tools() -> dict[str, str]:
    """For each skill page, the first tool of its "Tool:" line that not every build uses."""
    leads = {}
    for path in sorted(SKILLS.glob('*.md')):
        line = re.search(r'^Tools?:(.*)$', path.read_text(encoding='utf-8'), re.MULTILINE)
        for name in re.findall(r'`([\w.]+)', line[1] if line else ''):
            if (module := _module(name)) and module not in EVERY_BUILD:
                leads[f'agent/skills/{path.name}'] = module
                break
    return leads


def _skills(tools: tuple[str, ...], texts: list[str]) -> tuple[str, ...]:
    named = {f'agent/skills/{m}' for text in texts for m in re.findall(r'(?<![\w])([a-z_]+\.md)\b', text)
             if (SKILLS / m).is_file()}
    used = {skill for skill, tool in _lead_tools().items() if tool in tools}
    return tuple(sorted(named | used))


# ---- the verdict and what was hard ------------------------------------------------------------------------------------

def _flag(value: object, field: str, folder: Path) -> bool | None:
    if value is not None and not isinstance(value, bool):
        raise ValueError(f'{folder / "sign_off.json"}: {field} is {value!r}, not true or false')
    return value


def _pair_castable(data: dict, version: str, folder: Path) -> bool | None:
    """Whether both sides of a pair ("<version> left", "<version> right") are castable; None if signed as no pair."""
    fields = [f'{version} {side}' for side in ('left', 'right')]
    if not any(field in data for field in fields):
        return None
    signed = []
    for field in fields:
        side = data.get(field)
        if side is not None and not isinstance(side, dict):
            raise ValueError(f'{folder / "sign_off.json"}: {field} is {side!r}, expected an object')
        signed.append(_flag((side or {}).get('castable'), f'{field}.castable', folder))
    return all(value is True for value in signed)


def _castable(data: dict, folder: Path) -> bool | None:
    """The standard version; for a pair, both sides and no top-level "castable": false."""
    standard = data.get('standard')
    value = data.get('castable', standard.get('castable') if isinstance(standard, dict) else None)
    value = _flag(value, 'castable', folder)
    pair = _pair_castable(data, 'standard', folder)
    return value if pair is None else pair and value is not False


def _grams(data: dict, folder: Path) -> float | None:
    """The cast weight of the standard version; a pair signed one side at a time is the two sides together."""
    standard = data.get('standard')
    value = data.get('grams', standard.get('grams') if isinstance(standard, dict) else None)
    if value is None:
        sides = [data[k].get('one_earring_cast_g') for k in ('standard left', 'standard right') if k in data]
        value = round(sum(sides), 3) if len(sides) == 2 and None not in sides else None
    if value is not None and (isinstance(value, bool) or not isinstance(value, int | float)):
        raise ValueError(f'{folder / "sign_off.json"}: grams is {value!r}, not a number')
    return value


def _judged(data: dict, folder: Path) -> str:
    """The card reading of the sign-off; nothing else is a verdict."""
    judged = data.get('judged')
    if not (isinstance(judged, dict) and 'card' in judged):
        return 'not judged by the card'
    judging.check(judged, str(folder / 'sign_off.json'))
    if not judged['same_piece']:
        return 'not the same piece'
    now = judging.recount(judged)                     # a block of before the open-remark rule is read by today's
    return 'not judged by the card' if now is None else 'same piece' if now else 'not the same piece'


def _tied(data: dict) -> bool:
    """The readers' verdict belongs to the shape that was signed. A verdict from before shapes were recorded does not."""
    judged = data.get('judged')
    return bool(data.get('shape')) and isinstance(judged, dict) and judged.get('build') == data['shape']


def _withdrawn(data: dict, folder: Path) -> str | None:
    """Why the sign-off was withdrawn: {"withdrawn": {"reason": ..}}."""
    if 'withdrawn' not in data:
        return None
    value = data['withdrawn']
    reason = value.get('reason') if isinstance(value, dict) else None
    if not (isinstance(reason, str) and reason):
        raise ValueError(f'{folder / "sign_off.json"}: withdrawn is {value!r}, expected an object with a "reason"')
    return reason


def _judge_line(data: dict, text: str, folder: Path) -> Iterator[Line]:
    """The worst difference a judge named: a lesson, whoever judged."""
    for block in (data.get('judged'), data.get('hand_verdict')):
        for key in ('worst_difference', 'worst'):
            if isinstance(block, dict) and isinstance(block.get(key), str):
                n = next((n for n, s in enumerate(text.splitlines(), 1) if f'"{key}"' in s), 1)
                yield Line(block[key], f'{_rel(folder / "sign_off.json")}:{n}', 'lesson')
                return


def _sentence(lines: list[str], i: int) -> str:
    """The line with what it wraps onto; one that begins mid-sentence starts at the sentence that was looked for."""
    text = _plain(lines[i])
    for more in lines[i + 1:]:
        if text.endswith(('.', ':')) or not more.strip() or re.match(r'\s*(?:#|\d+\.\s|[-*]\s)', more):
            break
        text = f'{text} {_plain(more)}'
    found = HARD.search(text)
    if found and text[0].islower():
        text = text[text.rfind('. ', 0, found.start()) + 1:].strip().lstrip('. ')
    return text


def _note_lines(lines: list[str], folder: Path) -> Iterator[Line]:
    """What the notes say still differs; a line that only opens a list gives the list's items."""
    opened = False
    for i, line in enumerate(lines):
        if line.startswith('**Scoreboard:**'):              # a copy of sign_off.json by hand, which goes stale: never quoted
            opened = False
            continue
        item = re.match(r'\s*(?:[-*]|\d+\.)\s', line)
        listed = opened and item
        if not listed and HARD.search(line):
            opened = line.rstrip().endswith(':')
            listed = not opened
        elif not listed:
            opened = opened and (not line.strip() or line.startswith(' '))
        if listed:
            yield Line(_sentence(lines, i), f'{_rel(folder / "NOTES.md")}:{i + 1}', 'lesson')


def _hard(data: dict, text: str, lines: list[str], folder: Path) -> tuple[Line, ...]:
    found = [*_judge_line(data, text, folder), *_note_lines(lines, folder)]
    open_lines = [x for x in found if not SEALED.search(x.text.replace(folder.name, ''))]
    return tuple(open_lines[:3])


# ---- the index --------------------------------------------------------------------------------------------------------

def _read(folder: Path) -> Finished:
    notes_path = folder / 'NOTES.md'
    notes = notes_path.read_text(encoding='utf-8') if notes_path.is_file() else ''
    lines = notes.splitlines()
    data, sign_text = _sign_off(folder)
    trees = _sources(folder)
    family = _ordered_family(trees) or _named_family(lines)
    tools = _tools(trees, [notes, sign_text])
    withdrawn = _withdrawn(data, folder)
    castable = _castable(data, folder)
    return Finished(id=folder.name, family=family, elements=_elements(lines), tools=tools,
                    skills=_skills(tools, [notes, sign_text, *(p.read_text(encoding='utf-8') for p in trees)]),
                    castable=None if withdrawn and castable else castable, judged=_judged(data, folder),
                    title=_title(folder, lines, family), hard=_hard(data, sign_text, lines, folder),
                    grams=_grams(data, folder), withdrawn=withdrawn, tied=_tied(data), outdated=_outdated(data))


def index(without: tuple[str, ...] = ()) -> list[Finished]:
    """Every finished piece, by id. `without`: pieces that stay closed (an exam on that design)."""
    if not PIECES.is_dir():
        raise FileNotFoundError(f'{PIECES}: no folder of finished pieces')
    folders = (f for f in sorted(PIECES.iterdir())
               if (f / 'NOTES.md').is_file() or (f / 'sign_off.json').is_file())     # else: not finished
    return [_read(f) for f in folders if f.name.lower() not in {w.lower() for w in without}]


Found = tuple[Finished, tuple[str, ...]]                        # a piece and the element ids it shares with the order


def _rarity(pieces: list[Finished], shared: tuple[str, ...]) -> float:
    """The weight of shared elements: one that few pieces have counts for more."""
    return sum(math.log(1 + len(pieces) / sum(e in p.elements for p in pieces)) for e in shared)


def _passed_order(found: list[Found], family: str, pieces: list[Finished]) -> list[Found]:
    """Nearest first: the shared elements, then the family; between equals, the piece that has more to teach."""
    def nearness(item: Found):
        piece, shared = item
        return -_rarity(pieces, shared), piece.family != family, not piece.castable, -len(piece.hard), piece.id
    return sorted(found, key=nearness)


def _lesson(found: list[Found], family: str, pieces: list[Finished]) -> list[Found]:
    """The one unpassed piece worth reading: it says what was hard and shares the most elements. None or one."""
    def nearness(item: Found):
        piece, shared = item
        return -len(shared), -_rarity(pieces, shared), piece.family != family, piece.id
    return sorted((f for f in found if f[0].hard), key=nearness)[:1]


def most_like(family: str, elements: set[str], without: tuple[str, ...] = (), n: int = 3,
              alike: bool = False) -> list[Found]:
    """The pieces nearest to an order, each with the element ids it shares; a piece that shares none is not like it.

    First those the readers passed as the same piece, then, if there is room, one refused or unjudged for its lesson.
    A build of a sealed design is never offered: it would be the answer to a blind exam. Nor is a withdrawn one.
    `alike` (what a brief prints): only pieces of this family, or that share two elements or more. One shared claw or
    chain across families makes no piece like another, and every brief would pay for each new one. Where no piece is
    alike, the one with a lesson that shares most is still given: a brief is not left without what was hard.
    """
    known = {*FAMILY_WORDS, *vocabulary.families(), OUTSIDE}   # a family no past piece belongs to still has parts in common
    if family not in known:
        raise ValueError(f'no such family: {family!r}; there are {sorted(known)}')
    unknown = sorted(set(elements) - set(vocabulary.parts()))
    if unknown:
        raise ValueError(f'not in the design vocabulary: {unknown}')
    pieces = [p for p in index(without) if not (SEALED.search(p.id) or p.withdrawn)]
    sharing = [(p, shared) for p in pieces if (shared := tuple(sorted(p.elements & set(elements))))]
    if alike:
        near = [f for f in sharing if f[0].family == family or len(f[1]) > 1]
        if not near:
            return _lesson(sharing, family, pieces)[:n]
        sharing = near
    passed = [f for f in sharing if f[0].judged == 'same piece']
    others = [f for f in sharing if f[0].judged != 'same piece']
    return [*_passed_order(passed, family, pieces), *_lesson(others, family, pieces)][:n]


# ---- the score of the set we answer for: the hard set and the museum pieces -------------------------------------

DONE, ONE_WEIGHT, UNTIED, CASTABLE_ONLY, NOT_SIGNED = (
    'done', 'standard only', 'judged, shape unknown', 'castable only', 'not signed')
# Every design is delivered in two weights. Below this a ring or stud is a wire frame that already stands at the casting
# floor, and the reason why nothing comes out is an answer; above it `lighten` finding no thick back is none: the walls and
# the section can be built thinner by hand (bench.versions, `lighter`)
REASON_UP_TO_G = 5.0


def _hard_set() -> list[str]:
    ids = json.loads(HARD_SET.read_text(encoding='utf-8')).get('ids')
    if not (isinstance(ids, list) and ids and all(isinstance(i, str) for i in ids)):
        raise ValueError(f'{HARD_SET}: ids is {ids!r}, expected a list of piece names')
    return ids


def _museum_set() -> list[str]:
    return sorted(f.name for f in PIECES.glob('met*') if f.is_dir())


def _same_stones(data: dict, light: dict) -> bool:
    """The lighter version carries the standard's stones: records keep their weight, which moves with one stone more or
    less. A record that says nothing of stones is not refused for it."""
    whole = data['standard'] if isinstance(data.get('standard'), dict) else data
    a, b = ((v.get('weight') or {}).get('stones_g') for v in (whole, light))
    return a is None or b is None or abs(a - b) <= 0.0015          # rounded to 0.001 g each


def _both_weights(piece: Finished) -> bool:
    """A castable lighter version with the standard's own stones; on a slight piece the reason why there is none."""
    folder = PIECES / piece.id
    data, _ = _sign_off(folder)
    pair = _pair_castable(data, 'lightweight', folder)
    if pair is not None:
        return pair
    light = data.get('lightweight')
    if isinstance(light, dict):
        return light.get('castable') is True and _same_stones(data, light)
    return bool(data.get('lightweight_reason')) and piece.grams is not None and piece.grams <= REASON_UP_TO_G


def _standing(piece: Finished | None) -> str:
    """done: castable, the same piece by the card, both weights signed. standard only: the lighter weight is missing.
    judged, shape unknown: the same piece by the card, but nothing shows the readers saw the shape now signed.
    castable only: not the same piece, or not judged."""
    if piece is None or not piece.castable or piece.outdated:
        return NOT_SIGNED
    if piece.judged != 'same piece':
        return CASTABLE_ONLY
    if not piece.tied:
        return UNTIED
    return DONE if _both_weights(piece) else ONE_WEIGHT


def _score(names: list[str]) -> dict[str, list[str]]:
    """The names under each standing; not signed: no sign-off, not castable or withdrawn."""
    pieces = {p.id: p for p in index()}
    score = {DONE: [], ONE_WEIGHT: [], UNTIED: [], CASTABLE_ONLY: [], NOT_SIGNED: []}
    for name in names:
        score[_standing(pieces.get(name))].append(name)
    return score


def hard_set_score() -> dict[str, list[str]]:
    return _score(_hard_set())


def museum_score() -> dict[str, list[str]]:
    return _score(_museum_set())


def score_table() -> str:
    """One table of both; a museum piece is marked "(museum)"."""
    hard, museum = hard_set_score(), museum_score()
    counts = [sum(map(len, score.values())) for score in (hard, museum)]
    rows = [f'hard set (bench-complex-v1): {counts[0]} pieces; museum pieces: {counts[1]}']
    for standing, names in hard.items():
        said = [*names, *(f'{name} (museum)' for name in museum[standing])]
        rows.append(f'{standing:22}{len(said):3}  {"  ".join(said)}')
    return '\n'.join(rows)


# ---- the other pieces: one row each, read from their records ---------------------------------------------------------

PUBLIC_HEAD = ('| piece | standing | castable | standard g | lightweight g | printers | casters | card | signed | worst |\n'
               '|---|---|---|---|---|---|---|---|---|---|')


def public_ids() -> list[str]:
    """Every piece that is neither in the hard set nor a museum piece."""
    scored = {*_hard_set(), *_museum_set()}
    return [p.id for p in index() if p.id not in scored]


def _makers(data: dict, group: str) -> str:
    table = data.get('machines') or {}
    answers = table.get(group)
    if not answers:
        return '-'
    if group == 'printers' and table.get('casting_process'):
        from . import machines                  # only this table needs the measuring code
        return f'{len(machines.usable_printers(table))}/{len(answers)}'
    said = [a['answer'] if isinstance(a, dict) else a for a in answers.values()]       # an old record holds the word
    return f"{said.count('yes')}/{len(said)}"


def _lighter(data: dict) -> str:
    light = data.get('lightweight')
    if isinstance(light, dict) and light.get('castable') is True:
        return f"{light['grams']:g}"
    standing = data.get('castable') is True                          # a refused standard has no lighter one to speak of
    return 'none found' if standing and data.get('lightweight_reason') else 'not signed'


def _public_row(piece: Finished) -> str:
    data, _ = _sign_off(PIECES / piece.id)
    judged = data.get('judged') if piece.judged != 'not judged by the card' else None
    worst = (judged or {}).get('worst') or data.get('failing') or ['-']
    cells = [piece.id, _standing(piece), 'withdrawn' if piece.withdrawn else OUTDATED if piece.outdated else {True: 'yes', False: 'no'}.get(piece.castable, '-'),
             f'{piece.grams:g}' if piece.grams else '-', _lighter(data), _makers(data, 'printers'),
             _makers(data, 'casters'), f"{judged['yes']}/{judged['of']}" if judged else '-',
             'yes' if 'machines' in data else 'old record',
             str(worst[0] if isinstance(worst, list) else worst)]
    return '| ' + ' | '.join(c.replace('|', '/').replace('\n', ' ')[:110] for c in cells) + ' |'


def public_table() -> str:
    pieces = {p.id: p for p in index()}
    names = public_ids()
    score = _score(names)
    counts = ', '.join(f'{standing} {len(found)}' for standing, found in score.items())
    return '\n'.join([f'public pieces: {len(names)}; {counts}', '', PUBLIC_HEAD, *(_public_row(pieces[n]) for n in names)])


if __name__ == '__main__':          # python -m bench.finished [--public]
    if sys.argv[1:] not in ([], ['--public']):
        raise SystemExit('usage: python -m bench.finished [--public]')
    print(public_table() if sys.argv[1:] else score_table())
