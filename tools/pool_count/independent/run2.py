"""Second set: each question and its rewording as the design agent's `ask` tool answers it (engine/jeweller/workshop.py
`_ask`, same calls), plus the piece's decided page. Writes OUT/<kind>.q.json and OUT/<kind>.page.

    python tools/pool_count/independent/run2.py REPO_ROOT QUESTIONS.tsv OUT        (read only on REPO_ROOT)
"""
import csv
import json
import re
import sys
from pathlib import Path

ROOT, QUESTIONS, OUT = map(Path, sys.argv[1:4])
sys.path.insert(0, str(ROOT / 'engine'))
from bench import brief, know  # noqa: E402
from bench.reading import Element, Reading  # noqa: E402
from jeweller import misses  # noqa: E402

B = ('bail', 'plain', 0)
P4 = ('head.prong_4', 'plain', 1)
LET = ('motif.lettering', 'plain', 0)
READINGS = {
    'solitaire': ('ring.solitaire', [P4]),
    'pave_eternity': ('ring.eternity', [('shank.pave', 'pave.bead_set', 40)]),
    'bezel_signet': ('ring.signet', [('head.signet_table', 'plain', 0), ('head.bezel', 'plain', 1)]),
    'openwork_ring': ('ring.band', [('openwork', 'openwork', 0)]),
    'animal_ring': ('ring.figurative', [('head.figurative', 'plain', 0)]),
    'stud': ('earring.stud', [P4]),
    'hoop': ('earring.hoop', []),
    'drop_earring': ('earring.drop', []),
    'pendant': ('pendant', [B, P4]),
    'locket': ('pendant.locket', [B]),
    'name_pendant': ('pendant', [B, LET]),
    'brooch': ('brooch', []),
    'chain': ('necklace', [('chain.curb', 'plain', 0)]),
    'tennis': ('bracelet.tennis', [('head.prong_4', 'plain', 40)]),
    'link_bracelet': ('bracelet.link', []),
    'bangle': ('bracelet.bangle.hinged', []),
    'turkish': ('bracelet.bangle', [('style.ottoman', 'plain', 0)]),
    'gulf': ('necklace', [('style.gulf_bridal', 'plain', 0)]),
    'islamic': ('pendant', [('style.arabian_amulet', 'plain', 0), LET]),
    'casting': ('ring.band', []),
    'cufflinks': ('cufflinks', []),
    'tie_bar': ('tie_bar', []),
    'religious_pendant': ('pendant', [B]),
}
# the two mixed kinds take the piece each question is about, in question order
MIXED = {
    'children': ['earring.stud', 'bracelet', 'pendant', 'ring.band', 'bracelet.bangle', 'bracelet', 'pendant', 'pendant',
                 'bracelet', 'pendant', 'brooch', 'bracelet'],
    'parts': ['pendant', 'ring.band', 'ring.band', 'ring.band', 'ring.band', 'ring.band', 'ring.figurative', 'ring.band',
              'pendant', 'pendant', 'bracelet.bangle', 'pendant'],
}


def names_of(row):
    kind = row['kind']
    if kind == 'casting':
        return ['casting_finishing']
    piece, parts = READINGS[kind] if kind in READINGS else (MIXED[kind][int(row['id'][-3:]) - 101], [])
    names = brief.maps_of(Reading(piece, 'worn', '18k yellow', 'not given',
                                  tuple(Element(n, '', 1, t, 'main', s) for n, t, s in parts)))
    return names + ['casting_finishing'] if kind == 'parts' and 'casting_finishing' not in names else names


def key_of(fact):
    if fact.where.startswith(know.DECISIONS):
        return next(k for k, (_, r) in know.decisions().items() if r['question'] == fact.title)
    return None


def pack(fact):
    body = re.sub(r'\s+', ' ', fact.text).strip()
    return {'key': key_of(fact), 'where': fact.where, 'title': fact.title, 'body': body,
            'seen': fact.show().split('\n')[1].strip()}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    rows = list(csv.DictReader(QUESTIONS.open(encoding='utf-8'), delimiter='\t', quoting=csv.QUOTE_NONE))
    pages = {}
    for kind in dict.fromkeys(r['kind'] for r in rows):
        said = []
        for r in (r for r in rows if r['kind'] == kind):
            names = names_of(r)
            if tuple(names) not in pages:
                pages[tuple(names)] = know.reading_page(names) if names else ''
            page = pages[tuple(names)]
            have, related, guess = [], [], []
            for q in (r['question'], r['rewording']):
                found = know.ask(q)
                got = know.answers(q, found)
                have += [f for f in got if f.where not in [h.where for h in have]]
                if not got:
                    related += [f for f in found if f.where not in [h.where for h in related]]
                if not got or misses.strength(got) != 'strong':
                    asked = sorted(set(know.maps_asked(q)) | set(names))
                    guess += know.nearest(q, asked) if asked else []
            said.append({**r, 'maps': names, 'have': [pack(f) for f in have],
                         'related': [pack(f) for f in related if f.where not in [h.where for h in have]],
                         'guess': list(dict.fromkeys(guess))})
        (OUT / f'{kind}.q.json').write_text(json.dumps(said, ensure_ascii=False), encoding='utf-8')
        print(kind, len(said), sorted({n for s in said for n in s['maps']}))
    (OUT / 'pages.json').write_text(json.dumps({' '.join(k): v for k, v in pages.items()}, ensure_ascii=False),
                                    encoding='utf-8')


main()
