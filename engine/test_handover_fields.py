"""Run from engine/: PYTHONPATH=. uv run --no-sync python test_handover_fields.py"""
import tempfile
from dataclasses import MISSING, fields
from pathlib import Path

import numpy as np
from PIL import Image

from bench.piece import Piece
from cad.bracelets import model
from jeweller import handover

# every field of a Piece and of its assembly set to something that is not its default
BUILD = '''
import numpy as np, trimesh, manifold3d as m3d
import export, seats
from bench import camera, checklist, trace, words
from bench.piece import Piece
from cad.bracelets import model
from final_check import ReadStones

def build(photo, light=False):
    box = m3d.Manifold.cube((4, 4, 2), True)
    metal = seats.manifold_to_trimesh(box)
    gem = export.Stone('round', (1.0,), (0, 0, 1), (0, 0, 1), 'pave')
    linked = model.Piece('bangle', [('body', box)], 60.0, 60.0, hardware=[('pin', box.translate((9, 0, 0)))],
                         links=[('body', 'pin')], joints=[('body', 'pin', (1., 2., 3.))],
                         bought=[{'item': 'pin', 'qty': 1}], notes=['solder'], heads={'claw'})
    return Piece(metal, [gem], checklist.Order('ring', inner_diameter_mm=17.0, design='x'),
                 camera.facing((100, 100), .1, (50, 50)), [ReadStones('accent', 'round', 1, 1.0)],
                 findings=(('f', metal),), assembly=linked, fills=(('onyx', metal),), plated=(('rhodium', metal),),
                 poses=(np.eye(4),), as_set=metal.copy(), remarks=('set the stone',), built=(('a', 1),),
                 element_metal=(('a', metal),), words=(words.Words('AB', 'engraved', .3, trace.Flat(1.0)),), shut_mm=2.0)
'''


def test_every_field_of_a_piece_crosses_or_is_named_as_staying():
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        (d / 'build.py').write_text(BUILD)
        Image.new('RGBA', (100, 100)).save(d / 'blank.png')
        handover.pack(d / 'build.py', d / 'blank.png', d)
        piece = handover.unpack(d, (100, 100))
    for prefix, kind, got in (('', Piece, piece), ('assembly.', model.Piece, piece.assembly)):
        for f in fields(kind):
            name = prefix + f.name
            if name in handover.STAYS_BEHIND:
                continue
            value = getattr(got, f.name)
            default = f.default if f.default is not MISSING else f.default_factory() if f.default_factory is not MISSING else MISSING
            empty = default is not MISSING and not isinstance(value, np.ndarray) and value == default
            assert not empty, (f'{name} did not cross: set it in this test and pack it in jeweller/handover.py, '
                               'or name it in STAYS_BEHIND with the reason')


def test_a_font_or_chart_from_outside_is_refused():
    for bad in ({'font': '../../etc/passwd'}, {'chart': ['Shell', 1.0]}, {'mode': 'glued'}, {'height': float('nan')}):
        row = {'text': 'AB', 'mode': 'engraved', 'height': .3, 'chart': ['Flat', 1.0], 'at': [0, 0], 'font': 'naskh',
               'mirror': False} | bad
        try:
            handover._words([row])
        except ValueError as e:
            assert 'words' in str(e), e
        else:
            raise AssertionError(bad)


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('ok', name)
