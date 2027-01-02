"""Run: python engine/test_pieces.py (offline). Every kind of jewelry through the stages a customer sees: what it is
called on both sides, which size it needs, what a change of its length does, and what happens to a piece the full CAD
does not build yet."""
import contextlib
import json
import re
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace as NS

import trimesh

sys.path.insert(0, str(Path(__file__).parent))
import contract as C  # noqa: E402
import design_spec as DS  # noqa: E402
import handed_over as H  # noqa: E402
import job as J  # noqa: E402
import pieces  # noqa: E402
import retry as R  # noqa: E402
import test_retry as T  # noqa: E402
import understand as U  # noqa: E402

TMP = Path(tempfile.mkdtemp())
WEB = C.ROOT / 'web' / 'lib'
RECORDED = json.loads(C.READINGS[0].read_text())['readings']


def reading(key, **piece) -> dict:
    spec = json.loads(json.dumps(RECORDED[key]['spec']))
    spec['piece'].update(piece)
    return spec


# the app's piece -> (a reading of one, the size its order carries, the size the engine gets)
ORDERS = {
    'ring': (reading('rg154'), {'kind': 'ring', 'system': 'US', 'value': '7', 'inner_diameter_mm': 17.32}, {'id_mm': 17.32}),
    'bracelet': (reading('glbr0020'), {'kind': 'length', 'value': 18, 'unit': 'cm', 'length_mm': 180.0}, {'length_mm': 180.0}),
    'bangle': (reading('glbr0020', type='bracelet.cuff'), {'kind': 'length', 'value': 8, 'unit': 'in'}, {'length_mm': 203.2}),
    'anklet': (reading('glbr0020', type='bracelet.anklet'), {'kind': 'length', 'value': 25, 'unit': 'cm', 'length_mm': 250.0},
               {'length_mm': 250.0}),
    'necklace': (reading('gpd0006', category='necklace'), {'kind': 'length', 'value': 45, 'unit': 'cm', 'length_mm': 450.0},
                 {'length_mm': 450.0}),
    'pendant': (reading('gpd0006'), {'kind': 'none'}, None),
    'earrings': (reading('earring122'), {'kind': 'none'}, None),
}


class Reader:
    name, notes = 'live', []

    def __init__(self, spec):
        self.spec = spec

    def build_request(self, image, order_note=''):
        return order_note

    def _ask(self, note):
        self.notes.append(note)
        return U.parse_spec(self.spec)

    def read(self, image=None, key=None):
        return U.parse_spec(self.spec)


def test_both_sides_know_the_same_pieces():
    listed = re.search(r'PIECE_TYPES = \[(.*?)\]', (WEB / 'types.ts').read_text())[1]
    assert set(re.findall(r'"(\w+)"', listed)) == {*pieces.PIECES, 'auto'}
    assert {p.category for p in pieces.PIECES.values()} == set(DS.CATEGORIES)
    lengths = re.findall(r'(\w+): \{ cm: \d+, label: "[^"]*", min: (\d+), max: (\d+) \}', (WEB / 'sizes.ts').read_text())
    assert {n: (int(a), int(b)) for n, a, b in lengths} == {p.name: p.length_cm for p in pieces.PIECES.values()
                                                            if p.length_cm}
    for kind in DS.vocabulary()['piece_type']:
        piece = pieces.of_spec(NS(piece=NS(category=DS.piece_category(kind), type=kind)))
        assert piece.category == DS.piece_category(kind)
        assert (piece.name == 'bangle') == (kind.split('.')[:2] in (['bracelet', 'bangle'], ['bracelet', 'cuff'])), kind
    for wrong in ('auto', 'earring', 'brooch', None):
        with contextlib.suppress(ValueError):
            raise AssertionError((wrong, pieces.named(wrong)))


def test_analyze_names_every_piece():
    G = C._module('photo_gate')
    kept, G.check_many = G.check_many, lambda photos, **kw: NS(ok=True)
    live, photo = C.live_reader, TMP / 'nobody_has_seen_this.png'
    work = lambda: Path(tempfile.mkdtemp(dir=TMP))  # one design each: a design's reading is bought once
    T.Image.new('RGB', (64, 64), 'white').save(photo)
    try:
        for name, (spec, size, _) in ORDERS.items():
            C.live_reader = lambda spec=spec: Reader(spec)
            Reader.notes.clear()
            r = C.stage_analyze(photo, {'piece_type': name, 'size': size}, NS(step=lambda *a: None), work())['result']
            assert (r['piece_type'], r['needs_size']) == (name, size['kind'] != 'none'), (name, r['piece_type'])
            assert Reader.notes == [f'the piece is {pieces.PIECES[name].reading}'], Reader.notes
            assert pieces.PIECES[name].noun in r['summary'] and r['weights']['18k']['recommended']['g'] > 0, r['summary']
            # "not sure": the engine says what it is, without being told
            r = C.stage_analyze(photo, {'piece_type': 'auto', 'size': None}, NS(step=lambda *a: None), work())['result']
            assert r['piece_type'] == name, r['piece_type']
    finally:
        G.check_many, C.live_reader = kept, live


def test_a_length_can_be_changed():
    def planned(piece, text, size=None):
        spec, ordered, _ = ORDERS[piece]
        order, wishes, outcomes = C.plan_changes({'piece_type': piece, 'spec': spec, 'size': size or ordered, 'karat': '18k',
                                                  'changes': [{'id': 'c1', 'text': text, 'latest': True}]})
        return order['size'], [w['text'] for w in wishes], outcomes
    for piece, text, mm in (('bracelet', '19 cm please', 190), ('bracelet', 'length 7.5 inches', 190.5),
                            ('necklace', 'make it 50cm long', 500), ('bangle', 'change the size to 21.5 cm', 215)):
        size, wishes, outcomes = planned(piece, text)
        assert C.size_of({'size': size}) == {'length_mm': mm} and not wishes and outcomes[0]['applied'], (text, size, wishes)
    for piece, text, note in (('bracelet', '45 cm', 'a bracelet can be 12 to 26 cm long'), ('bracelet', '18 cm', 'already'),
                              ('bangle', '8 in', 'already'), ('necklace', '18 cm', '30 to 90')):
        size, wishes, outcomes = planned(piece, text)
        assert size == ORDERS[piece][1] and not wishes and note in outcomes[0]['note'], (text, outcomes)
    # not a length of the piece, or a piece that has none: a wish for the design, never an order for another size
    for piece, text in (('bracelet', 'make it 2 cm longer'), ('necklace', 'a 3 cm pendant drop'), ('pendant', '3 cm'),
                        ('earrings', 'make them 4 cm'), ('ring', '2 cm'), ('bracelet', 'size 7')):
        size, wishes, outcomes = planned(piece, text)
        assert size == ORDERS[piece][1] and wishes == [text] and not outcomes, (piece, text, size, outcomes)


def test_build_gets_the_size_of_every_piece():
    photo, _ = T.setup(TMP)
    for name, (spec, size, want) in ORDERS.items():
        asked = {}

        def guard(photo, ring_size, karat, weight, stone, job_dir, asked=asked, **kw):
            asked.update(kw, size=ring_size)
            return {'status': 'escalated', 'attempts': [{}]}
        work = Path(tempfile.mkdtemp(dir=TMP))
        r = C.stage_build(photo, {'piece_type': name, 'spec': spec, 'size': size, 'karat': '18k'},
                          NS(step=lambda *a: None, watch=lambda *a: None, poll=lambda: None), work,
                          guard=guard, vision=object())
        assert r['status'] == 'finalizing' and asked['size'] == want and asked['cad_only'] is True, (name, asked)
        assert asked['understand_provider'].read().piece.category == pieces.PIECES[name].category


def test_build_asks_for_the_size_it_was_not_given():
    """An order that reaches the build naming a piece worn to a size, and no size: asked, never built at a default."""
    photo, _ = T.setup(TMP)
    for name, what in (('ring', 'ring size'), ('bracelet', 'length'), ('bangle', 'length'), ('necklace', 'length')):
        built = []
        try:
            C.stage_build(photo, {'piece_type': name, 'spec': ORDERS[name][0], 'size': {'kind': 'none'}, 'karat': '18k'},
                          NS(step=lambda *a: None, watch=lambda *a: None, poll=lambda: None),
                          Path(tempfile.mkdtemp(dir=TMP)), guard=lambda *a, **kw: built.append(a) or
                          {'status': 'escalated', 'attempts': [{}]}, vision=object())
        except H.NotDeliverable as e:
            assert f'what {what}?' in str(e), (name, str(e))
        else:
            raise AssertionError(f'{name}: built with no {what}')
        assert not built, name


@contextlib.contextmanager
def fake_modules(**more):
    """run_job without the photo models; None for a module takes its step away."""
    pre = NS(image=T.Image.new('RGB', (64, 64), 'white'), mask=None, info={}, warnings=[], bbox=(0, 0, 64, 64))
    fakes = {'photo_gate': NS(check_many=lambda photos, views=None: NS(
        ok=True, primary=0, extra_views=[], results=[NS(ok=True, reasons=[], pre=pre)], requests=[],
        to_json=lambda: {'ok': True})), 'preprocess': NS(preprocess=lambda *a, **kw: pre, release_models=lambda: None), **more}
    real = J.module
    J.module = lambda n: fakes[n] if n in fakes else real(n)
    try:
        yield
    finally:
        J.module = real


def test_piece_without_cad_goes_to_a_person():
    """No CAD builder for the category (each has one now: here they are taken away): the honest reason is on record,
    nothing is bought and no AI mesh goes out."""
    ring_only = NS(BUILDERS={'ring': J.module('cad.categories').BUILDERS['ring']})
    with fake_modules(**{'cad.categories': ring_only}):
        for name in ('bracelet', 'bangle', 'necklace', 'pendant', 'earrings'):
            spec, _, size = ORDERS[name]
            photo, cache = T.setup(TMP)
            d = TMP / f'nocad_{name}'
            rep = R.guarded_job(photo, size, job_dir=d, runner=J.run_job, cache=cache, isolate=False, spec_key='order',
                                understand_provider=C.OrderReader(spec), cad=True, cad_only=True, record_regression=False)
            category = pieces.PIECES[name].category
            assert rep['status'] == 'escalated' and not (d / 'delivery').exists(), (name, rep['status'])
            assert not T.TRIPO and rep['tripo']['calls'] == 0, (name, T.TRIPO)
            assert len(rep['attempts']) == 1, (name, [a['strategy'] for a in rep['attempts']])
            job = json.loads((d / 'attempts' / '00' / 'job_report.json').read_text())
            assert f'no CAD path for a {category}' in job['error'], (name, job['error'])
            assert rep['stopped'] == f'the full CAD has no builder for a {category} yet', rep
            assert not list(d.rglob('*.stl')) and not list(d.rglob('*.3dm')), name
            assert C.finalizing(rep)['status'] == 'finalizing'


def test_every_piece_is_repaired_for_casting():
    """NOTESA-04: castfix ran for rings only. The others have no shank and no finger hole to keep."""
    asked = []

    def fix(mesh, keep_out=None, kind='ring'):
        asked.append(kind)
        return mesh, {'changed': False, 'verdict': 'pass'}
    sketch = TMP / 'sketch.glb'
    trimesh.creation.box((1, 1, 1)).export(sketch)
    kept, J.non_ring_geometry = J.non_ring_geometry, lambda *a, **kw: (trimesh.creation.box((4, 4, 2)), [], [], [], [])
    try:
        with fake_modules(castfix=NS(fix=fix), lighten=None, judge=None):
            for name in ('bracelet', 'bangle', 'necklace', 'pendant', 'earrings'):
                spec, _, size = ORDERS[name]
                photo, _ = T.setup(TMP)
                d = J.run_job(photo, size, 18, job_dir=TMP / f'fix_{name}', glb=sketch, render=False, spec_key='order',
                              understand_provider=C.OrderReader(spec))
                steps = {s['step']: s['status'] for s in json.loads((d / 'job_report.json').read_text())['steps']}
                assert steps.get('castfix') == 'ok', (name, steps)
    finally:
        J.non_ring_geometry = kept
    assert asked == [None] * 5, asked


def test_every_word_of_the_vocabulary_has_a_builder():
    """The two lists side by side: what a reading may say, and what something takes. An entry nobody takes was how
    anklet, cufflinks and tie_bar stood in the vocabulary with no category (30 December)."""
    from bench import reading as BR, start, vocabulary as BV
    builders, v = J.module('cad.categories').BUILDERS, DS.vocabulary()
    for kind in v['piece_type']:
        category = DS.piece_category(kind)
        piece = pieces.of_spec(NS(piece=NS(category=category, type=kind)))
        assert category in builders, f'{kind}: no CAD builder for {category}'
        assert (piece.name == 'anklet') == ('anklet' in kind), (kind, piece.name)
        worked = H.order_of({'piece_type': piece.name, 'karat': '18k'}, None)['kind']
        family = kind.split('.')[0]                                   # what the jeweller agent reads it as
        assert family in BR.ORDER_FAMILIES[worked], f'{kind}: the bench refuses a {family} reading for a {worked} order'
    for name in pieces.PIECES:
        worked = H.order_of({'piece_type': name, 'karat': '18k'}, None)['kind']
        assert worked in H.RENDER_KIND and worked in start.ASSUMED_MM and worked in BR.ORDER_FAMILIES, (name, worked)
    for family in BV.families():
        assert any(family in taken for taken in BR.ORDER_FAMILIES.values()), f'{family}: no order takes it'
    assert all(order in H.RENDER_KIND for order in BR.ORDER_FAMILIES)


def test_an_anklet_is_one_thing_whichever_word_names_it():
    spec = U.parse_spec(reading('glbr0020', type='anklet.chain'))
    assert spec.piece.type == 'bracelet.anklet' and pieces.of_spec(spec).name == 'anklet'
    assert H.order_of({'piece_type': 'anklet', 'karat': '18k'}, {'length_mm': 250.0}) == {
        'karat': '18k', 'stone': 'cz', 'kind': 'bracelet', 'length_mm': 250.0}


def test_what_the_older_path_cannot_build_goes_to_the_bench():
    """Cufflinks and tie bars: the reader can name them, so it is never forced to call them something with a builder
    (cufflinks as earrings would get ear posts), and the reading stops there, naming the bench path."""
    v = DS.vocabulary()
    offered = DS.json_schema()['properties']['piece']['properties']['type']['enum']
    for kind in ('cufflinks.swivel', 'cufflinks.toggle', 'cufflinks.chain', 'cufflinks.fixed', 'tie_bar.clip'):
        assert kind in v['bench_kind'] and kind not in v['piece_type'] and kind in offered, kind
        for category in DS.CATEGORIES:
            try:
                U.parse_spec(reading('earring122', category=category, type=kind))
            except DS.BenchKind as e:
                assert 'bench path' in str(e) and kind in str(e), e
            else:
                raise AssertionError(f'{kind} was accepted as a {category}')
    asked = []

    def answer(**request):
        asked.append(request)
        block = NS(type='text', text=json.dumps(reading('earring122', type='cufflinks.swivel')))
        return NS(stop_reason='end_turn', content=[block])
    try:
        U.model_answer.ask(answer, {}, lambda text: U.parse_spec(json.loads(text)), 'vision reader')
    except DS.BenchKind:
        assert len(asked) == 1, 'asked again: a second answer could name a kind that gets built'
    else:
        raise AssertionError('accepted')


if __name__ == '__main__':
    for name, f in [x for x in globals().items() if x[0].startswith('test_') and callable(x[1])]:
        f()
        print('ok', name)
