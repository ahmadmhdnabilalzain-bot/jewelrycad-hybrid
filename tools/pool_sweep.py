"""Find the holes in the pool before an order does (founder, ledger #119): every question a job could ask, asked now.

    uv run python tools/pool_sweep.py --questions   # write tools/pool_sweep/questions.tsv (fix it before counting)
    uv run python tools/pool_sweep.py --count       # ask them all; writes answers.tsv and sample.txt
    uv run python tools/pool_sweep.py --report      # GAP % and WEAK % by kind and overall, worst holes first

The questions are bench.searches.questions of one-element readings, over kind x part x technique x stone shape x
karat, minus the pairs no jeweller makes (SKIP_* below). GAP = no answer, or an answer beside the point; which answers
are beside the point is read by hand from sample.txt and written to judged.tsv (question<TAB>1 answers, 0 beside).
WEAK = answered, but by no A or B source. How often a thing is ordered is OUR ASSUMPTION (WEIGHT_* below), no source.
"""
from __future__ import annotations

import argparse
import csv
import math
import random
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'engine'))

from bench import grade, know, searches, vocabulary  # noqa: E402
from bench.reading import Element, Reading  # noqa: E402

OUT = ROOT / 'tools/pool_sweep'
SHAPES = {'round': .60, 'oval': .10, 'pear': .06, 'princess': .06, 'emerald cut': .04, 'cushion': .04, 'marquise': .02,
          'heart': .01, 'asscher': .01, 'radiant': .01, 'trillion': .005, 'baguette': .02, 'cabochon': .02, 'pearl': .03}
METALS = {'18k yellow': .40, '21k yellow': .20, '22k yellow': .12, '14k yellow': .08, '18k white': .15, '18k rose': .05}
WEIGHT_FAMILY = {'ring': .45, 'earring': .22, 'pendant': .15, 'bracelet': .10, 'necklace': .05, 'brooch': .015,
                 'cufflinks': .005, 'tie_bar': .005, 'anklet': .005}
ALL = tuple(WEIGHT_FAMILY)
# SKIP list, said as what each section of the vocabulary goes with; anything else is a nonsense pair
SECTION_FAMILIES = {
    'profile': ('ring', 'bracelet'), 'shank': ('ring',),
    'head': ('ring', 'earring', 'pendant', 'bracelet', 'necklace', 'brooch'),
    'gallery': ('ring', 'earring', 'pendant', 'bracelet', 'brooch'),
    'chain': ('necklace', 'bracelet', 'anklet', 'pendant'), 'bail': ('pendant', 'necklace'), 'finding': ('earring',)}
SKIP_PART_FAMILY = {'head.signet_table': ('earring', 'bracelet', 'necklace'), 'head.tension': ('earring', 'necklace', 'brooch'),
                    'head.none_band': ('earring', 'pendant', 'necklace', 'brooch')}
EXTRA_FAMILY = {'cufflinks': ('head.bezel', 'head.signet_table', 'head.dome_pave', 'head.prong_4', 'head.figurative'),
                'tie_bar': ('head.bezel', 'head.dome_pave', 'head.figurative')}
ANY_SHAPE = tuple(s for s in SHAPES if s != 'pearl')
STONE_PARTS = {   # part -> the shapes it can hold
    'head.prong_4': ANY_SHAPE, 'head.prong_6': ('round', 'oval', 'cushion', 'cabochon'), 'head.prong_3': ('round', 'trillion'),
    'head.prong_4_claw': ANY_SHAPE, 'head.double_claw': ('round', 'oval', 'cushion', 'emerald cut'),
    'head.v_prong': ('pear', 'marquise', 'heart', 'princess', 'trillion'), 'head.compass': ('round', 'princess'),
    'head.basket': ANY_SHAPE, 'head.peg': ('round', 'pearl'), 'head.crown': ('round', 'oval'),
    'head.trellis': ('round', 'oval'), 'head.tulip': ('round', 'oval'), 'head.bezel': (*ANY_SHAPE, 'pearl'),
    'head.tension': ('round', 'princess', 'oval'), 'head.illusion': ('round', 'princess'),
    'head.halo': ANY_SHAPE, 'head.cluster': ('round', 'oval', 'pear', 'marquise'),
    'head.flower_cluster': ('round', 'pear', 'marquise'), 'head.shared_prong': ('round', 'oval', 'princess', 'emerald cut'),
    'head.bar': ('round', 'princess', 'baguette'), 'head.signet_table': ('round', 'oval', 'princess'),
    'head.dome_plate': ('round',), 'head.dome_pave': ('round',), 'head.figurative': ('round', 'cabochon'),
    'shank.pave': ('round',), 'shank.channel': ('round', 'princess', 'baguette'), 'shank.shared_prong': ('round', 'oval'),
    'gallery.hidden_halo': ('round',), 'pave.bead_set': ('round',), 'setting.bezel_tube': ('round', 'oval', 'cabochon'),
    'motif.flower': ('round', 'pear', 'marquise'), 'motif.star_rosette': ('round',), 'motif.sunburst': ('round',),
    'motif.butterfly': ('round', 'marquise', 'pear'), 'motif.leaf': ('round', 'marquise'), 'motif.serpent': ('round', 'pear')}
NO_TECHNIQUE = ('plain',)


def families_of(part: str) -> tuple[str, ...]:
    section = part.split('.')[0]
    base = SECTION_FAMILIES.get(section, ALL if section != 'style' else ALL)
    if section in SECTION_FAMILIES:
        base = tuple(f for f in base if f not in SKIP_PART_FAMILY.get(part, ()))
        base += tuple(f for f, parts in EXTRA_FAMILY.items() if part in parts)
    return base


def severity(key: str, name: str) -> str:
    section = name.split('.')[0]
    if key.endswith('stones') or (key.endswith(('part', 'sizes')) and name in STONE_PARTS):
        return 'stone lost'
    if key in ('piece.wear', 'piece.size'):
        return 'does not fit'
    if key in ('piece.metal', 'piece.weight') or key.endswith('sizes') or section in ('chain', 'bail', 'finding'):
        return 'breaks'
    return 'looks'


def all_questions() -> dict[tuple[str, str], tuple[float, str, str]]:
    """{(family, question): (weight, severity, what asked it)}."""
    out: dict[tuple[str, str], tuple[float, str, str]] = {}

    def add(family, reading, keys, name, weight):
        for s in searches.questions(reading):
            if s.key.split('.')[-1] not in keys:
                continue
            old = out.get((family, s.question))
            out[(family, s.question)] = (weight + (old[0] if old else 0), severity(s.key, name), f'{name} {s.key}')

    from bench.reading import constructions
    for part in vocabulary.parts():
        for family in families_of(part):
            shapes = STONE_PARTS.get(part, ())
            for shape in shapes or ('',):
                w = SHAPES[shape] / sum(SHAPES[s] for s in shapes) if shapes else 1.0
                element = Element(part, shape, 1, part, 'main', 1 if shape else 0)
                add(family, Reading(family, 'worn', '18k yellow', 'x', (element,)), ('part', 'sizes', 'stones'), part, w)
    techniques = [*(p for p in vocabulary.parts() if p.split('.')[0] not in (*SECTION_FAMILIES, 'style', 'motif')),
                  *(c for c in constructions() if c not in NO_TECHNIQUE)]
    for technique in dict.fromkeys(techniques):
        for family in ALL:
            element = Element('head.bezel', '', 1, technique, 'main')
            add(family, Reading(family, 'worn', '18k yellow', 'x', (element,)), ('technique',), technique, 1.0)
    for kind in vocabulary.kinds():
        family = kind.split('.')[0]
        for metal, w in METALS.items():
            reading = Reading(kind, 'worn', metal, 'x', (Element('head.bezel', '', 1, 'plain', 'main'),))
            for s in searches.questions(reading):
                if not s.key.startswith('piece.'):
                    continue
                share = w if s.key == 'piece.metal' else 1 / len(METALS)
                old = out.get((family, s.question))
                out[(family, s.question)] = ((old[0] if old else 0) + share * 8, severity(s.key, kind), f'{kind} {s.key}')
    return out


def read_tsv(name: str) -> list[list[str]]:
    path = OUT / name
    return [r for r in csv.reader(path.open(encoding='utf-8'), delimiter='\t')] if path.exists() else []


def write_tsv(name: str, rows) -> None:
    OUT.mkdir(exist_ok=True)
    with (OUT / name).open('w', encoding='utf-8', newline='') as f:
        csv.writer(f, delimiter='\t', lineterminator='\n').writerows(rows)


def graded(fact) -> str:
    said = re.search(r'\[grade ([ABC])\]', fact.text)
    return said[1] if said else grade.of_text(f'{fact.title} {fact.text}', fact.where)


def count(per_family: int = 12, seed: int = 119) -> None:
    rows, answers, sample = read_tsv('questions.tsv'), {}, []
    for q in dict.fromkeys(r[1] for r in rows):
        found = know.ask(q, limit=searches.ANSWERS)
        status = 'none' if not found else 'strong' if any(graded(f) in 'AB' for f in found) else 'weak'
        answers[q] = (status, found)
    write_tsv('answers.tsv', [[*r, answers[r[1]][0]] for r in rows])
    rng = random.Random(seed)
    for family in ALL:
        mine = [r for r in rows if r[0] == family and answers[r[1]][0] != 'none']
        size = 2 * per_family if family in ('ring', 'earring') else per_family if len(mine) > per_family else len(mine)
        picked: dict[str, None] = {}
        while len(picked) < min(size, len(mine)):
            picked[rng.choices(mine, [float(r[2]) for r in mine])[0][1]] = None
        for q in picked:
            sample.append(f'## {family} | {q}')
            sample += [f'  - {f.where.split("/")[-1]} | {f.title[:60]} | {" ".join(f.text.split())[:130]}'
                       for f in answers[q][1]]
    (OUT / 'sample.txt').write_text('\n'.join(sample) + '\n', encoding='utf-8')


def report() -> None:
    rows = read_tsv('answers.tsv')
    judged = {(r[0], r[1]): r[2] == '1' for r in read_tsv('judged.tsv')}
    total = defaultdict(float)
    print('| kind | questions | none % | beside % (read, ± 95 %) | GAP % | WEAK % |\n|---|---|---|---|---|---|')
    for family in ALL:
        mine = [r for r in rows if r[0] == family]
        weight = sum(float(r[2]) for r in mine)
        share = lambda status: 100 * sum(float(r[2]) for r in mine if r[5] == status) / weight
        read = [ok for (f, _), ok in judged.items() if f == family]
        n, bad = len(read), read.count(False)
        beside = 100 * bad / n if n else float('nan')
        p = (bad + 2) / (n + 4)                               # Agresti-Coull: honest when nothing was found bad
        margin = 196 * math.sqrt(p * (1 - p) / (n + 4))
        none, weak = share('none'), share('weak')
        gap = none + beside * (1 - none / 100)
        print(f'| {family} | {len(mine)} | {none:.1f} | {beside:.0f} (n={n}) ± {margin:.0f} | {gap:.1f} | {weak:.1f} |')
        for key, value in (('none', none), ('gap', gap), ('weak', weak), ('beside', beside), ('var', (margin * WEIGHT_FAMILY[family]) ** 2)):
            total[key] += value * (1 if key == 'var' else WEIGHT_FAMILY[family])
    whole = sum(WEIGHT_FAMILY.values())
    print(f'| **all, weighted** | {len(rows)} | {total["none"] / whole:.1f} | {total["beside"] / whole:.1f} '
          f'± {math.sqrt(total["var"]) / whole:.0f} | **{total["gap"] / whole:.1f}** | **{total["weak"] / whole:.1f}** |')


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('--questions', action='store_true')
    p.add_argument('--count', action='store_true')
    p.add_argument('--report', action='store_true')
    p.add_argument('--seed', type=int, default=119, help='of the sample to be read')
    a = p.parse_args(argv)
    if a.questions:
        rows = sorted([f, q, f'{w:.4f}', sev, src] for (f, q), (w, sev, src) in all_questions().items())
        write_tsv('questions.tsv', rows)
        print(len(rows), 'kind-question pairs,', len({r[1] for r in rows}), 'different questions')
    if a.count:
        count(seed=a.seed)
    if a.report:
        report()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
