"""uv run python -P engine/cad/test_bangle_signoff_undeclared.py: the default hinged bangle of test_bangle_signoff with
its two castings not declared: the sign-off refuses it."""
from __future__ import annotations

import sys
import tempfile
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bench import versions  # noqa: E402
from cad.test_bangle_signoff import finished  # noqa: E402


def test_halves_not_declared_as_two_castings_are_refused():
    rep = versions.standard(replace(finished(), castings=()), tempfile.mkdtemp())
    assert not rep["castable"] and any(f.startswith("split:") for f in rep["failing"]), rep["failing"]


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
            print("ok", name, flush=True)
