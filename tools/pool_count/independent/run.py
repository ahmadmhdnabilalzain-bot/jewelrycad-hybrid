"""Ask each question of questions.tsv as the design agent's `ask` tool does (search, then `answers`), in both wordings,
and write per kind: the brief's decided page of that kind, then what each question brings.

    python tools/pool_count/independent/run.py OUTDIR          (read only on knowledge/ and engine/)
A decided row that already stands on the page is printed by its key only.
"""
import csv
import re
import sys
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parents[2] / 'engine'))
from bench import brief, know  # noqa: E402
from bench.reading import Element, Reading  # noqa: E402

# kind of the count -> (piece kind, [(element name, technique, stones)], words)
READINGS = {
    'solitaire': ('ring.solitaire', [('head.prong_4', 'plain', 1)]),
    'pave_eternity': ('ring.eternity', [('shank.pave', 'pave.bead_set', 40)]),
    'bezel_signet': ('ring.signet', [('head.signet_table', 'plain', 0), ('head.bezel', 'plain', 1)]),
    'openwork_ring': ('ring.band', [('openwork', 'openwork', 0)]),
    'animal_ring': ('ring.figurative', [('head.figurative', 'plain', 0)]),
    'stud': ('earring.stud', [('head.prong_4', 'plain', 1)]),
    'hoop': ('earring.hoop', []),
    'drop_earring': ('earring.drop', []),
    'pendant': ('pendant', [('bail', 'plain', 0), ('head.prong_4', 'plain', 1)]),
    'locket': ('pendant.locket', [('bail', 'plain', 0)]),
    'name_pendant': ('pendant', [('bail', 'plain', 0)]),
    'brooch': ('brooch', []),
    'chain': ('necklace', [('chain.curb', 'plain', 0)]),
    'tennis': ('bracelet.tennis', [('head.prong_4', 'plain', 40)]),
    'link_bracelet': ('bracelet.link', []),
    'bangle': ('bracelet.bangle.hinged', []),
    'turkish': ('bracelet.bangle', [('style.ottoman', 'plain', 0)]),
    'gulf': ('necklace', [('style.gulf_bridal', 'plain', 0)]),
    'islamic': ('pendant', [('style.arabian_amulet', 'plain', 0)]),
    'casting': ('ring.band', []),
}


def reading(kind):
    piece, parts = READINGS[kind]
    elements = tuple(Element(n, '', 1, t, 'main', s) for n, t, s in parts)
    return Reading(piece, 'worn', '18k yellow', 'not given', elements)


def names_of(kind):
    return ['casting_finishing'] if kind == 'casting' else brief.maps_of(reading(kind))


def short(fact, on_page, chars):
    if fact.where.startswith(know.DECISIONS):
        key = next((k for k, (_, r) in know.decisions().items() if r['question'] == fact.title), '?')
        if key in on_page:
            return f'@{key}'
        return f'@@{key} (not on page) {re.sub(r"\s+", " ", fact.text)[:chars]}'
    where = fact.where.replace('knowledge/', 'k/').replace('agent/', 'a/')
    return f'{where} | {fact.title[:60]} | {re.sub(r"\s+", " ", fact.text)[:chars]}'


def main(out):
    out.mkdir(parents=True, exist_ok=True)
    rows = list(csv.DictReader((HERE / 'questions.tsv').open(encoding='utf-8'), delimiter='\t', quoting=csv.QUOTE_NONE))
    for kind in READINGS:
        names = names_of(kind)
        page = know.reading_page(names) if names else ''
        on_page = set(re.findall(r'^\[([a-z0-9_]+)\]', page, re.M))
        (out / f'{kind}.page').write_text(f'maps: {names}\n{page}', encoding='utf-8')
        said = []
        for r in (r for r in rows if r['kind'] == kind):
            have, related, guess = [], [], []
            for q in (r['question'], r['rewording']):
                found = know.ask(q)
                got = know.answers(q, found)
                have += [f for f in got if f.where not in [h.where for h in have]]
                if not got:
                    related += [f for f in found[:3] if f.where not in [h.where for h in related]]
                    guess += know.nearest(q, sorted(set(know.maps_asked(q)) | set(names)), 4) if set(know.maps_asked(q)) | set(names) else []
            said.append(f'\n## {r["id"]} {r["level"][0]} {r["question"]}')
            said += [f' = {short(f, on_page, 230)}' for f in have[:7]]
            if not have:
                said.append(' NOT IN POOL (search)')
                said += [f' ~ {short(f, on_page, 130)}' for f in related[:4]]
                new = [k for k in dict.fromkeys(guess) if k not in on_page]
                if new:
                    said.append(f' guess rows off page: {" ".join(new[:4])}')
        (out / f'{kind}.hits').write_text('\n'.join(said), encoding='utf-8')
        print(kind, names, len(page.split()), 'page words;', len('\n'.join(said)), 'hit chars')


main(Path(sys.argv[1]))
