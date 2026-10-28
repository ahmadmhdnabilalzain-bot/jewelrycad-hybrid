"""Cog entry of the jewelrycad-render model: one bundle (render/remote.py make_bundle) in, [timing.json, renders.zip]
out. All the work is render_bundle.py's (tested and run locally without Cog); Cog reads this signature at build time,
so it imports cog unconditionally and annotates with cog's own names.
"""
import tempfile

from cog import BaseRunner, Input, Path

import render_bundle


class Runner(BaseRunner):
    def setup(self) -> None:
        render_bundle.setup()

    def run(self, bundle: Path = Input(description="bundle zip from render/remote.py make_bundle")) -> list[Path]:
        z, tj = render_bundle.run(bundle, tempfile.mkdtemp(prefix="jc_render_"))
        return [Path(tj), Path(z)]
