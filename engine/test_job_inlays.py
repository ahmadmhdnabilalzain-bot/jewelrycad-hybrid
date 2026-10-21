"""Self-check for job.step_inlays (#136, CB01: the eyes and nose a pavé panther loses to Tripo).

The job cuts the coloured stones and colour inlays of the photo (engine/inlays.py) on every job that reads them:
on test_inlays' synthetic dome (two green cabochon eyes planted as lumps, enamel stripes as ridges) the step must
- set both eyes (gems for the 3DM and renders) and cut the enamel cells (fill solids for the 3DM Inlays layer)
- keep the piece one valid solid, and hand the pavé a keep-out ball around every holder
- pass a design with no coloured stone or inlay through unchanged, and keep the uncut mesh when a cut breaks the solid
Run: uv run python engine/test_job_inlays.py"""
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image

import design_spec as DS
import inlays
import job
import test_inlays as T


def main():
    mesh, eyes = T.build_piece()
    rgb = T.synthetic_photo(mesh, eyes)
    with tempfile.TemporaryDirectory() as d:
        photo = Path(d) / 'photo.png'
        Image.fromarray((rgb * 255).astype(np.uint8)).save(photo)
        spec = DS.from_dict(T.SPEC)
        (out, gems, solids, keep, _), rep = job.step_inlays(mesh, spec, photo, '18k')
        assert rep['verdict'] == 'pass' and rep['solid'], rep
        assert len(gems) == 2 and solids, (len(gems), len(solids))
        assert job.solid_ok(out) and out.volume < mesh.volume, 'the holders and cells are cut into the metal'
        assert len(keep) == len(gems) + len(solids), keep
        for e in eyes:
            p, r = min(keep[:2], key=lambda k: np.linalg.norm(k[0] - e))
            assert np.linalg.norm(p - e) < 0.6 and r >= 1.5 + job.INLAY_KEEP_OUT_MM - 0.3, (p, e, r)

        plain = DS.from_dict({**T.SPEC, 'techniques': [], 'stones': []})
        (out1, gems1, _, keep1, _), rep1 = job.step_inlays(mesh, plain, photo, '18k')
        assert rep1['verdict'] == 'n/a' and out1 is mesh and not gems1 and not keep1, rep1

        real = inlays.run
        try:   # a cut that breaks the solid: the step keeps the uncut piece
            def broken(m, *a, **k):
                res, *rest = real(m, *a, **k)
                res.mesh = res.mesh.slice_plane([0, 0, 6.0], [0, 0, 1])   # open: no longer a closed solid
                return (res, *rest)
            inlays.run = broken
            (out2, gems2, _, keep2, _), rep2 = job.step_inlays(mesh, spec, photo, '18k')
        finally:
            inlays.run = real
        assert rep2['verdict'] == 'fail' and out2 is mesh and not gems2 and not keep2, rep2
    print(f"step_inlays: {len(gems)} eyes set, {len(solids)} enamel cells, solid; plain design passed through; "
          f"a broken cut keeps the uncut piece")


if __name__ == '__main__':
    main()
