"""The likeness verdict of a customer's job: fresh readers of agent/JUDGE.md's card over the delivered renders at the
largest size a reader sees (RJ-03). The rule is bench.judging's, as for every piece of the workshop."""
from __future__ import annotations

from pathlib import Path

from jeweller import judge as reader
from jeweller import model


class CardJudge:
    name = 'agent/JUDGE.md card'
    reads_card = True

    def __init__(self, talk: model.Model | None = None):
        self.talk = talk or model.Model()

    def read(self, renders, photo) -> dict:
        """jeweller.judge.judge's answer. Raises its ToolError when a reader gives none."""
        bare = 'the metal alone with the stones left out on purpose, so no stone is missing from it, '
        pictures = {f'render {i} of the delivered piece, {bare if "metal_only" in Path(r).parts else ""}'
                    f'at the largest size a reader sees (there are no matt pictures)': r for i, r in enumerate(renders, 1)}
        return reader.judge(self.talk, photo, pictures, {})
