"""The photo's fine-detail reading (lettering, intaglio) for one job (audit SURFACE-12): the job step before
`fine_detail`, so a customer's piece gets the same rebuild the launch gate measures.

Where a reading comes from, in order:
  1. the job folder's cache (same photo);
  2. a recorded reading marked for the job, under spec_key (development, ledger #35): what tools/launch_gate.py uses;
  3. the job's own photo reader, when it can read fine detail: `read_detail(image, key=None) -> dict | None`.
A reading is a fine_detail.rebuild reading: a dict with a list of 'layers'.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

try:
    import fine_detail as FD
except ImportError:  # pragma: no cover
    from . import fine_detail as FD

CACHE = 'detail_reading.json'
# words in the design reading that mean the photo carries lettering or cut detail the AI mesh will have melted
WORDS = ('letter', 'engrav', 'signet', 'monogram', 'initial', 'intaglio', 'sigil', 'name')


def wanted(spec) -> bool:
    """Whether the design reading has lettering, engraving or a signet. A field a spec does not carry says nothing."""
    piece, head = spec.piece, getattr(spec, 'head', None)
    said = [piece.type, getattr(head, 'style', None), *getattr(piece, 'subtypes', ()),
            *(s for field in ('techniques', 'motifs', 'concept') for s in getattr(spec, field, ()))]
    return any(w in str(s).lower() for s in said if s for w in WORDS)


def recorded(design_id: str | None) -> dict | None:
    """The recorded reading of a design's photo when it is marked for the job ("job": true: its rebuild was judged
    better than the AI's form, CB13); else None and the piece keeps the AI's own fine detail."""
    rd = FD.recorded_reading(design_id) if design_id else None
    return rd if rd and rd.get('job') else None


def _ask(provider, photo: Path, spec_key):
    """The job's reader, asked for fine detail; None when it cannot read it. contract.OrderReader carries the live
    reader in `.live`."""
    reader = getattr(provider, 'live', provider)
    if not hasattr(reader, 'read_detail'):
        return None
    from PIL import Image
    with Image.open(photo) as image:
        return reader.read_detail(image.convert('RGB'), key=spec_key)


def step(photo, job_dir, spec_key=None, provider=None) -> tuple[dict | None, dict]:
    """The job step: (reading or None, report). photo: the job's main photo."""
    photo, cache = Path(photo), Path(job_dir) / CACHE
    sha = hashlib.sha256(photo.read_bytes()).hexdigest()
    if cache.exists():
        held = json.loads(cache.read_text())
        if held['photo_sha256'] == sha:
            return held['reading'], {'source': 'cache', 'from': held['source'], 'file': CACHE}
    rd, source = recorded(spec_key), 'recorded'
    if rd is None:
        rd, source = _ask(provider, photo, spec_key), 'reader'
    if rd is None:
        return None, {'verdict': 'warn', 'note': 'the design has lettering or engraving but this job has no fine-detail '
                                                 'reading of the photo: the AI\'s own detail is kept'}
    if not isinstance(rd, dict) or not isinstance(rd.get('layers'), list):
        raise ValueError(f'detail_reading ({source}): not a fine-detail reading (needs a list of layers): {str(rd)[:200]}')
    cache.write_text(json.dumps({'photo_sha256': sha, 'source': source, 'reading': rd}, indent=1))
    return rd, {'source': source, 'layers': [L.get('kind') for L in rd['layers']], 'file': CACHE}
