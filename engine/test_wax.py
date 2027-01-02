"""The workshops cast from WAX (founder row 125): printed wax, or wax injected into a rubber mould. Run: python test_wax.py"""
import csv
from pathlib import Path

import manifold3d as m3d
import yaml

import export as E
import printers as P
import seats as S
import stone_policy as SP

ROOT = Path(__file__).resolve().parent.parent

# 1. no line the workshop reads says resin, and the steps say which wax
n = 0
for stone in SP.STONE_TYPES:
    for size in (1.2, 6.5):
        for colour in ('yellow', 'white'):
            r = SP.construction_rules(stone, 'round', size, 18, 'prong', gold_colour=colour)
            said = [*r['deliverables']['spec_sheet'], *r['deliverables']['factory_steps'],
                    *[str(v) for v in r['casting'].values()]]
            assert not [t for t in said if 'resin' in t.lower()], (stone, size, said)
            first = r['deliverables']['factory_steps'][0]
            assert 'wax pattern' in first and 'printed' in first and 'rubber mould' in first, first
            n += 1
assert n >= 20

# 2. every sheet has one line for each route, with figures that stand in the pool's row
rows = yaml.safe_load((ROOT / 'knowledge/decisions/casting.yaml').read_text(encoding='utf-8'))
rows = {k: v for part in ([rows] if 'shrinkage_by_route' in rows else rows.values()) if isinstance(part, dict)
        for k, v in part.items()}
notes = E.spec_notes({})
assert not [t for t in notes if 'resin' in t.lower()], notes
(printed,), (moulded,) = [t for t in notes if t.startswith('Printed wax:')], \
    [t for t in notes if t.startswith('Rubber-mould wax:')]
for line, figures, row in ((printed, ('1.5-2 %',), 'shrinkage_by_route'), (printed, ('35 C',), 'wax_printed_minimums'),
                           (moulded, ('5-7 %', '1-3 %'), 'shrinkage_by_route'),
                           (moulded, ('1.0 mm',), 'wax_injected_minimums')):
    for f in figures:
        assert f in line and f.replace(' %', '') in rows[row]['answer'], (f, row, line)
assert 'support' in printed.lower() and 'burnout' in printed.lower()
assert 'undercut' in moulded and 'split' in moulded

# 3. the default printer is a wax printer of a sourced row; with no printer named, nothing is judged by it
p = P.profile()
assert p['pattern'] == 'wax' and p['table'], p
sourced = {r['id']: r for r in csv.DictReader(open(ROOT / 'knowledge/expert/gold_production/printers.csv',
                                                   encoding='utf-8'))}
assert sourced[f"printer.table.{P.DEFAULT_PRINTER}"]['confidence'] == 'H'
assert P.pixel_check(0.01) == {'feature_mm': 0.01, 'needs_xy_um': 5.0, 'printer': None, 'xy_um': None, 'ok': True,
                               'warning': None}
assert P.profile()['max_upload_mb'] == P.profile('generic_dlp_50um')['max_upload_mb']

# 4. a piece a two-part mould cannot give up in one pull is told so; one it can is not
box = m3d.Manifold.cube((10, 10, 10), True)
ring = m3d.Manifold.cylinder(2, 10, circular_segments=96) - m3d.Manifold.cylinder(2, 8.5, circular_segments=96)
hollow = box - m3d.Manifold.sphere(3, 64)
for name, solid, told in (('box', box, False), ('plain band', ring, False), ('closed hollow', hollow, True)):
    line = E.mould_note(S.manifold_to_trimesh(solid))
    assert bool(line) == told, (name, line)
    assert not told or (line.startswith('RUBBER MOULD:') and 'printed wax' in line), line

# 5. the delivery writes it on the sheet: a band with a closed channel in its wall
import json
import tempfile

channel = ring - m3d.Manifold.revolve(m3d.CrossSection.circle(.3, 32).translate((9.25, 0)), 96).translate((0, 0, 1))
for solid, told in ((channel, True), (ring, False)):
    with tempfile.TemporaryDirectory() as job:
        out = E.deliver(job, S.manifold_to_trimesh(solid), meta={'design': 'wax', 'style': 'band'})
        said = json.loads(Path(out['manifest']).read_text())['spec_notes']
        assert any(t.startswith('RUBBER MOULD:') for t in said) == told, (told, said)
        pdf = Path(out['pdf']).read_bytes()
        assert pdf.count(b'/Type /Page\n') + pdf.count(b'/Type /Page ') == 1, 'the sheet is one page'

# 6. walls under 0.8 mm: one remark for the caster with the three thinnest places, never a refusal (ruled)
import castability as C


def fins(*widths):
    """A solid base with one upright fin per width, along Y, 6 mm apart in X."""
    base = m3d.Manifold.cube((6.0 * len(widths), 6, 3), False)
    for i, t in enumerate(widths):
        base += m3d.Manifold.cube((t, 6, 2.5), False).translate((6 * i + 2, 0, 2.99))
    return S.manifold_to_trimesh(base)


def looked(mesh):
    return C.analyse(mesh.triangles, kind='other', karat=18, scale=1.0)[0]


rep = looked(fins(.7, .4, 1.0, .55))
line, = C.caster_lines(rep)
assert line.startswith('walls under 0.8 mm') and 'caster' in line and 'not a refusal' in line, line
assert [line.index(f'{w:.2f} mm at (') for w in (.4, .55, .7)] == sorted(line.index(f'{w:.2f} mm at (') for w in (.4, .55, .7))
assert '1.00 mm' not in line and len(rep['checks']['thickness']['caster_walls']['thinnest']) == 3, line
for w, x in ((.7, 2), (.4, 8), (.55, 20)):      # each place is on its own fin
    at = dict((round(mm, 2), at) for mm, at in rep['checks']['thickness']['caster_walls']['thinnest'])[w]
    assert x - .1 <= at[0] <= x + w + .1 and at[2] > 3, (w, at)
assert not [r for r in rep['checks']['thickness']['reasons'] if 'caster' in r or '0.8 mm' in r], rep
five = C.caster_lines(looked(fins(.3, .4, .5, .6, .7)))[0]
assert 'and 2 more places' in five and '0.60 mm' not in five, five
assert C.caster_lines(looked(fins(1.0, 1.2))) == []

# 7. the wall pass stays within memory on a finely meshed piece: at 50,000 samples a batch this tube took 5.9 GB, and
#    bench/part_library/test_rope.py over 13 (killed). In a process of its own, so the peak is this reading's
import subprocess
import sys

PEAK = """
import resource, warnings
warnings.filterwarnings('ignore')
import manifold3d as m3d, castability as C, seats as S
tube = m3d.Manifold.cylinder(8, 8, 8, 96) - m3d.Manifold.cylinder(8, 7.4, 7.4, 96)
rep = C.analyse(S.manifold_to_trimesh(tube.refine_to_length(.08)).triangles, kind='other', karat=18, scale=1.0)[0]
print(rep['checks']['thickness']['caster_walls']['places'], resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2 ** 20)
"""
got = subprocess.run([sys.executable, '-P', '-c', PEAK], capture_output=True, text=True, check=True).stdout.split()
assert got[-2] == '1' and float(got[-1]) < 3, f'places {got[-2]}, peak {float(got[-1]):.1f} GB'

print('test_wax: OK')
