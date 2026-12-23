"""The never-seen photo bank (brief 12, analysis/proof_plan/12_photo_bank.md).

    uv run python tools/photo_bank.py known DIR...   # hash the photos the engine has already seen
    uv run python tools/photo_bank.py search         # queries.yaml → candidates
    uv run python tools/photo_bank.py fetch          # download, hash, drop near-duplicates
    uv run python tools/photo_bank.py sheets         # contact sheets of the photos that still need a label
    uv run python tools/photo_bank.py build          # labels → sealed set, rounds, refusals, public counts
    uv run python tools/photo_bank.py audit          # large sheets of the chosen photos, for a second reader
    uv run python tools/photo_bank.py verify         # every listed link opens and still has its hash
    uv run python tools/photo_bank.py restore        # lists from the backup zip → check digests, download the photos
    uv run python tools/photo_bank.py scorable SPLIT # the records of one split that may still count in the proof
    uv run python tools/photo_bank.py spend ID...    # these photos were shown to someone who builds

The bank is a sealed exam. Its queries, photos and lists live in PHOTO_BANK_DIR (default ~/photo_bank), never in
the repository: what is committed is analysis/proof_plan/photos/manifest.yaml with counts and digests, and spent.txt.

A label is one line of <bank>/labels/*.jsonl:
    {"id", "accept", "kind", "difficulty", "hard", "view", "background", "worn", "phone", "refusal"}
`refusal` is null for a jewelry photo, else why the engine must answer with a polite request for a better photo.

A photo that was shown to anyone who builds is spent (`spend`; tools/proof_score.py `start` does it for the sealed
split): one line {"id"} in <bank>/used.jsonl and one line "<sha256 of the photo> <unix time it was first shown>" in
analysis/proof_plan/photos/spent.txt, which is committed, so that a lost machine does not make the photo new again. The
line names nobody and links to nothing. A spent photo no longer counts: `verify`, `restore` and `scorable` leave its
object out, and no bank deals it again.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path

import yaml
from PIL import Image, ImageDraw, ImageOps

from bench_complex import dhash
from photo_bank_sources import PICTURES, SOURCES, Http, SourceError, Throttled, licence_allowed

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / 'analysis' / 'proof_plan' / 'photos' / 'manifest.yaml'
SPENT = MANIFEST.with_name('spent.txt')

KINDS = ('ring', 'bracelet', 'bangle', 'necklace', 'pendant', 'earrings')
DIFFICULTIES = ('very_complex', 'complex', 'simple')
SPLITS = ('sealed', 'sealed', 'round1', 'round2', 'round3')  # the order photos are dealt in: 2 sealed to 1 a round
PER_KIND = 25                 # 10 sealed and 5 in each of 3 rounds
MIN_VERY_PER_KIND = 15        # coordinator 2026-12-22: at least 60 % sculptural or luxury work
MAX_SIMPLE_PER_KIND = 2       # and at most 10 % plain
REFUSALS = 15
REFUSAL_REASONS = ('no jewelry', 'too blurred', 'drawing', 'watch', 'pile of pieces')  # brief 12, point 5
NEAR_DUPLICATE_BITS = 40      # of 256, the rule of tools/bench_complex.py
BEING_BUILT = frozenset({'met:451447', 'met:450957', 'met:446732', 'met:238030'})  # coordinator: not blind
PICTURE_PX = 1280
PHOTO_ID = re.compile(r'[a-z]+:[A-Za-z0-9]+:[0-9]+')  # <source>:<object>:<image number>


def bank_dir() -> Path:
    bank = Path(os.environ.get('PHOTO_BANK_DIR', Path.home() / 'photo_bank')).resolve()
    if bank == ROOT or ROOT in bank.parents:
        raise SystemExit(f'photo_bank: PHOTO_BANK_DIR {bank} is inside the repository; the bank is never committed')
    bank.mkdir(parents=True, exist_ok=True)
    return bank


def read_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def append_jsonl(path: Path, row: dict) -> None:
    with path.open('a') as out:
        out.write(json.dumps(row) + '\n')


def read_spent() -> dict[str, int]:
    """{sha256 of a spent photo: when it was first shown}. A line that is neither a comment nor one of these stops the
    run: a damaged record would let a shown photo count as new."""
    out: dict[str, int] = {}
    for n, line in enumerate(SPENT.read_text(encoding='utf-8').splitlines() if SPENT.exists() else [], 1):
        if not line.strip() or line.startswith('#'):
            continue
        found = re.fullmatch(r'([0-9a-f]{64}) ([0-9]+)', line.strip())
        if not found:
            raise SystemExit(f'photo_bank: {SPENT} line {n} is not "<sha256> <unix time>"')
        out.setdefault(found[1], int(found[2]))
    return out


def spend(photo_id: str, sha256: str, now: float | None = None) -> None:
    """The photo was shown to someone who builds. Written to the bank and to the committed record."""
    append_jsonl(bank_dir() / 'used.jsonl', {'id': photo_id})
    if sha256 not in read_spent():
        with SPENT.open('a', encoding='utf-8') as out:
            out.write(f'{sha256} {int(time.time() if now is None else now)}\n')


def spend_listed(ids: list[str]) -> None:
    listed = {row['id']: row['sha256'] for rows in read_lists(bank_dir()).values() for row in rows}
    unknown = [i for i in ids if i not in listed]
    if unknown:
        raise SystemExit(f'photo_bank: no list names: {", ".join(unknown)}')
    for photo_id in ids:
        spend(photo_id, listed[photo_id])
    print(f'{len(ids)} spent; commit {SPENT} and push it')


def to_hex(bits) -> str:
    return f'{int("".join("1" if b else "0" for b in bits), 2):064x}'


def distance(a: str, b: str) -> int:
    return bin(int(a, 16) ^ int(b, 16)).count('1')


def seen_objects() -> set[str]:
    """Museum objects the repository already names, as a page address or as 'met 123456': a builder may have looked
    at them."""
    patterns = r'(metmuseum\.org/art/collection/search/|clevelandart\.org/art/|\bmet[ _:#-]*(object )?)[0-9][0-9.]{3,}'
    run = subprocess.run(['git', 'grep', '-hIioE', patterns], cwd=ROOT, capture_output=True, text=True)
    if run.returncode not in (0, 1):  # 1: nothing found
        raise SystemExit(f'photo_bank: cannot list the museum objects the repository names: {run.stderr.strip()}')
    ids = set(BEING_BUILT)
    for hit in run.stdout.splitlines():
        number = re.search(r'[0-9][0-9.]*$', hit).group().rstrip('.')
        if 'clevelandart' in hit.lower():
            ids.add(f'cleveland-accession:{number}')  # accession numbers carry dots: 1928.234
        else:
            ids.add(f'met:{number.split(".")[0]}')  # 'met 238030.3' is object 238030
    return ids


def is_seen(row: dict, seen: set[str]) -> bool:
    accession = f'cleveland-accession:{row["source_page"].rsplit("/", 1)[-1]}'
    return row['id'].rsplit(':', 1)[0] in seen or (row['source'] == 'cleveland' and accession in seen)


def picture_of(source) -> Image.Image:
    """A photo as a person sees it: turned as its camera says. Known and new photos must be read the same way."""
    with Image.open(source) as image:
        return ImageOps.exif_transpose(image).convert('RGB')


def known(folders: list[str]) -> None:
    hashes = {}
    for folder in folders:
        found = [p for p in sorted(Path(folder).rglob('*'))
                 if p.suffix.lower() in PICTURES and not p.name.startswith('._')]  # '._': macOS zip leftovers
        if not found:
            raise SystemExit(f'photo_bank: known: no photos in {folder}')
        for path in found:
            try:
                hashes[str(path)] = to_hex(dhash(picture_of(path)))
            except OSError as error:
                raise SystemExit(f'photo_bank: known: cannot read {path}: {error}') from error
    (bank_dir() / 'known.json').write_text(json.dumps(hashes))
    print(f'{len(hashes)} known photos hashed')


def known_hashes(bank: Path) -> list[str]:
    path = bank / 'known.json'
    if not path.exists():
        raise SystemExit('photo_bank: run `known DIR...` first; a photo the engine has seen must not get in')
    return list(json.loads(path.read_text()).values())


def search(http: Http) -> None:
    """queries.yaml: a list of {source, query, limit, skip?}. A throttled source is left for a later run."""
    bank = bank_dir()
    path = bank / 'candidates.jsonl'
    have = {row['id'] for row in read_jsonl(path)}
    seen = seen_objects()
    throttled: set[str] = set()
    for job in yaml.safe_load((bank / 'queries.yaml').read_text()):
        source = job['source']
        if source in throttled:
            continue
        try:
            found = SOURCES[source](http, job['query'], job['limit'], job.get('skip', 0))
        except Throttled as error:
            throttled.add(source)
            print(f'THROTTLED {source}: {error}', flush=True)
            continue
        except SourceError as error:
            print(f'FAILED {source} {job["query"]!r}: {error}', flush=True)
            continue
        new = [c for c in found if c.id not in have and not is_seen(c.as_dict(), seen)]
        for candidate in new:
            append_jsonl(path, candidate.as_dict())
            have.add(candidate.id)
        print(f'{source} {job["query"]!r}: {len(new)} new images', flush=True)


def fetch(http: Http, sources: list[str]) -> None:
    bank = bank_dir()
    pictures = bank / 'images'
    pictures.mkdir(exist_ok=True)
    done = {row['id'] for row in read_jsonl(bank / 'fetched.jsonl')}
    hashes = known_hashes(bank)
    hashes += [row['dhash'] for row in read_jsonl(bank / 'fetched.jsonl') if row.get('dhash')]
    throttled: set[str] = set()
    for row in read_jsonl(bank / 'candidates.jsonl'):
        if row['id'] in done or row['source'] not in sources or row['source'] in throttled:
            continue
        try:
            data = http.get(row['image_url']).content
            picture = picture_of(io.BytesIO(data))
        except Throttled as error:
            throttled.add(row['source'])
            print(f'THROTTLED {row["source"]}: {error}', flush=True)
            continue
        except (SourceError, OSError) as error:
            print(f'FAILED {row["id"]}: {error}', flush=True)
            continue
        bits = to_hex(dhash(picture))
        if any(distance(bits, other) <= NEAR_DUPLICATE_BITS for other in hashes):
            append_jsonl(bank / 'fetched.jsonl', {'id': row['id'], 'duplicate': True})
            continue
        hashes.append(bits)
        picture.thumbnail((PICTURE_PX, PICTURE_PX))
        name = row['id'].replace(':', '_') + '.jpg'
        picture.save(pictures / name, quality=88)
        append_jsonl(bank / 'fetched.jsonl',
                     {'id': row['id'], 'file': name, 'sha256': hashlib.sha256(data).hexdigest(), 'dhash': bits})
    print(f'{sum("file" in r for r in read_jsonl(bank / "fetched.jsonl"))} photos held')


def read_labels(bank: Path) -> dict[str, dict]:
    """Later files and lines win, so a correction is one more line."""
    return {row['id']: row for path in sorted((bank / 'labels').glob('*.jsonl')) for row in read_jsonl(path)}


def draw_sheet(bank: Path, group: list[dict], captions: list[str], path: Path, columns: int, cell: int) -> None:
    """The photos of `group` on one picture, cell [n] left to right; beside it the ids in the same order."""
    sheet = Image.new('RGB', (columns * cell, -(-len(group) // columns) * cell), 'white')
    draw = ImageDraw.Draw(sheet)
    for n, (row, caption) in enumerate(zip(group, captions)):
        x, y = n % columns * cell, n // columns * cell
        with Image.open(bank / 'images' / row['file']) as image:
            picture = ImageOps.contain(image.convert('RGB'), (cell - 8, cell - 30))
        sheet.paste(picture, (x + 4, y + 26))
        draw.text((x + 6, y + 6), f'[{n}] {caption}', fill='black')
    sheet.save(path, quality=85)
    path.with_suffix('.json').write_text(json.dumps([r['id'] for r in group]))


def sheets() -> None:
    bank = bank_dir()
    out = bank / 'sheets'
    out.mkdir(exist_ok=True)
    labelled = read_labels(bank)
    listed = {i for path in out.glob('*.json') for i in json.loads(path.read_text())}
    waiting = [r for r in read_jsonl(bank / 'fetched.jsonl')
               if 'file' in r and r['id'] not in labelled and r['id'] not in listed]
    titles = {r['id']: r['title'] for r in read_jsonl(bank / 'candidates.jsonl')}
    start = len(list(out.glob('*.json')))
    groups = [waiting[n:n + 12] for n in range(0, len(waiting), 12)]
    for number, group in enumerate(groups, start):
        draw_sheet(bank, group, [titles[r['id']][:60] for r in group], out / f'sheet{number:03d}.jpg', 4, 480)
    print(f'{len(waiting)} photos on {len(groups)} new sheets in {out}')


def audit() -> None:
    """Large sheets of the chosen photos for a second reader, by kind then title so that twins sit together. A photo
    already on an audit sheet is not listed again, so run it after each `build` until it finds none."""
    bank = bank_dir()
    files = {r['id']: r['file'] for r in read_jsonl(bank / 'fetched.jsonl') if 'file' in r}
    chosen = [row | {'file': files[row['id']], 'split': path.stem} for path in sorted((bank / 'lists').glob('*.yaml'))
              for row in yaml.safe_load(path.read_text())]
    out = bank / 'audit'
    out.mkdir(exist_ok=True)
    listed = {i for path in out.glob('*.json') for i in json.loads(path.read_text())}
    chosen = [r for r in chosen if r['id'] not in listed]
    chosen.sort(key=lambda r: (str(r.get('kind')), r['title'], r['id']))
    groups = [chosen[n:n + 6] for n in range(0, len(chosen), 6)]
    for number, group in enumerate(groups, len(list(out.glob('*.json')))):
        captions = [f'{r.get("kind") or r["refusal"]} | {r.get("difficulty") or ""} | {r["title"][:50]}' for r in group]
        draw_sheet(bank, group, captions, out / f'audit{number:02d}.jpg', 3, 640)
    print(f'{len(chosen)} chosen photos on {len(groups)} sheets in {out}')


def records(bank: Path) -> list[dict]:
    """Every held photo with its source facts and its label. Checked again here, because the repository and the
    known photos grow after a photo was fetched."""
    sources = {r['id']: r for r in read_jsonl(bank / 'candidates.jsonl')}
    labels = read_labels(bank)
    seen, hashes, spent = seen_objects(), known_hashes(bank), read_spent()
    out = []
    for row in read_jsonl(bank / 'fetched.jsonl'):
        label = labels.get(row['id'])
        if 'file' not in row or not label or not label['accept'] or is_seen(sources[row['id']], seen):
            continue
        if row['sha256'] in spent:
            continue
        if any(distance(row['dhash'], other) <= NEAR_DUPLICATE_BITS for other in hashes):
            continue
        out.append({**sources[row['id']], **{k: v for k, v in label.items() if k not in ('id', 'accept')},
                    'sha256': row['sha256']})
    return out


def check_record(record: dict) -> None:
    if not licence_allowed(record['licence']):
        raise SystemExit(f'photo_bank: {record["id"]}: licence {record["licence"]!r} does not allow reuse')
    if record.get('refusal') not in (None, *REFUSAL_REASONS):
        raise SystemExit(f'photo_bank: {record["id"]}: refusal {record["refusal"]!r} is not one of {REFUSAL_REASONS}')
    if record.get('refusal') is None and (record['kind'] not in KINDS or record['difficulty'] not in DIFFICULTIES):
        raise SystemExit(f'photo_bank: {record["id"]}: kind {record["kind"]!r} / difficulty '
                         f'{record["difficulty"]!r} is not one of {KINDS} / {DIFFICULTIES}')
    if record.get('refusal') is None and not record.get('hard'):
        raise SystemExit(f'photo_bank: {record["id"]}: the label does not say what makes it hard')


def one_per_object(rows: list[dict]) -> list[dict]:
    """Two views of one object in two splits would show a builder the exam. Keeps the first by hash."""
    chosen: dict[str, dict] = {}
    for row in sorted(rows, key=lambda r: r['sha256']):
        chosen.setdefault(row['id'].rsplit(':', 1)[0], row)
    return list(chosen.values())


def pick_kind(rows: list[dict], kind: str) -> list[dict]:
    """PER_KIND photos of one kind: very complex first up to its floor, at most MAX_SIMPLE_PER_KIND plain,
    phone-like photos before studio ones, ties by hash."""
    def order(row: dict) -> tuple:
        return (not row.get('phone'), row['sha256'])
    by = {d: sorted((r for r in rows if r['difficulty'] == d), key=order) for d in DIFFICULTIES}
    very = by['very_complex']
    if len(very) < MIN_VERY_PER_KIND:
        raise SystemExit(f'photo_bank: {kind}: {len(very)} very complex photos, {MIN_VERY_PER_KIND} needed')
    chosen = very[:MIN_VERY_PER_KIND] + by['simple'][:MAX_SIMPLE_PER_KIND]
    rest = sorted(very[MIN_VERY_PER_KIND:] + by['complex'], key=order)
    chosen += rest[:PER_KIND - len(chosen)]
    if len(chosen) < PER_KIND:
        raise SystemExit(f'photo_bank: {kind}: {len(chosen)} usable photos, {PER_KIND} needed')
    return chosen


def deal(chosen: list[dict], start: int) -> dict[str, list[dict]]:
    """Sorted by difficulty, then hash, and dealt in the order of SPLITS from `start`: every split gets the same
    mix, and a different `start` for each kind keeps the few plain photos from landing in one split."""
    out: dict[str, list[dict]] = {name: [] for name in dict.fromkeys(SPLITS)}
    for n, row in enumerate(sorted(chosen, key=lambda r: (DIFFICULTIES.index(r['difficulty']), r['sha256']))):
        out[SPLITS[(n + start) % len(SPLITS)]].append(row)
    return out


def pick_refusals(rows: list[dict]) -> list[dict]:
    """REFUSALS photos, taking the reasons in turn so that every reason is in; ties by hash."""
    by = {reason: sorted((r for r in rows if r['refusal'] == reason), key=lambda r: r['sha256'])
          for reason in REFUSAL_REASONS}
    missing = [reason for reason, found in by.items() if not found]
    if missing:
        raise SystemExit(f'photo_bank: no refusal photo for: {", ".join(missing)}')
    turns = [found[n] for n in range(max(map(len, by.values()))) for found in by.values() if n < len(found)]
    if len(turns) < REFUSALS:
        raise SystemExit(f'photo_bank: {len(turns)} refusal photos, {REFUSALS} needed')
    return turns[:REFUSALS]


def split_bank(rows: list[dict]) -> dict[str, list[dict]]:
    for row in rows:
        check_record(row)
    rows = one_per_object(rows)
    jewelry = [r for r in rows if r.get('refusal') is None]
    out: dict[str, list[dict]] = {name: [] for name in dict.fromkeys(SPLITS)}
    for start, kind in enumerate(KINDS):
        for name, part in deal(pick_kind([r for r in jewelry if r['kind'] == kind], kind), start).items():
            out[name] += part
    out['refusals'] = pick_refusals([r for r in rows if r.get('refusal')])
    return out


def counts(rows: list[dict]) -> dict:
    def tally(key: str) -> dict:
        return dict(sorted(Counter(str(r.get(key)) for r in rows).items()))
    fields = ('refusal',) if rows and rows[0].get('refusal') else (
        'kind', 'difficulty', 'view', 'background', 'worn', 'phone')
    return {'photos': len(rows)} | {f: tally(f) for f in fields} | {
        'source': tally('source'), 'licence': tally('licence')}


def public_manifest(splits: dict[str, list[dict]], digests: dict[str, str]) -> str:
    body = {
        'schema_version': 1,
        'what': 'Sealed exam of never-seen photos (brief 12). The lists and the photos are not in this repository.',
        'licence_rule': 'CC0, public domain or CC BY with the credit kept; no share-alike, non-commercial or '
                        'no-derivatives. Links and SHA-256 only, never the image files. No photo that shows a face.',
        'split_rule': 'per kind, sorted by difficulty then SHA-256, dealt sealed, sealed, round1, round2, round3, starting one place later for each kind; '
                      'one photo per museum object; near-duplicate = dHash distance <= '
                      f'{NEAR_DUPLICATE_BITS} of 256 bits',
        'splits': {name: {'list_sha256': digests[name], **counts(rows)} for name, rows in splits.items()},
    }
    return '# Written by `tools/photo_bank.py build`: do not edit by hand.\n' + yaml.safe_dump(body, sort_keys=False)


def object_of(row: dict) -> str:
    return row['id'].rsplit(':', 1)[0]


def read_lists(bank: Path) -> dict[str, list[dict]]:
    lists = {p.stem: yaml.safe_load(p.read_text()) for p in sorted((bank / 'lists').glob('*.yaml'))}
    if not any(lists.values()):
        raise SystemExit(f'photo_bank: no lists in {bank / "lists"}; run `build` or unzip the backup first')
    return lists


def unused_rows(bank: Path) -> dict[str, list[dict]]:
    """Every split without the objects named in used.jsonl or spent in the committed record. A used line that matches nothing stops the run: a typo
    there would let a shown photo count in the proof."""
    lists = read_lists(bank)
    used = read_jsonl(bank / 'used.jsonl')
    listed = {object_of(row) for rows in lists.values() for row in rows}
    unknown = sorted(row['id'] for row in used if object_of(row) not in listed)
    if unknown:
        raise SystemExit(f'photo_bank: used.jsonl names photos that are in no list: {", ".join(unknown)}')
    spent = read_spent()
    out = {object_of(row) for row in used}
    out |= {object_of(row) for rows in lists.values() for row in rows if row['sha256'] in spent}
    return {name: [row for row in rows if object_of(row) not in out] for name, rows in lists.items()}


def build() -> None:
    bank = bank_dir()
    if read_jsonl(bank / 'used.jsonl'):
        raise SystemExit('photo_bank: used.jsonl has photos: `build` would re-deal the lists, the sealed set too')
    splits = split_bank(records(bank))
    lists = bank / 'lists'
    lists.mkdir(exist_ok=True)
    digests = {}
    for name, rows in splits.items():
        text = yaml.safe_dump(rows, sort_keys=False, allow_unicode=True)
        (lists / f'{name}.yaml').write_text(text)
        digests[name] = hashlib.sha256(text.encode()).hexdigest()
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST.write_text(public_manifest(splits, digests))
    print(f'lists in {lists}; counts and digests in {MANIFEST.relative_to(ROOT)}')


def page_to_check(row: dict) -> str:
    """The Met's website answers 429 to automated visits, so for its objects the API record stands for the page."""
    if row['source'] == 'met':
        number = row['id'].split(':')[1]
        return f'https://collectionapi.metmuseum.org/public/collection/v1/objects/{number}'
    return row['source_page']


def check_links(http: Http, row: dict) -> list[str]:
    """What is wrong with one listed photo. Raises Throttled: that is not the photo's fault."""
    bad = []
    try:
        http.get(page_to_check(row))
        if hashlib.sha256(http.get(row['image_url']).content).hexdigest() != row['sha256']:
            bad.append(f'{row["id"]}: the image changed (SHA-256)')
    except Throttled:
        raise
    except SourceError as error:
        bad.append(f'{row["id"]}: {error}')
    return bad


def verify(http: Http) -> None:
    """A photo that passed is noted in verified.jsonl, so a run stopped by a throttle is finished by the next."""
    bank = bank_dir()
    unused = unused_rows(bank)
    rows = [row for split in unused.values() for row in split]
    used = sum(map(len, read_lists(bank).values())) - len(rows)
    passed = {(r['id'], r['sha256']) for r in read_jsonl(bank / 'verified.jsonl')}
    bad, waiting, throttled = [], 0, set()
    for row in rows:
        if (row['id'], row['sha256']) in passed:
            continue
        if row['source'] in throttled:
            waiting += 1
            continue
        try:
            found = check_links(http, row)
        except Throttled as error:
            throttled.add(row['source'])
            waiting += 1
            print(f'THROTTLED {row["source"]}: {error}', flush=True)
            continue
        bad += found
        if not found:
            append_jsonl(bank / 'verified.jsonl', {'id': row['id'], 'sha256': row['sha256']})
    print('\n'.join(bad))
    print(f'{len(rows)} photos listed, {len(rows) - len(bad) - waiting} good, {len(bad)} failures, '
          f'{waiting} not checked yet, {used} used and left out')
    if bad or waiting:
        sys.exit(1)


def restore(http: Http, manifest: Path = MANIFEST) -> None:
    """The lists alone rebuild the bank: each must be the one the public file names, and each photo must still have
    its hash. Photos already there are kept, so a run stopped by a throttle is finished by the next."""
    bank = bank_dir()
    public = yaml.safe_load(manifest.read_text())['splits']
    extra = sorted(p.stem for p in (bank / 'lists').glob('*.yaml') if p.stem not in public)
    if extra:  # no digest vouches for it
        raise SystemExit(f'photo_bank: lists/ holds splits that {manifest} does not name: {", ".join(extra)}')
    for name, split in public.items():
        path = bank / 'lists' / f'{name}.yaml'
        if not path.exists() or hashlib.sha256(path.read_bytes()).hexdigest() != split['list_sha256']:
            raise SystemExit(f'photo_bank: {path} is missing or does not match the digest in {manifest}')
    bad, count = [], 0
    for name, rows in unused_rows(bank).items():
        folder = bank / 'photos' / name
        folder.mkdir(parents=True, exist_ok=True)
        for row in rows:
            if not PHOTO_ID.fullmatch(row['id']):  # it becomes a file name
                raise SystemExit(f'photo_bank: {name}: {row["id"]!r} is not a photo id')
            path = folder / (row['id'].replace(':', '_') + '.jpg')
            if not path.exists() or hashlib.sha256(path.read_bytes()).hexdigest() != row['sha256']:
                try:
                    data = http.get(row['image_url']).content
                except SourceError as error:
                    bad.append(f'{row["id"]}: {error}')
                    continue
                if hashlib.sha256(data).hexdigest() != row['sha256']:
                    bad.append(f'{row["id"]}: the image changed (SHA-256)')
                    continue
                path.write_bytes(data)
            count += 1
    print(f'{count} photos in {bank / "photos"}, {len(bad)} missing')
    if bad:
        raise SystemExit('\n'.join(['photo_bank: restore is not complete:', *bad]))


def scorable(split: str) -> None:
    rows = unused_rows(bank_dir())
    if split not in rows:
        raise SystemExit(f'photo_bank: no split {split!r}; there are {", ".join(rows)}')
    for row in rows[split]:
        print(json.dumps(row, default=str))


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    commands = parser.add_subparsers(dest='command', required=True)
    commands.add_parser('known').add_argument('folders', nargs='+')
    commands.add_parser('search')
    commands.add_parser('fetch').add_argument('--sources', default=','.join(SOURCES))
    for name in ('sheets', 'build', 'audit', 'verify', 'restore'):
        commands.add_parser(name)
    commands.add_parser('scorable').add_argument('split')
    commands.add_parser('spend').add_argument('ids', nargs='+')
    args = parser.parse_args(argv)
    if args.command == 'known':
        known(args.folders)
    elif args.command == 'search':
        search(Http())
    elif args.command == 'fetch':
        fetch(Http(), args.sources.split(','))
    elif args.command == 'sheets':
        sheets()
    elif args.command == 'build':
        build()
    elif args.command == 'audit':
        audit()
    elif args.command == 'restore':
        restore(Http())
    elif args.command == 'spend':
        spend_listed(args.ids)
    elif args.command == 'scorable':
        scorable(args.split)
    else:
        verify(Http())


if __name__ == '__main__':
    main()
