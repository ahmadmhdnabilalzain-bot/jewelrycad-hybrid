"""The photo bank keeps only reusable licences, stays polite, never lands in the repository, and splits into a sealed
set and three rounds of the stated mix.
Run: uv run python test_photo_bank.py"""
import hashlib
import os
from collections import Counter

import yaml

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
    for bad in ('CC BY-SA 4.0', 'CC BY-NC 2.0', 'CC BY-ND 4.0', 'GFDL', 'All rights reserved', ''):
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
            'kind': kind, 'difficulty': difficulty, 'refusal': refusal, 'source': 'met'}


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


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
