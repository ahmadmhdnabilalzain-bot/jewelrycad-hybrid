"""The never-seen photo bank (brief 12, analysis/proof_plan/12_photo_bank.md).

    uv run python tools/photo_bank.py known DIR...   # hash the photos the engine has already seen
    uv run python tools/photo_bank.py search         # queries.yaml → candidates
    uv run python tools/photo_bank.py fetch          # download, hash, drop near-duplicates
    uv run python tools/photo_bank.py sheets         # contact sheets of the photos that still need a label
    uv run python tools/photo_bank.py build          # labels → sealed set, rounds, refusals, public counts
    uv run python tools/photo_bank.py audit          # large sheets of the chosen photos, for a second reader
    uv run python tools/photo_bank.py verify         # every listed link opens and still has its hash

The bank is a sealed exam. Its queries, photos and lists live in PHOTO_BANK_DIR (default ~/photo_bank), never in
the repository: the only committed file is analysis/proof_plan/photos/manifest.yaml with counts and digests.

A label is one line of <bank>/labels/*.jsonl:
    {"id", "accept", "kind", "difficulty", "hard", "view", "background", "worn", "phone", "refusal"}
`refusal` is null for a jewelry photo, else why the engine must answer with a polite request for a better photo.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import subprocess
import sys
from collections import Counter
from pathlib import Path

import yaml
from PIL import Image, ImageDraw, ImageOps

from bench_complex import dhash, training_hashes
from photo_bank_sources import SOURCES, Candidate, Http, SourceError, Throttled, licence_allowed

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / 'analysis' / 'proof_plan' / 'photos' / 'manifest.yaml'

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


def to_hex(bits) -> str:
    return f'{int("".join("1" if b else "0" for b in bits), 2):064x}'


def distance(a: str, b: str) -> int:
    return bin(int(a, 16) ^ int(b, 16)).count('1')


def seen_objects() -> set[str]:
    """Museum objects the repository already names: a builder may have looked at them."""
    found = subprocess.run(
        ['git', 'grep', '-hIoE', r'(metmuseum\.org/art/collection/search|clevelandart\.org/art)/[0-9.]+'],
        cwd=ROOT, capture_output=True, text=True).stdout.split()
    ids = {f'{"met" if "metmuseum" in hit else "cleveland-accession"}:{hit.rsplit("/", 1)[1]}' for hit in found}
    return ids | BEING_BUILT


def is_seen(candidate: Candidate, seen: set[str]) -> bool:
    accession = f'cleveland-accession:{candidate.source_page.rsplit("/", 1)[-1]}'
    return candidate.object_id in seen or (candidate.source == 'cleveland' and accession in seen)


def known(folders: list[str]) -> None:
    hashes = {}
    for folder in folders:
        hashes |= {f'{folder}/{name}': to_hex(bits) for name, bits in training_hashes(folder).items()}
    (bank_dir() / 'known.json').write_text(json.dumps(hashes))
    print(f'{len(hashes)} known photos hashed')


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
        new = [c for c in found if c.id not in have and not is_seen(c, seen)]
        for candidate in new:
            append_jsonl(path, candidate.as_dict())
            have.add(candidate.id)
        print(f'{source} {job["query"]!r}: {len(new)} new images', flush=True)


def fetch(http: Http, sources: list[str]) -> None:
    bank = bank_dir()
    pictures = bank / 'images'
    pictures.mkdir(exist_ok=True)
    done = {row['id'] for row in read_jsonl(bank / 'fetched.jsonl')}
    known_path = bank / 'known.json'
    if not known_path.exists():
        raise SystemExit('photo_bank: run `known DIR...` first; a photo the engine has seen must not get in')
    hashes = list(json.loads(known_path.read_text()).values())
    hashes += [row['dhash'] for row in read_jsonl(bank / 'fetched.jsonl') if row.get('dhash')]
    throttled: set[str] = set()
    for row in read_jsonl(bank / 'candidates.jsonl'):
        if row['id'] in done or row['source'] not in sources or row['source'] in throttled:
            continue
        try:
            data = http.get(row['image_url']).content
            with Image.open(io.BytesIO(data)) as image:
                picture = ImageOps.exif_transpose(image).convert('RGB')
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
    """Every held photo with its source facts and its label."""
    sources = {r['id']: r for r in read_jsonl(bank / 'candidates.jsonl')}
    labels = read_labels(bank)
    out = []
    for row in read_jsonl(bank / 'fetched.jsonl'):
        label = labels.get(row['id'])
        if 'file' in row and label and label['accept']:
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


def build() -> None:
    bank = bank_dir()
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


def verify(http: Http) -> None:
    lists = bank_dir() / 'lists'
    rows = [row for path in sorted(lists.glob('*.yaml')) for row in yaml.safe_load(path.read_text())]
    if not rows:
        raise SystemExit(f'photo_bank: no lists in {lists}; run `build` first')
    bad = []
    for row in rows:
        try:
            http.get(row['source_page'])
        except SourceError as error:
            bad.append(f'{row["id"]} source page: {error}')
        try:
            if hashlib.sha256(http.get(row['image_url']).content).hexdigest() != row['sha256']:
                bad.append(f'{row["id"]} image: its SHA-256 changed')
        except SourceError as error:
            bad.append(f'{row["id"]} image: {error}')
    print('\n'.join(bad))
    print(f'{len(rows)} photos checked, {len(bad)} failures')
    if bad:
        sys.exit(1)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    commands = parser.add_subparsers(dest='command', required=True)
    commands.add_parser('known').add_argument('folders', nargs='+')
    commands.add_parser('search')
    commands.add_parser('fetch').add_argument('--sources', default=','.join(SOURCES))
    for name in ('sheets', 'build', 'audit', 'verify'):
        commands.add_parser(name)
    args = parser.parse_args()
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
    else:
        verify(Http())


if __name__ == '__main__':
    main()
