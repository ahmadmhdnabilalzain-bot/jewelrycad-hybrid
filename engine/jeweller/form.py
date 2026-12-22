"""A rough 3D form bought for one picture: the clay of a sculpted part (animal, figure, petal, drapery). It is never the
piece; engine/bench/clay.py and agent/skills/sculpting.md say what is made of it.

Runs outside the agent's sandbox, because it needs the network and our key (TRIPO_API_KEY). Every picture is paid once: its
folder is <job>/forms/<digest of the picture>.*, so asking again, or a machine that stopped, costs nothing more. What was
bought is counted from these files and nowhere else. The job's own folder is the only store: the shared cache of
engine/tripo_cache.py can be a public release, and a customer's piece must never land there.
"""
from __future__ import annotations

import hashlib
import io
import shutil
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

from bench.know import ROOT

from .workshop import ToolError

DOLLARS = 0.40                         # 40 credits a form, 1,000 credits for about $10
MODEL = 'v3.1-20260211'                # the version every form of the hard set was made with
WAIT_SECONDS = 600


def _buy(picture: Path, name: str, folder: Path) -> None:
    """<folder>/<name>.glb for this picture. A run that was cut off goes on waiting for the task it had paid."""
    sys.path.insert(0, str(ROOT / 'tools'))
    import preprocess
    import tripo_generate as tripo
    try:
        header = {'Authorization': f'Bearer {tripo.api_key()}'}
        ready = tripo.preprocess_photo(name, picture, folder)          # background off, square, as the forms tested best
        preprocess.release_models()                                    # a gigabyte the builds need
        tripo.generate(tripo.pick_base(header), name, ready, MODEL, header, folder, autofix=True, cache=None,
                       limit=WAIT_SECONDS)
    except tripo.TripoTaskFailed as e:
        raise ToolError(f'this picture gave no form ({e}); another crop may, or build the part by hand') from None
    except tripo.TripoError as e:
        raise ToolError(f'no form now: {e}. The same picture again costs nothing more; or build the part by hand') from None


class Forms:
    def __init__(self, folder: Path, most: int = 3, buy=_buy):
        self.folder, self.most, self.buy = Path(folder), most, buy

    def bought(self) -> set[str]:
        """Every request that was sent, also one whose answer never came: it may have been charged."""
        return {f.name.split('.')[0] for kind in ('task', 'started') for f in self.folder.glob(f'*.{kind}.json')}

    @property
    def dollars(self) -> float:
        return DOLLARS * len(self.bought())

    def __call__(self, picture: Path, target: Path) -> str:
        """Put the form of this picture at `target`; what it was, in words."""
        try:
            with Image.open(picture) as im:
                im = ImageOps.exif_transpose(im).convert('RGBA')
        except (OSError, Image.DecompressionBombError) as e:
            raise ToolError(f'{picture.name} is not a picture that can be opened: {e}') from None
        plain = io.BytesIO()
        # drawn anew, so nothing of the camera or the place goes out with it
        Image.fromarray(np.asarray(im)).save(plain, 'PNG')
        name = hashlib.sha256(plain.getvalue()).hexdigest()[:16]
        form = self.folder / f'{name}.glb'
        if not form.exists():
            if name not in self.bought() and len(self.bought()) >= self.most:
                raise ToolError(f'all {self.most} forms of this job are bought; build the part by hand (agent/METHOD.md)')
            self.folder.mkdir(parents=True, exist_ok=True)
            sent = self.folder / f'{name}.picture.png'
            sent.write_bytes(plain.getvalue())
            self.buy(sent, name, self.folder)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(form, target)
        return f'{form.stat().st_size / 1e6:.1f} MB; {len(self.bought())} of {self.most} forms of this job bought'
