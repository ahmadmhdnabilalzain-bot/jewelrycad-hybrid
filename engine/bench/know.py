"""Ask the repository's trade knowledge a question: one search over every rule, measurement, recipe, lesson and tool.

    python -m bench.know "prong thickness for a 6.5 mm round"
    python -m bench.know --kind tool "seat for an oval stone"

Every answer names the file and line it came from, and comes in the order of its authority:

    rule        what this engine decided (engine_defaults.yaml, analysis/CONVENTIONS.md, agent/). Follow it.
    recipe      how a piece is put together, step by step, and the vocabulary of shanks, heads, techniques
    research    a sourced trade value (the csv files). Where it conflicts with the designers' files, those win: the row
                says so and gives the decision
    lesson      what was measured and learned on earlier pieces (analysis/)
    tool        a function of the engine that builds or checks it

Nothing is copied here: the files are read when asked, so a corrected number is found corrected.
"""
from __future__ import annotations

import argparse
import ast
import csv
import functools
import math
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from . import grade

ROOT = Path(__file__).resolve().parents[2]
KINDS = {'rule': 1.35, 'recipe': 1.15, 'research': 1.0, 'lesson': 0.85, 'tool': 1.0}
SEALED = re.compile(r'\bH[1-7]\b|holdout', re.IGNORECASE)            # measurements of the sealed designs are never handed out
# a dated source check that did not find the figure; `confirmed ... not reachable` (a second source failed) is not one
UNCONFIRMED = re.compile(r'\[\d{4}-\d\d-\d\d:(?:[^\]]*\bnot (?:confirmed|found)\b|(?![^\]]*\bconfirmed)[^\]]*\bnot reachable\b)')
SKIP_DOCS = ('BLIND_HOLDOUT', 'LAUNCH_GATE', 'JUDGE_', 'PHASE', 'OLD_REPO', 'BENCHMARK_POLICY', 'REGRESSION_SUITE')
MEASURED = 'agent/STANDARD.md'         # what finished files measure: a bar to compare with, not a rule of how to build
DECISIONS = 'knowledge/decisions/'        # one answer per question; the rows it replaces are not shown
PROCESS = 'agent/skills/start.md'      # how to run a job: commands, not a rule of design

# words a jeweller uses for the same thing; the first is the one searched
SAME = [
    'prong claw griffe', 'bezel collet rubover', 'pave pavé melee micropave', 'thickness thick gauge wall thin fat', 'everyday daily',
    'width wide broad', 'bore finger-hole inside-diameter inner-diameter', 'shank band hoop-of-ring',
    'weight weigh weighs gram grams heavy', 'cufflink cuff-link cuff-links', 'tie-bar tie-clip tie-slide', 'earring earrings stud studs', 'post posts ear-post', 'necklace chain',
    'bail bale loop-for-chain', 'sprue sprues feeder gate', 'openwork filigree lattice ajour',
    'engraving engrave lettering text inscription', 'stone gem diamond', 'cabochon cab dome-stone', 'karat carat-gold purity',
    'bracelet bangle', 'child children baby toddler', 'clasp lock closure fastener', 'finding findings', 'hole opening aperture', 'gap spacing distance', 'relief emboss',
    'milgrain millgrain',
    'bezel rubbed-over rub-over', 'signet seal-ring crest-ring', 'men gent gents mens', 'women woman lady ladies womens', 'little-finger pinky',
    'tablet slab', 'recess pocket', 'porosity pinhole pinholes', 'mirrored backwards mirror', 'taper slanted slant',
    'straight vertical', 'height tall', 'overlap interpenetrate', 'monogram initials', 'hollow scoop cavity', 'head setting mount', 'casting cast castable', 'resin print printer printing',
    'spin spinning top-heavy', 'spinner fidget', 'negative-space empty-space breathing-space', 'hierarchy focal', 'graduation rhythm', 'row rows lines', 'cutout cut-out notch',
    'repousse repoussé chased chasing hammered hammering', 'hidden-bail concealed-bail convertible', 'filigree telkari',
    'amulet talisman taweez hirz', 'nazar evil-eye', 'bangle bilezik kada', 'karat ayar fineness', 'rhodium plating plated',
    'matte matt satin brushed frosted', 'oxidised oxidized blackened antiqued patina', 'resize resizing sizing',
    'price cost quote quotation', 'lead-time turnaround delivery-time', 'solder soldering soldered braze', 'laser weld welded welding',
    'marquise navette', 'choker collar', 'bend bends bent deform distort warp', 'break breaks snap crack cracked fracture',
    'allergy allergic hypoallergenic', 'clean cleaning wash ultrasonic',
    # the words a customer or a second writer uses for what the rows say another way
    'crest coat-of-arms armorial heraldic', 'tip tips terminal terminals apex', 'teardrop pear pear-shaped',
    'swivel rotate rotating revolve revolving pivot pivoted', 'hinge hinged articulated articulation',
    'invisible floating', 'twist twisted wrap wraps coil coils', 'filler fill filled', 'declare declared disclose disclosed',
    'protect protects protection guard', 'knock knocks bump impact', 'infant newborn baby', 'cross crucifix',
    'angle angled tilted foreshortened', 'unknown assume assumed', 'emblem logo trademark brand branded', 'replica copy copies copied', 'remade remake remodel recast reused reuse', 'lacy lace', 'quiver quivering tremble trembling trembler', 'knot knots knotting tangle tangles tangling', 'magnet magnets magnetic', 'engraver hand-engraving',
    'secure secured fasten hold holds', 'sharp prick pointed', 'repair mend fix', 'shrink shrinks shrinkage',
    'centre center central', 'side flanking', 'front forward', 'legible legibility readable',
    'tarnish tarnishes discolour discolor', 'scratch scratches scuff', 'thumb knuckle',
]
NEAR, MIN_ANSWERS = .5, 5     # an answer under half the best one's score is left out once there are five
STOP = set(['a', 'an', 'the', 'of', 'for', 'to', 'in', 'on', 'is', 'are', 'be', 'it', 'its', 'and', 'or', 'with', 'by', 'at', 'from', 'as', 'how', 'what', 'which', 'when', 'do', 'does', 'can', 'i', 'my', 'this', 'that', 'much', 'many', 'should', 'must', 'need', 'than', 'per', 'mm', 'big', 'large', 'small',
            'one', 'does', 'differ', 'usual', 'usually', 'typical', 'common', 'make', 'made', 'piece', 'pieces', 'jewelry',
            'jewellery', 'kind', 'way', 'get', 'used', 'use', 'someone', 'your', 'you',
            'photo', 'photos', 'show', 'shows', 'say', 'says', 'build', 'order', 'no', 'not',
            'look', 'looks', 'like', 'too', 'there', 'between', 'why', 'cannot', 'tell', 'feels', 'came', 'out', 'will', 'me', 'so', 'all'])   # how a builder frames any question
SUFFIX = re.compile(r'(?:ings|ing|ies|es|ed|s)$')


def _stem(w: str) -> str:
    short = SUFFIX.sub('', w)
    return short if len(short) >= 3 else w


def _compound(text: str) -> str:
    for group in SAME:
        for term in group.split():
            if '-' in term:
                text = text.replace(term.replace('-', ' '), group.split()[0])
    return text


_CANON = {_stem(t): _stem(g.split()[0]) for g in SAME for t in g.split() if '-' not in t}


def loose(found: list[str]) -> set[str]:
    """Words without a last "e", for `answers`: "domed" is stemmed "dom" and "dome" stays, "stones" and "stone" alike.
    The ranking of `ask` keeps the plain stems: merging them there moved rows other questions rely on."""
    return {w[:-1] if len(w) > 2 and w.endswith('e') else w for w in found}


def words(text: str, keep: frozenset[str] = frozenset()) -> list[str]:
    """The search words of a text. `keep`: words to leave in although a question's framing drops them."""
    said = re.sub(r"\b\w+n[’']t\b", ' ', text.lower())        # "doesn't" is a "not", not the words "doesn" and "t"
    said = re.sub(r"[’'](?:s|re|ve|ll|d|m)\b", '', said)
    raw = re.findall(r'[a-zé]+|\d+(?:\.\d+)?', _compound(said.replace('_', ' ').replace('-', ' ')))
    return [_CANON.get(_stem(w), _stem(w)) for w in raw if w not in STOP or w in keep]


@dataclass(frozen=True)
class Fact:
    kind: str
    title: str
    text: str
    where: str                                   # path:line in the repository
    about: str = field(default='', repr=False)   # further words it is found by

    def show(self, limit: int = 700) -> str:
        body = re.sub(r'\s+', ' ', self.text).strip()
        body = body if len(body) <= limit else body[:limit].rsplit(' ', 1)[0] + f' ... (read on in {self.where})'
        return f'[{self.kind}] {self.title}\n    {body}\n    source: {self.where}'


# ---- readers, one per file type ----------------------------------------------------------------------------------------

def decisions() -> dict[str, tuple[Path, dict]]:
    """Every decided answer, by its key: (its file, the row). A key in two files is an error."""
    out: dict[str, tuple[Path, dict]] = {}
    for path in sorted((ROOT / DECISIONS).glob('*.yaml')):
        for key, row in yaml.safe_load(path.read_text(encoding='utf-8'))['decisions'].items():
            if key in out:
                raise ValueError(f'{path}: the question "{key}" is already answered in {out[key][0]}')
            out[key] = (path, row)
    return out


@functools.lru_cache(maxsize=1)
def superseded() -> frozenset[str]:
    """Ids of the rows neither `ask` nor `brief` shows: replaced by a decision, or in knowledge/retired.yaml."""
    retired = yaml.safe_load((ROOT / 'knowledge/retired.yaml').read_text(encoding='utf-8'))
    return frozenset([i for _, row in decisions().values() for i in row['supersedes']]
                     + [i for ids in retired.values() for i in ids])


def _decision_facts():
    for key, (path, d) in decisions().items():
        lines = path.read_text(encoding='utf-8').splitlines()
        yield Fact('rule', d['question'], f'{d["answer"]} [grade {d["grade"]}] ({d["basis"]}; reasons: {d["page"]})',
                   f'{path.relative_to(ROOT).as_posix()}:{lines.index(f"  {key}:") + 1}',
                   f'{key.replace("_", " ")} {d["when"]}')


def _csv_facts(path: Path, rel: str):
    with path.open(encoding='utf-8', newline='') as f:
        reader = csv.DictReader(f)
        rows = []
        for row in reader:
            rows.append((reader.line_num, {k: (v or '').strip() for k, v in row.items() if isinstance(v, str) or v is None}))
    closed = superseded()
    for line, r in rows:
        if next(iter(r.values()), '') in closed:      # answered once, or retired
            continue
        name = r.get('rule') or r.get('parameter') or r.get('part') or r.get('topic') or next(iter(r.values()), '')
        low, high = r.get('value_min', ''), r.get('value_max', '')
        value = r.get('value', '')
        if low and high and low != high:
            value = f'{value} ({low} to {high})'.strip()
        said = [f'{value} {r.get("unit", "")}'.strip()]
        if UNCONFIRMED.search(r.get('note') or r.get('notes') or ''):
            said[0] += ' (UNCONFIRMED, see note)'
        said[0] += f' [grade {grade.of_text(" ".join(v for v in r.values() if v))}]'
        for label, keys in (('for', ('applies_to', 'applies_when', 'cut', 'stone_type')), ('when', ('condition',)),
                            ('our decision', ('engine_rule', 'engine_decision')), ('verdict', ('verdict',)),
                            ('designers', ('designer_evidence', 'designer_value')), ('note', ('note', 'notes')),
                            ('confidence', ('confidence',)), ('from', ('source_name', 'source_title'))):
            got = '; '.join(r[k] for k in keys if r.get(k))
            if got:
                said.append(f'{label}: {got}')
        rest = {k: v for k, v in r.items() if v and k not in ('source_url', 'source', 'id')}
        if not value:                            # a plain table: give the row as it stands
            said = [', '.join(f'{k} {v}' for k, v in rest.items())]
        decided = r.get('engine_rule') or r.get('engine_decision')
        topic = ' '.join(filter(None, (r.get('topic'), r.get('category'), r.get('setting'), r.get('cut'),
                                       r.get('stone_type'))))
        yield Fact('rule' if decided and 'CONFLICT' in r.get('verdict', '') else 'research',
                   ' '.join(filter(None, (r.get('id'), name.replace('_', ' ')))), ' | '.join(filter(None, said)),
                   f'{rel}:{line}', f'{topic} {path.stem.replace("_", " ")} {r.get("parameter", "")}')


def _node_text(node) -> str:
    if isinstance(node, yaml.ScalarNode):
        return str(node.value)
    if isinstance(node, yaml.SequenceNode):
        return ', '.join(_node_text(n) for n in node.value)
    return '; '.join(f'{k.value}: {_node_text(v)}' for k, v in node.value)


def _yaml_facts(path: Path, rel: str, kind: str):
    """One fact per smallest block that still says something whole."""
    def walk(node, trail, line):
        text = _node_text(node)
        whole = len(text) <= 1500 or isinstance(node, yaml.ScalarNode)
        if whole or (isinstance(node, yaml.MappingNode) and any(k.value == 'steps' for k, _ in node.value)):
            if text.strip():
                yield Fact(kind, ' > '.join(trail).replace('_', ' '), text, f'{rel}:{line}', path.stem.replace('_', ' '))
            if whole:
                return
        if isinstance(node, yaml.MappingNode):
            for k, v in node.value:
                yield from walk(v, [*trail, str(k.value)], k.start_mark.line + 1)
        elif isinstance(node, yaml.SequenceNode):
            for v in node.value:
                yield from walk(v, trail, v.start_mark.line + 1)
    root = yaml.compose(path.read_text(encoding='utf-8'), Loader=yaml.SafeLoader)
    if isinstance(root, yaml.MappingNode):
        for k, v in root.value:
            if k.value not in ('version', 'schema_version', 'sources'):
                yield from walk(v, [str(k.value)], k.start_mark.line + 1)


def _doc_facts(path: Path, rel: str, kind: str):
    """Paragraphs under their headings; a table row or a list item is a fact of its own."""
    heads: list[str] = []
    block: list[str] = []
    start, columns = 0, []

    def flush():
        text = ' '.join(block).strip()
        if len(text) > 25:
            yield Fact(kind, ' > '.join(heads[-2:]) or path.stem, text, f'{rel}:{start}', path.stem.replace('_', ' '))
    fenced = False
    for n, line in enumerate(path.read_text(encoding='utf-8').splitlines(), 1):
        s = line.strip()
        if s.startswith('```'):
            fenced = not fenced
            continue
        if fenced:
            continue
        new = re.match(r'(#+)\s+(.*)', s)
        item = re.match(r'([-*]|\d+\.)\s+', s) and not line.startswith('    ')
        if new or not s or item or s.startswith('|'):
            yield from flush()
            block = []
        if new:
            heads = [*heads[:len(new[1]) - 1], new[2]]
            columns = []
        elif s.startswith('|'):
            cells = [c.strip() for c in s.strip('|').split('|')]
            if not columns:
                columns = cells
            elif not set(s) <= set('|-: '):
                block, start = [' | '.join(f'{c}: {v}' if c else v for c, v in zip(columns, cells, strict=False) if v)], n
                yield from flush()
                block = []
        elif s:
            if not block:
                start = n
                columns = []
            block.append(s)
    yield from flush()


def _code_facts(path: Path, rel: str):
    tree = ast.parse(path.read_text(encoding='utf-8'))
    head = (ast.get_docstring(tree) or '').strip().split('\n\n')[0]
    module = rel.removeprefix('engine/').removesuffix('.py').replace('/', '.')
    if head:
        yield Fact('tool', module, head, f'{rel}:1')
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)) and not node.name.startswith('_'):
            doc = (ast.get_docstring(node) or '').strip().split('\n\n')[0]
            sign = f'({ast.unparse(node.args)})' if isinstance(node, ast.FunctionDef) else ''
            if doc:
                yield Fact('tool', f'{module}.{node.name}{sign}', doc, f'{rel}:{node.lineno}', head)


# ---- the index ---------------------------------------------------------------------------------------------------------

def _read_all():
    for path in sorted((ROOT / 'knowledge').rglob('*')):
        rel = path.relative_to(ROOT).as_posix()
        if rel.startswith(DECISIONS):                                # read together below
            continue
        if rel.startswith('knowledge/exam/'):                        # the examiner's answers are not the pool's
            continue
        if rel in ('knowledge/retired.yaml', 'knowledge/open_questions.yaml', 'knowledge/README.md'):
            continue                                                  # ids, open questions and how-to: no answers
        if rel.startswith(('knowledge/coverage/map_', 'knowledge/coverage/unmapped')):   # lists of names, no answers
            continue
        if rel.startswith('knowledge/expert/workshop_process/'):     # the working guide: its figures are pool rows
            continue
        if path.suffix == '.csv':
            yield from _csv_facts(path, rel)
        elif path.suffix == '.yaml' and path.name not in ('sources.yaml', 'pairs_map.yaml'):
            yield from _yaml_facts(path, rel, 'rule' if path.name == 'engine_defaults.yaml' else 'recipe')
        elif path.suffix == '.md':
            yield from _doc_facts(path, rel, 'research')
    yield from _decision_facts()
    for path in sorted((ROOT / 'agent').rglob('*.md')):
        rel = path.relative_to(ROOT).as_posix()
        if path.name not in ('README.md', 'EXAM.md') and not rel.startswith('agent/pieces/'):
            yield from _doc_facts(path, rel, {MEASURED: 'lesson', PROCESS: 'tool'}.get(rel, 'rule'))
    yield from _doc_facts(ROOT / 'analysis/CONVENTIONS.md', 'analysis/CONVENTIONS.md', 'rule')
    notes = [*(ROOT / 'analysis').glob('*.md'), *(ROOT / 'analysis').glob('[A-E]_*/notes.md'),
             *(ROOT / 'analysis/pairs').glob('*.md'), *(ROOT / 'agent/pieces').glob('*/NOTES.md')]
    for path in sorted(notes):
        if path.stem != 'CONVENTIONS' and not path.stem.startswith(SKIP_DOCS):
            yield from _doc_facts(path, path.relative_to(ROOT).as_posix(), 'lesson')
    for path in sorted((ROOT / 'engine').rglob('*.py')):
        rel = path.relative_to(ROOT).as_posix()
        if not path.name.startswith('test_') and '/tests/' not in rel:
            yield from _code_facts(path, rel)
    yield from _lesson_facts()


def _lesson_facts():
    """The pool of agent/lessons/, one fact a lesson, titled by its element so it is found by it."""
    from . import lessons  # lessons reads ROOT from here
    for l in lessons.pool():
        if any(SEALED.search(p) for p in l.pieces):
            continue
        status = 'checked' if l.checked else 'seen once'
        # `about` names the pieces, so the sealed-design and hidden-exam filters see them
        yield Fact('lesson', f'lesson on {l.element} ({status})', f'{l.what}. Cure: {l.cure}. Proof: {l.proof}', l.where,
                   ' '.join(l.pieces))


@functools.lru_cache(maxsize=1)
def index() -> tuple[list[Fact], list[Counter], Counter, float]:
    facts = [f for f in _read_all() if not SEALED.search(f.text + f.title)]
    bags = [Counter(words(f.title)) + Counter(words(f.title)) + Counter(words(f.about)) + Counter(words(f.text))
            for f in facts]
    seen = Counter(w for b in bags for w in b)
    return facts, bags, seen, sum(sum(b.values()) for b in bags) / max(len(bags), 1)


# the words a question names a kind of piece by; a jump ring or a neck ring is not a ring
ASKED_KIND = {'ring': r'(?<!jump )(?<!neck )(?<!split )(?<!end )\brings?\b', 'pendant': r'\b(?:pendants?|lockets?)\b',
              'brooch': r'\bbrooch(?:es)?\b', 'earring': r'\b(?:earrings?|huggies?)\b', 'bracelet': r'\b(?:bracelets?|bangles?)\b',
              'necklace': r'\bnecklaces?\b', 'anklet': r'\banklets?\b', 'cufflinks': r'\bcuff[- ]?links?\b',
              'tie_bar': r'\btie[- ](?:bar|clip|slide)s?\b',
              'head_ornament': r'\b(?:tiaras?|diadems?|hair[- ]?(?:combs?|pins?)|tikkas?|passas?|hilals?|head ornaments?)\b'}


# sorts of piece and setting inside a kind; a decided row titled for one of them leads only a question about it
SUBKIND = re.compile(r'\b(solitaire|engagement|eternity|pav[eé]|signet|bezel|collet|sculpted|figural|openwork|filigree|platinum|tension)')
# a row titled for one route to the casting answers a question that names the route; else it is beside the point
ROUTE = re.compile(r'\b(wax|rubber[- ]mou?ld)', re.IGNORECASE)
NOT_NAMED = .7
STEPS = re.compile(r'\bsteps?\b|\bhow (?:to|do i) build\b', re.IGNORECASE)


def _subkinds(text: str) -> set[str]:
    same = {'engagement': 'solitaire', 'pavé': 'pave', 'eternity': 'pave', 'collet': 'bezel'}
    return {same.get(w, w) for w in SUBKIND.findall(text.lower())}


@functools.lru_cache(maxsize=1)
def _bound() -> dict[str, frozenset[str]]:
    """The decided rows that are for kinds of piece only (by question): a question naming another kind gets them last."""
    out = {}
    for _, row in decisions().values():
        roots = frozenset(name.split('.')[0] for name in row.get('for', ()))
        if roots and roots <= ASKED_KIND.keys():
            out[row['question']] = roots
    return out


def ask(question: str, limit: int = 8, kinds: tuple[str, ...] = (), hide: tuple[str, ...] = ()) -> list[Fact]:
    """The best facts for a question. `hide`: design ids whose own measurement pages stay closed (an exam on that piece)."""
    unknown = set(kinds) - set(KINDS)
    if unknown:
        raise ValueError(f'no such kind: {sorted(unknown)}; there are {list(KINDS)}')
    asked = set(words(question))
    if not asked:
        raise ValueError('the question has no word to search for')
    facts, bags, seen, mean = index()
    closed = re.compile('|'.join(rf'\b{re.escape(h)}\b' for h in hide), re.IGNORECASE) if hide else None
    idf = {w: math.log(1 + (len(facts) - seen[w] + .5) / (seen[w] + .5)) * (.4 if w[0].isdigit() else 1) for w in asked}
    all_said = sum(idf.values())
    named = {kind for kind, said in ASKED_KIND.items() if re.search(said, question, re.IGNORECASE)}

    def elsewhere(fact: Fact) -> bool:
        return bool(named) and fact.where.startswith(DECISIONS) and not _bound().get(fact.title, named) & named

    scored = []
    for i, (fact, bag) in enumerate(zip(facts, bags, strict=True)):
        if kinds and fact.kind not in kinds:
            continue
        hits = asked & bag.keys()
        if not hits:
            continue
        size = sum(bag.values()) / mean
        score = sum(idf[w] * bag[w] * 2.2 / (bag[w] + 1.2 * (.65 + .35 * size)) for w in hits)  # 6.5 stands in many rows
        covered = sum(idf[w] for w in hits) / all_said          # a fact without the rare word of the question is beside it
        ours = 1.2 if fact.where.startswith(DECISIONS) and not STEPS.search(question) else 1
        # the one answer stands before the rows round it; a question for the steps of a build asks for the recipe
        if ours > 1 and SUBKIND.findall(fact.title.lower()) and not _subkinds(fact.title) & _subkinds(question):
            ours = NOT_NAMED                                        # a row for one sort of piece the question never names
        if ours > 1 and ROUTE.search(fact.title) and not ROUTE.search(question):
            ours = .5
        if elsewhere(fact):
            ours = .5                                               # the answer for another kind of piece
        scored.append((-score * KINDS[fact.kind] * covered * ours, i))
    out: list[Fact] = []          # an exam (`hide`) takes no pool lesson: a job's lesson is filed under the job's name
    per_file: Counter = Counter()
    ranked = sorted(scored)
    # the bar is set by the pool's best line, not by a decision's boost, so a decision does not cut the lines behind it
    best = next(((s, i) for s, i in ranked if not facts[i].where.startswith(DECISIONS)), ranked[0] if ranked else None)
    floor = best[0] * NEAR if best else 0             # scores are negative: a rule far behind the best does not lead
    lead = list(KINDS).index(facts[best[1]].kind) if best else 0
    for score, i in ranked:
        if score > floor and len(out) >= MIN_ANSWERS:
            break
        fact = facts[i]
        if score > floor and list(KINDS).index(fact.kind) < lead:     # it would be sorted ahead of a far better answer
            continue
        source = fact.where.rsplit(':', 1)[0]
        if closed and source.startswith('agent/lessons/'):
            continue
        if closed and closed.search(f'{fact.where} {fact.title} {fact.text} {fact.about}'):
            continue
        # a written page or a tool stands once, with its best line, so one long one cannot push the others out (the
        # measured bar is such a page); a table or a file of rows holds many separate answers and may give several
        if per_file[source] >= (1 if source.endswith(('.md', '.py')) else max(3, limit // 2)):
            continue
        per_file[source] += 1
        out.append(fact)
        if len(out) == limit:
            break
    # a skill page with a section headed by the words of the question keeps a place, however many rows outscore it
    headed = min((facts[i] for _, i in ranked if _headed(facts[i], asked)),      # its own words before a longer heading
                 key=lambda f: set(words(f.title.split(' > ')[-1])) != asked, default=None)
    if headed and out and not any(f.where.startswith(headed.where.rsplit(':', 1)[0] + ':') for f in out):
        if not (closed and closed.search(f'{headed.where} {headed.title} {headed.text} {headed.about}')):
            out[len(out) - (len(out) == limit):] = [headed]
    return sorted(out, key=lambda f: (elsewhere(f), list(KINDS).index(f.kind)))


def _headed(fact: Fact, asked: set[str]) -> bool:
    """Every word the question is searched by (two or more) is in the fact's own section heading, in a skill page."""
    return len(asked) >= 2 and fact.where.startswith('agent/skills/') and asked <= set(words(fact.title.split(' > ')[-1]))


# a question's size words, the pieces a second word narrows ("nose stud"), and words that say nothing of the subject
SIZE_ASKED = re.compile(r'\bhow (?:thick|thin|wide|long|deep|high|tall|big|heavy|far|much|many|small)\b|\b(?:diameter|size|gauge|gap|'
                        r'thickness|width|length|weight|temperature|density|thinnest|smallest)\b')
# a word before "ring" that only says which ring is meant is no second half of a subject
PART_OF = re.compile(r'\b(?!(?:a|an|the|of|for|my|this|that|on|in|to|and|one|engagement|wedding|diamond|gold|silver|simple|plain|'
                     r'wide|narrow|thin|thick|top|big|small|cushion|oval|pear|round|cocktail|solitaire|eternity|bezel)\b)([a-z]+) (ring|stud|strap|bead|grill|screw|comb|bar)s?\b')
NOT_A_SUBJECT = frozenset(loose(words('thinnest smallest widest largest minimum maximum usual')))
NUMBER = re.compile(r'\d')
# words a question is put in, not words for what it asks about: rare in the pool, so each would pass for the subject
FRAMING = frozenset(loose(words('put see sit fill happen better next fully tiny each every their they them it very here where '
                          'about model draw drawn give pick choose want keep stay end up whole good best right together '
                          'go goes may two lowest without later change into simple picture carat ct '
                          'still just also really only other same some any more less has have after before against who far different kind '
        'enough offer client customer she her he his want wants '
                          'treat leave carry possible client take rather if once around above')))
MOST = .6                                    # ... or this much of it, whichever word it lacks
SHARE = .5                                   # of the question's words, by rarity, that one line must carry


@functools.lru_cache(maxsize=1)
def _loose_seen() -> Counter:
    return Counter(w for b in index()[1] for w in loose(list(b)))


def answers(question: str, found: list[Fact]) -> list[Fact]:
    """The facts of `ask` that carry what is asked. None: the pool has no answer, and the rest are only related.

    One line must hold half the question (rare words weigh more) and its rarest word, the two-word subject if there is
    one ("nose stud"), and a number when a size is asked. A word test, not understanding: it can still pass a near line.
    """
    facts, _, seen, _ = index()
    # a size in the question is the case it asks for, not its subject: a row that does not repeat it still answers
    asked = loose([w for w in words(question) if not w[0].isdigit()]) - FRAMING
    often = _loose_seen()
    idf = {w: math.log(1 + (len(facts) - often[w] + .5) / (often[w] + .5)) for w in asked}
    subject = max(asked - NOT_A_SUBJECT, key=idf.get, default=None)
    phrases = [m.group(0) for m in PART_OF.finditer(question.lower().replace('-', ' '))]
    sized = SIZE_ASKED.search(question.lower())
    out = []
    for fact in found:
        said = f'{fact.title} {fact.text} {fact.about} {fact.where}'
        here = asked & loose(words(said))
        plain = said.lower().replace('_', ' ').replace('-', ' ')
        share = sum(idf[w] for w in here) / (sum(idf.values()) or 1)
        # the rarest word is only a guess at the subject: a line that carries most of the question needs no such guess
        if (((subject is None or subject in here) and share >= SHARE or share >= MOST)
                and all(p in plain or p.endswith(' ring') and re.search(rf'\b{p.split()[0]}s\b', plain) for p in phrases) and (not sized or NUMBER.search(fact.text))):
            out.append(fact)
    return out


CHECK = 'Does this answer your question: yes / beside / weak? Give it in your next call; unanswered counts as a miss.'


# ---- the maps: the decisions of a kind, in the order they are taken (knowledge/coverage/map_*.yaml) ----------------------

COVERAGE = 'knowledge/coverage/'
NEAREST = 5
PAGE_WORDS = 6000


@functools.lru_cache(maxsize=1)
def maps() -> dict[str, dict]:
    """Every decision map by its name: `for` (the pieces and parts it belongs to), `asked` (the words a question names
    it by) and `places` (decision, axes, rows, state)."""
    return {p.stem.removeprefix('map_'): yaml.safe_load(p.read_text(encoding='utf-8'))
            for p in sorted((ROOT / COVERAGE).glob('map_*.yaml'))}


def maps_asked(question: str) -> list[str]:
    return [name for name, m in maps().items() if re.search(rf'\b(?:{m["asked"]})', question, re.IGNORECASE)]


def map_text(name: str) -> str:
    """One kind's map: a line a decision, with the keys of the rows that answer it."""
    if name not in maps():
        raise ValueError(f'no map {name}; there are {", ".join(maps())}')
    lines = [f'- {p["decision"]}: {", ".join(p["rows"])}' + ('' if p['state'] == 'closed' else f' [{p["state"]}]')
             for p in maps()[name]['places']]
    return '\n'.join([f'Map of {name}: decision: rows [weak = shop judgement, open = nobody has said]. '
                      'Read rows by name (`rows`).', *lines])


def rows_text(keys: list[str]) -> str:
    """The named decided rows, whole."""
    held = decisions()
    unknown = [k for k in keys if k not in held]
    if unknown:
        raise ValueError(f'no decided row {", ".join(unknown)}; take the keys from a map')
    by_question = {f.title: f for f in index()[0] if f.where.startswith(DECISIONS)}
    return '\n'.join(f'{k}\n{by_question[held[k][1]["question"]].show(1500)}' for k in keys)


SHORTEST = 48            # words an answer is never cut below on a page: a shorter cut drops its number or its 'not'


def _row(key: str, row: dict, cap: int | None, bare: bool = False) -> str:
    """A decided row on the page: id, question, answer, grade. `cap` words: whole sentences up to there."""
    answer = ' '.join(str(row['answer']).split())
    if cap and len(answer.split()) > cap and row.get('short'):     # written by hand to hold every number and 'not'
        answer = f'{" ".join(str(row["short"]).split())} … (whole: rows {key})'
    elif cap and len(answer.split()) > cap:
        kept = ''
        for sentence in re.split(r'(?<=[.;]) (?=\S)', answer):
            if kept and len(f'{kept} {sentence}'.split()) > cap:
                break
            kept = f'{kept} {sentence}'.strip()
        if kept != answer:
            answer = f'{kept} … (whole: rows {key})'
    ours = 'our choice (not proven): ' if row['grade'] == 'C' else ''
    if bare and not re.match(r'(?:yes|no)\b', answer, re.IGNORECASE):     # the place's heading names the decision
        return f'[{key}] {ours}{answer} [grade {row["grade"]}]'
    return f'[{key}] {row["question"]}\n  -> {ours}{answer} [grade {row["grade"]}]'


def under(prefix: str, name: str) -> bool:
    """`head.prong` covers head.prong_4; `bail` covers bail.hinged; `ring` covers ring.halo."""
    return name == prefix or name.startswith((prefix + '.', prefix + '_'))


def reading_page(names: list[str], closed=lambda said: False, limit: int = PAGE_WORDS, on: frozenset = frozenset(),
                 printed: frozenset = frozenset(), held: dict | None = None) -> str:
    """Every decided place of those maps, in full and in the order it is taken: the page a designer reads before any
    search. Over `limit` words the answers lose their later sentences, never below SHORTEST words; a page still over
    then drops the question lines. `on` is what the piece is (its kind, its parts, `child`): a place whose map entry is for
    `only` other things is not printed, its rows are named by key in one line at the end. With no `on`, every place is
    printed. No row is ever left off."""
    held, filed = held or decisions(), maps()

    def said(cap, bare=False):
        seen, out, elsewhere = set(), [], {}
        for name in names:
            out.append(f'## {name.replace("_", " ")}')
            for place in filed[name]['places']:
                if on and place['state'] != 'open' and place.get('only') and not any(under(i, n) for i in place['only'] for n in on):
                    elsewhere.update(dict.fromkeys(k for k in place['rows'] if not shut(k, *held[k])))
                    continue
                out.append(f'### {place["decision"]}')
                if place['state'] == 'open':
                    out.append('  nobody has said: decide from the photo and write the question down (`ask`)')
                    continue
                for key in place['rows']:
                    path, row = held[key]
                    if key in seen:
                        out.append(f'[{key}] read above')
                    elif not shut(key, path, row):
                        out.append(_row(key, row, cap, bare))
                    seen.add(key)
        if other := [k for k in elsewhere if k not in seen and k not in printed]:
            out.append(f'## other kinds of piece\nNot printed; `rows` by name if this order has such a part: {", ".join(other)}')
        return '\n'.join(out)

    def shut(key, path, row):
        return closed(f'{path.relative_to(ROOT).as_posix()}#{key} {row["question"]} {row["answer"]}')

    def heading(cap):
        return (f'# Read first: what is already decided for {", ".join(n.replace("_", " ") for n in names)}'
                f'{"" if cap is None else " (long answers cut; `rows` gives them whole)"}\n'
                'Read this page before any search. `ask` only for what is not on it; what neither has is written down as '
                'an open question (a missed `ask` records it). Grade A or B is not chosen again; C is our choice until '
                'the photo or a measurement says otherwise.')

    room = limit - len(heading(SHORTEST).split()) - 3        # the heading and the word count share the limit
    cap, body = None, said(None)
    while len(body.split()) > room and (cap is None or cap > SHORTEST):
        cap = 80 if cap is None else cap - 8
        body = said(cap)
    if len(body.split()) > room:
        body = said(cap, bare=True)
    head = heading(cap)
    page = f'{head}\n{body}'
    return f'{page}\n({len(page.split()) + 3} words)'


def style_maps(names: list[str]) -> list[str]:
    """The maps of a style or motif among those names: filed for nothing else (`enamel` also serves kinds, so it is not one)."""
    return [n for n in names if all(item.startswith(('style.', 'motif.')) for item in maps()[n]['for'])]


def reading_pages(names: list[str], closed=lambda said: False, limit: int = PAGE_WORDS,
                  on: frozenset = frozenset()) -> list[str]:
    """`reading_page` in as many pages as it takes to shorten nothing: the piece's maps first, then the style's on pages
    of their own. A map is never divided; one too long by itself is cut as `reading_page` cuts it."""
    style, held = style_maps(names), decisions()
    printed = frozenset(k for n in names for p in maps()[n]['places']
                        if not (on and p.get('only') and not any(under(i, o) for i in p['only'] for o in on))
                        for k in p['rows'])
    packed = []                                              # (is the style's, the maps of one page)
    for of_style, group in ((False, [n for n in names if n not in style]), (True, style)):
        page = []
        for name in group:
            whole = reading_page([*page, name], closed, 10 ** 9, on, printed, held)
            if page and len(whole.split()) > limit - 40:      # room for the line that counts the pages
                packed.append((of_style, page))
                page = []
            page.append(name)
        if page:
            packed.append((of_style, page))
    pages = [reading_page(part, closed, limit - 40, on, printed, held) for _, part in packed]
    if len(pages) < 2:
        return pages
    titles = ', '.join(f'{i}: {"the style, " if of_style else ""}{" ".join(part)}'
                       for i, (of_style, part) in enumerate(packed, 1))
    return [f'# Page {i} of {len(pages)} of this order; all are to be read ({titles}).\n{page.rsplit(chr(10), 1)[0]}\n'
            f'({len(page.split()) + len(titles.split()) + 13} words)' for i, page in enumerate(pages, 1)]


def nearest(question: str, names: list[str], limit: int = NEAREST) -> list[str]:
    """The rows of those maps nearest a question, best first: rarer shared words weigh more, the decision's name most.
    A guess, to be shown as one."""
    facts, _, _, _ = index()
    often = _loose_seen()
    asked = loose([w for w in words(question) if not w[0].isdigit()]) - FRAMING
    idf = {w: math.log(1 + (len(facts) - often[w] + .5) / (often[w] + .5)) for w in asked}
    held = decisions()
    best: dict[str, float] = {}
    for name in names:
        for place in maps()[name]['places']:
            for key in place['rows']:
                if key not in held:
                    continue
                row = held[key][1]
                named = asked & loose(words(f'{place["decision"]} {key.replace("_", " ")} {row["question"]}'))
                said = asked & loose(words(f'{row["when"]} {row["answer"]} {" ".join(place["axes"])}'))
                score = 2 * sum(idf[w] for w in named) + sum(idf[w] for w in said - named)
                best[key] = max(score, best.get(key, 0))
    return sorted(best, key=lambda k: -best[k])[:limit]


def not_sure(question: str, names: list[str]) -> str:
    """What is said instead of a bare miss: the nearest rows of the maps, plainly marked. Empty without a map."""
    keys = nearest(question, names)
    if not keys:
        return ''
    return (f'NOT SURE: the nearest {len(keys)} decisions of the map of {", ".join(names)}. Use one only if it is about '
            f'your question; else it is not answered.\n{rows_text(keys)}')


def covers(fact: Fact) -> str:
    """What a fact is about, in one line: the pieces a decided row is for (else its file), its subject, a number or not."""
    where = fact.where
    if where.startswith(DECISIONS):
        where = ', '.join(next(row['for'] for _, row in decisions().values() if row['question'] == fact.title))
    else:
        where = where.rsplit(':', 1)[0]
    return f'covers: {where} | {fact.title} | number: {"yes" if NUMBER.search(fact.text) else "no"}'


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('question', nargs='*')
    p.add_argument('--map', choices=list(maps()), help="one kind's decisions and the rows that answer them")
    p.add_argument('--page', nargs='+', choices=list(maps()), help='every decided place of these kinds, in full')
    p.add_argument('--rows', nargs='+', help='decided rows by key, whole')
    p.add_argument('--on', nargs='+', default=[], help='with --page: what the piece is (kind, parts, child)')
    p.add_argument('--kind', action='append', default=[], choices=list(KINDS))
    p.add_argument('--limit', type=int, default=8)
    p.add_argument('--hide', action='append', default=[], help='a design id whose own measurements stay closed')
    a = p.parse_args(argv)
    if a.page:
        print('\n\n'.join(reading_pages(a.page, on=frozenset(a.on))))
        return 0
    if a.map or a.rows:
        print('\n\n'.join(filter(None, (map_text(a.map) if a.map else '', rows_text(a.rows) if a.rows else ''))))
        return 0
    found = ask(' '.join(a.question), a.limit, tuple(a.kind), tuple(a.hide))
    question = ' '.join(a.question)
    answered = answers(question, found)
    if not answered:
        print('NOT IN THE POOL: no line carries what is asked. Do not take a number from the related lines below; '
              'write this question down as a miss.' + ('\n\nrelated only:' if found else ''))
    print('\n'.join(f'{covers(f)}\n{f.show()}' for f in found))
    guess = not_sure(question, maps_asked(question)) if not answered or len(answered) < 2 else ''
    if guess:
        print('\n' + guess)
    if answered:
        print(CHECK)
    return 0 if answered else 1


if __name__ == '__main__':
    raise SystemExit(main())
