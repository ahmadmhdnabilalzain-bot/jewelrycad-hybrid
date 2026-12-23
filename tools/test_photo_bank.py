"""The photo bank keeps only reusable licences, stays polite, never lands in the repository, and splits into a sealed
set and three rounds of the stated mix.
Run: uv run python test_photo_bank.py"""
import contextlib
import hashlib
import io
import os
import random
import tempfile
from collections import Counter
from pathlib import Path

import yaml
from PIL import Image

import photo_bank as B
import photo_bank_sources as S


def refused(f, *a) -> str:
    try:
        f(*a)
    except (SystemExit, S.SourceError) as e:
        return str(e)
    raise AssertionError(f'{f.__name__} must be refused')


def test_only_reusable_licences_pass():
    for good in ('CC0', 'Public domain', 'CC BY 4.0', 'cc-by-2.0', 'CC BY 3.0 de'):
        assert S.licence_allowed(good), good
    for bad in ('CC BY-SA', 'CC BY-NC', 'CC BY-ND', 'CC BY 4.0 nc', 'CC BY-SA 4.0', 'CC BY-NC 2.0', 'CC BY-ND 4.0', 'GFDL', 'All rights reserved', ''):
        assert not S.licence_allowed(bad), bad


class Answer:
    def __init__(self, status, headers=()):
        self.status_code, self.headers = status, dict(headers)


class Session:
    def __init__(self, *answers):
        self.headers, self.answers = {}, list(answers)

    def get(self, url, **_):
        return self.answers.pop(0)


def test_one_host_is_asked_slowly_and_a_429_is_obeyed():
    waits, now = [], [0.0]

    def sleep(s):
        waits.append(s)
        now[0] += s

    http = S.Http(Session(Answer(200), Answer(429, {'retry-after': '30'}), Answer(200)), lambda: now[0], sleep)
    http.get('https://commons.wikimedia.org/a')
    http.get('https://commons.wikimedia.org/b')
    assert waits == [10.0, 30.0], waits
    http = S.Http(Session(Answer(429, {'retry-after': '77751'})), lambda: 0.0, sleep)
    assert 'asked to wait 77751' in refused(http.get, 'https://api.openverse.org/x')


class Listing:
    """Answers one Commons listing."""
    def __init__(self, *files):
        self.pages = {str(n): {'pageid': n, 'title': url, 'imageinfo': [{
            'url': url, 'width': 800 if 'small' in url else 4000, 'thumburl': url, 'descriptionurl': f'https://commons.wikimedia.org/{n}',
            'extmetadata': {'LicenseShortName': {'value': licence}, 'Artist': {'value': '<a>A. Maker</a>'}}}]}
            for n, (url, licence) in enumerate(files)}

    def json(self, *_):
        return {'query': {'pages': self.pages}}


def test_commons_keeps_reusable_pictures_only():
    found = S.commons(Listing(('https://u/ring.jpg?utm_source=x', 'CC BY 2.0'), ('https://u/film.ogv', 'CC0'), ('https://u/small.jpg', 'CC0'),
                              ('https://u/other.jpg', 'CC BY-SA 4.0')), 'Category:Gold rings', 10)
    assert [(c.title, c.credit) for c in found] == [('https://u/ring.jpg?utm_source=x', 'A. Maker')]


def test_the_bank_is_never_inside_the_repository():
    os.environ['PHOTO_BANK_DIR'] = str(B.ROOT / 'analysis' / 'bank')
    try:
        assert 'never committed' in refused(B.bank_dir)
    finally:
        del os.environ['PHOTO_BANK_DIR']


def photo(n, kind='ring', difficulty='very_complex', refusal=None):
    return {'id': f'met:{n}:0', 'sha256': hashlib.sha256(str(n).encode()).hexdigest(), 'licence': 'CC0',
            'kind': kind, 'difficulty': difficulty, 'refusal': refusal, 'source': 'met', 'hard': 'openwork'}


def stock():
    rows, n = [], 0
    for kind in B.KINDS:
        for difficulty, count in (('very_complex', 20), ('complex', 12), ('simple', 6)):
            for _ in range(count):
                n += 1
                rows.append(photo(n, kind, difficulty))
    return rows + [photo(10_000 + i, refusal=B.REFUSAL_REASONS[i % 5]) for i in range(20)]


def test_splits_have_the_sizes_and_the_mix():
    splits = B.split_bank(stock())
    assert {k: len(v) for k, v in splits.items()} == {
        'sealed': 60, 'round1': 30, 'round2': 30, 'round3': 30, 'refusals': 15}
    ids = [r['id'] for rows in splits.values() for r in rows]
    assert len(ids) == len(set(ids))
    for name in ('sealed', 'round1', 'round2', 'round3'):
        rows = splits[name]
        assert Counter(r['kind'] for r in rows) == {k: len(rows) // 6 for k in B.KINDS}
        hard = Counter(r['difficulty'] for r in rows)
        assert hard['very_complex'] >= 0.6 * len(rows) and hard['simple'] <= 0.1 * len(rows), (name, hard)
    assert B.split_bank(list(reversed(stock()))) == splits, 'the split depends only on the photos'


def test_every_refusal_reason_is_in():
    rows = [photo(i, refusal='no jewelry') for i in range(30)] + [photo(100 + i, refusal=reason) for i, reason
                                                                  in enumerate(B.REFUSAL_REASONS[1:])]
    assert {r['refusal'] for r in B.pick_refusals(rows)} == set(B.REFUSAL_REASONS)
    assert 'watch' in refused(B.pick_refusals, [r for r in rows if r['refusal'] != 'watch'])


def test_two_views_of_one_object_give_one_photo():
    second = {**photo(1), 'id': 'met:1:1', 'sha256': 'f' * 64}
    assert [r['id'] for r in B.one_per_object([second, photo(1)])] == ['met:1:0']


def test_a_short_or_unlicensed_bank_is_not_built():
    short = [r for r in stock() if not (r['kind'] == 'bangle' and r['difficulty'] == 'very_complex')]
    assert 'bangle: 0 very complex' in refused(B.split_bank, short)
    assert 'does not allow reuse' in refused(B.split_bank, [{**photo(1), 'licence': 'CC BY-NC 2.0'}])


def test_the_public_file_names_no_photo():
    splits = B.split_bank([{**r, 'source_page': 'https://x/secret', 'title': 'Secret', 'credit': 'someone'}
                           for r in stock()])
    text = B.public_manifest(splits, {name: 'd' * 64 for name in splits})
    body = yaml.safe_load(text)
    assert body['splits']['sealed']['photos'] == 60
    for row in splits['sealed']:
        assert row['id'] not in text and row['sha256'] not in text
    assert 'secret' not in text.lower().replace('sealed', '') and 'someone' not in text


def test_objects_being_built_are_not_blind():
    seen = B.seen_objects()
    assert {'met:451447', 'met:238030', 'met:16849'} <= seen
    assert B.is_seen({'id': 'met:238030:1', 'source': 'met', 'source_page': 'https://x/1'}, seen)


class Pictures:
    """Serves made-up photos by address."""
    def __init__(self, **files):
        self.files = files

    def get(self, url, params=None):
        answer = self.files[url.rsplit('/', 1)[-1]]
        if isinstance(answer, Exception):
            raise answer
        return type('Answer', (), {'content': answer})()


def picture(seed, exif_turn=False):
    pixels = random.Random(seed).randbytes(32 * 24)
    image = Image.frombytes('L', (32, 24), pixels).resize((640, 480), Image.BILINEAR).convert('RGB')
    out, exif = io.BytesIO(), Image.Exif()
    if exif_turn:  # stored lying on its side, with the note a camera writes
        image, exif[274] = image.transpose(Image.ROTATE_90), 6
    image.save(out, 'JPEG', quality=92, exif=exif)
    return out.getvalue()


def in_bank(test):
    def run():
        with tempfile.TemporaryDirectory() as tmp:
            os.environ['PHOTO_BANK_DIR'] = tmp + '/bank'
            record, B.SPENT = B.SPENT, Path(tmp) / 'spent.txt'       # never the repository's own record
            try:
                test(Path(tmp))
            finally:
                B.SPENT = record
                del os.environ['PHOTO_BANK_DIR']
    return run


def candidate(name):
    return {'id': f'commons:{name}:0', 'source': 'commons', 'source_page': f'https://x/{name}',
            'image_url': f'https://x/{name}', 'licence': 'CC0', 'credit': '', 'title': name, 'note': ''}


@in_bank
def test_seen_and_double_photos_stay_out(tmp):
    (tmp / 'seen').mkdir()
    (tmp / 'seen' / 'old.jpg').write_bytes(picture(1, exif_turn=True))
    assert 'no photos in' in refused(B.known, [str(tmp / 'nowhere')])
    assert 'run `known' in refused(B.known_hashes, B.bank_dir())
    B.known([str(tmp / 'seen')])
    for name in ('seen', 'new', 'again'):
        B.append_jsonl(B.bank_dir() / 'candidates.jsonl', candidate(name))
    B.fetch(Pictures(seen=picture(1), new=picture(2), again=picture(2)), ['commons'])
    held = {r['id']: 'file' in r for r in B.read_jsonl(B.bank_dir() / 'fetched.jsonl')}
    assert held == {'commons:seen:0': False, 'commons:new:0': True, 'commons:again:0': False}, held
    (B.bank_dir() / 'labels').mkdir()
    B.append_jsonl(B.bank_dir() / 'labels' / 'a.jsonl', {'id': 'commons:new:0', 'accept': True, 'kind': 'ring'})
    assert [r['id'] for r in B.records(B.bank_dir())] == ['commons:new:0']
    B.append_jsonl(B.bank_dir() / 'labels' / 'z.jsonl', {'id': 'commons:new:0', 'accept': False})
    assert B.records(B.bank_dir()) == [], 'a later label line wins'


@in_bank
def test_a_throttled_link_is_not_a_failure_and_is_not_asked_again(tmp):
    (B.bank_dir() / 'lists').mkdir()
    rows = [{**candidate(n), 'sha256': hashlib.sha256(n.encode()).hexdigest()} for n in ('a', 'b', 'c')]
    (B.bank_dir() / 'lists' / 'sealed.yaml').write_text(yaml.safe_dump(rows))
    web = Pictures(a=b'a', b=S.Throttled('wait'), c=b'c')
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        refused(B.verify, web)
    assert '1 good, 0 failures, 2 not checked' in out.getvalue(), out.getvalue()
    web.files |= {'a': S.SourceError('must not be asked twice'), 'b': b'b', 'c': b'changed'}
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        refused(B.verify, web)
    assert '2 good, 1 failures, 0 not checked' in out.getvalue(), out.getvalue()


def listed_bank():
    """A bank as the backup zip restores it: the lists, their digests in a public file, and nothing else."""
    bank = B.bank_dir()
    (bank / 'lists').mkdir()
    rows = [{**candidate(n), 'sha256': hashlib.sha256(n.encode()).hexdigest()} for n in ('a', 'b')]
    text = yaml.safe_dump(rows)
    (bank / 'lists' / 'sealed.yaml').write_text(text)
    manifest = bank / 'public.yaml'
    manifest.write_text(yaml.safe_dump({'splits': {'sealed': {'list_sha256': hashlib.sha256(text.encode()).hexdigest()}}}))
    return bank, rows, manifest


@in_bank
def test_a_used_photo_is_neither_checked_nor_scored(tmp):
    bank, rows, _ = listed_bank()
    B.append_jsonl(bank / 'used.jsonl', {'id': 'commons:a:0', 'sha256': rows[0]['sha256']})
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        B.verify(Pictures(a=S.SourceError('a used photo must not be asked'), b=b'b'))
    assert '1 photos listed, 1 good' in out.getvalue() and '1 used' in out.getvalue(), out.getvalue()
    assert [r['id'] for r in B.unused_rows(bank)['sealed']] == ['commons:b:0']


@in_bank
def test_a_used_line_that_matches_no_photo_stops_the_run(tmp):
    bank, _, _ = listed_bank()
    B.append_jsonl(bank / 'used.jsonl', {'id': 'commons:typo:0'})
    assert 'commons:typo:0' in refused(B.unused_rows, bank)


@in_bank
def test_lists_with_used_photos_are_not_dealt_again(tmp):
    bank, _, _ = listed_bank()
    B.append_jsonl(bank / 'used.jsonl', {'id': 'commons:a:0'})
    assert 'would re-deal' in refused(B.build)


@in_bank
def test_restore_gets_the_unused_photos_and_refuses_changed_lists_or_images(tmp):
    bank, _, manifest = listed_bank()
    B.append_jsonl(bank / 'used.jsonl', {'id': 'commons:a:0'})
    with contextlib.redirect_stdout(io.StringIO()):
        B.restore(Pictures(b=b'b'), manifest)
    assert [p.name for p in (bank / 'photos' / 'sealed').iterdir()] == ['commons_b_0.jpg']
    (bank / 'photos' / 'sealed' / 'commons_b_0.jpg').unlink()
    assert 'SHA-256' in refused(B.restore, Pictures(b=b'changed'), manifest)
    assert not list((bank / 'photos' / 'sealed').iterdir())
    (bank / 'lists' / 'sealed.yaml').write_text('[]')
    assert 'does not match' in refused(B.restore, Pictures(), manifest)


@in_bank
def test_restore_takes_nothing_from_a_list_the_public_file_does_not_name(tmp):
    bank, rows, manifest = listed_bank()
    (bank / 'lists' / 'extra.yaml').write_text(yaml.safe_dump([{**rows[0], 'id': 'commons:x:0'}]))
    assert 'extra' in refused(B.restore, Pictures(), manifest)


@in_bank
def test_restore_never_writes_outside_its_folder(tmp):
    bank, rows, manifest = listed_bank()
    text = yaml.safe_dump([{**rows[0], 'id': '../../../escaped:1:0'}])
    (bank / 'lists' / 'sealed.yaml').write_text(text)
    manifest.write_text(yaml.safe_dump({'splits': {'sealed': {'list_sha256': hashlib.sha256(text.encode()).hexdigest()}}}))
    assert 'not a photo id' in refused(B.restore, Pictures(a=b'a'), manifest)
    assert not list(tmp.rglob('*.jpg'))


@in_bank
def test_a_spent_photo_stays_spent_when_the_machine_is_lost(tmp):
    bank, rows, manifest = listed_bank()
    B.spend('commons:a:0', rows[0]['sha256'], now=1000.0)
    B.spend('commons:a:0', rows[0]['sha256'], now=9999.0)             # its hour began the first time
    text = B.SPENT.read_text()
    assert B.read_spent() == {rows[0]['sha256']: 1000}, text
    for secret in ('commons', 'https', 'x/a'):
        assert secret not in text, 'the record names nobody and links to nothing'
    (bank / 'used.jsonl').unlink()                                    # a new machine, the bank from an older backup
    assert [r['id'] for r in B.unused_rows(bank)['sealed']] == ['commons:b:0']
    with contextlib.redirect_stdout(io.StringIO()):
        B.restore(Pictures(b=b'b'), manifest)
    assert [p.name for p in (bank / 'photos' / 'sealed').iterdir()] == ['commons_b_0.jpg']


@in_bank
def test_a_spent_photo_is_not_dealt_into_a_new_bank(tmp):
    B.SPENT.write_text(f'{hashlib.sha256(b"new").hexdigest()} 1000\n')
    (B.bank_dir() / 'known.json').write_text('{}')
    B.append_jsonl(B.bank_dir() / 'candidates.jsonl', candidate('new'))
    B.append_jsonl(B.bank_dir() / 'fetched.jsonl', {'id': 'commons:new:0', 'file': 'n.jpg', 'dhash': '0' * 64,
                                                    'sha256': hashlib.sha256(b'new').hexdigest()})
    (B.bank_dir() / 'labels').mkdir()
    B.append_jsonl(B.bank_dir() / 'labels' / 'a.jsonl', {'id': 'commons:new:0', 'accept': True, 'kind': 'ring'})
    assert B.records(B.bank_dir()) == []


@in_bank
def test_a_damaged_record_stops_the_run(tmp):
    bank, _, _ = listed_bank()
    B.SPENT.write_text('not-a-hash 12\n')
    assert 'spent' in refused(B.unused_rows, bank)


@in_bank
def test_spend_by_id_writes_both_records(tmp):
    bank, rows, _ = listed_bank()
    with contextlib.redirect_stdout(io.StringIO()):
        B.main(['spend', 'commons:a:0'])
    assert rows[0]['sha256'] in B.read_spent() and 'commons:a:0' in (bank / 'used.jsonl').read_text()
    assert 'no list' in refused(B.main, ['spend', 'commons:typo:0'])


class Museum:
    def __init__(self, answers):
        self.answers = answers

    def json(self, url, params=None):
        return next(v for k, v in self.answers.items() if k in url)


def test_museum_adapters_take_open_images_only():
    met = Museum({'/search': {'objectIDs': [1, 2]},
                  '/objects/1': {'isPublicDomain': False, 'primaryImage': 'https://i/x.jpg'},
                  '/objects/2': {'isPublicDomain': True, 'primaryImage': 'https://i/a b.jpg', 'objectURL': 'https://o/2',
                                 'additionalImages': ['https://i/c.jpg', 'https://i/d.jpg']}})
    assert [(c.id, c.image_url) for c in S.met(met, 'ring', 5)] == [
        ('met:2:0', 'https://i/a%20b.jpg'), ('met:2:1', 'https://i/c.jpg')]
    cleveland = Museum({'artworks': {'data': [
        {'id': 3, 'share_license_status': 'Copyrighted', 'url': 'u', 'images': {'web': {'url': 'n'}}},
        {'id': 4, 'share_license_status': 'CC0', 'url': 'u', 'images': {'web': {'url': 'y'}}}]}})
    assert [c.id for c in S.cleveland(cleveland, 'ring', 5)] == ['cleveland:4:0']


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
