"""What a run of a stage leaves for the next run of the same stage of the same design (web/ENGINE_CONTRACT.md, "Saved
work"), so that nothing is paid for twice and the credit caps count the whole design, not one run:

- the records of its paid requests, given to the app before each request is sent (tools/tripo_generate.py
  `keep_records`): what was asked for, the task ids and the credits. A result that got lost is fetched again by its id;
- `work.zip`, its work folder, at the end.

The records are the newer truth: they replace the ones inside the archive. Standard library only: `contract.py close`
runs without the engine's packages.
"""
from __future__ import annotations

import hashlib
import json
import shutil
import tempfile
import zipfile
from pathlib import Path

FOLDER = {'build': 'build', 'variations': 'variations', 'analyze': 'analyze'}  # stage -> its part of the work folder
PAID = {'build': 'tripo', 'variations': '.', 'analyze': '.'}  # the paid part of that: good for any order of the design, see below
AGENT = 'agent'  # the jeweller agent's job folder: a lost run goes on from it, for the same order only
ACCEPTED = 'accepted'  # the build's last delivered piece (handed_over.py): a change round starts from it, so it is kept
RECORDS = ('*.started.json', '*.task.json', 'ledger.json', 'credits.json')
ORDER_FILE = 'order.json'
MAX_BYTES = 1024 ** 3


class Unreadable(RuntimeError):
    """Earlier paid work exists and cannot be had: nothing may be bought before somebody has looked."""


def folder(stage: str, work: Path) -> Path:
    return work / FOLDER[stage]


def _record_files(paid: Path) -> list[Path]:
    return sorted({p for pattern in RECORDS for p in paid.rglob(pattern)}) if paid.exists() else []


def records(stage: str, work: Path) -> dict[str, str]:
    """{path in the stage's folder: text} of every paid request so far, this run's and the earlier ones'."""
    root = folder(stage, work)
    return {p.relative_to(root).as_posix(): p.read_text() for p in _record_files(root / PAID[stage])}


def archive(stage: str, work: Path, paid_only: bool, name: str = 'work.zip') -> tuple[Path | None, int]:
    """The stage's folder as <work>/<name> -> (the file, or None when there is nothing, bytes left out for its size).
    The smallest files go in first: a mesh that finds no room is fetched again by its task id."""
    root = folder(stage, work)
    parts = [root / PAID[stage], root / ACCEPTED, root / AGENT] if paid_only else [root]
    files = sorted({p for part in parts for p in part.rglob('*') if p.is_file()})
    if not files:
        return None, 0
    room, out = MAX_BYTES, work / name
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
        for p in sorted(files, key=lambda p: p.stat().st_size):
            room -= p.stat().st_size
            if room >= 0:
                z.write(p, p.relative_to(root))
    return out, max(0, -room)


def restore(stage: str, work: Path, zipped: Path | None, texts: dict[str, str]):
    """Put back what an earlier run left. The folder appears only when all of it could be read."""
    root = folder(stage, work)
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        part = Path(tmp) / 'part'
        part.mkdir()
        try:
            if zipped is not None:
                with zipfile.ZipFile(zipped) as z:
                    z.extractall(part)
            if texts:
                for old in _record_files(part / PAID[stage]):
                    old.unlink()
            for name, text in texts.items():
                if not (part / name).resolve().is_relative_to(part.resolve()):
                    raise ValueError(f'a record outside its folder: {name}')
                json.loads(text)
                (part / name).parent.mkdir(parents=True, exist_ok=True)
                (part / name).write_text(text)
        except (OSError, ValueError, zipfile.BadZipFile) as e:
            raise Unreadable(f'the saved work of an earlier run cannot be read: {e!r}') from e
        part.rename(root)


def key_of(photo: Path, **order) -> str:
    """The photo's content and everything else the work is made from, as one short name."""
    seen = json.dumps(order, sort_keys=True, default=str).encode()
    return hashlib.sha256(hashlib.sha256(photo.read_bytes()).digest() + seen).hexdigest()[:16]


def same_order(work: Path, key: str) -> bool:
    """Whether the build that was put back is one of exactly this order, so that it can go on. If not (a change round,
    another size), only what was paid for and the last delivered piece stay: engine/retry.py knows each mesh by the photo and settings it was made
    from. Notes the order for the next run."""
    root = folder('build', work)
    note = root / ORDER_FILE
    same = note.exists() and json.loads(note.read_text()) == key
    if not same and root.exists():
        for p in root.iterdir():
            if p.name not in (PAID['build'], ACCEPTED):
                shutil.rmtree(p) if p.is_dir() else p.unlink()
    root.mkdir(parents=True, exist_ok=True)
    note.write_text(json.dumps(key))
    return same
