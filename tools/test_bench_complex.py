"""Self-check for tools/bench_complex.py and the benchmark data in analysis/bench_complex/ (offline, no credits).

- candidates: ≥ 12, every required category covered, every page an https URL
- selection: ids exist, at most MAX_GENERATIONS, every category covered
- budget cap: never more than 12 generations / 480 credits, whatever --budget says
- page parsing: og:image, JSON-LD and image_src on a synthetic page
- dhash: a resized copy is a near-duplicate, a different image is not
- readings: one per selected photo, sculpted vs engineered split present; the DesignSpec validates against the
  design vocabulary when engine/design_spec.py is available (PR #30)
- judgments: recorded scores parse with engine/judge.py and give a verdict
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'engine'))
import bench_complex as B  # noqa: E402

REQUIRED = {'ring_figurative', 'ring_floral_pave', 'ring_openwork', 'ring_signet', 'pendant', 'earrings', 'bracelet'}

cands = B.candidates()
assert len(cands) >= 12, len(cands)
assert REQUIRED <= {c['category'] for c in cands.values()}, 'a required category has no candidate'
for c in cands.values():
    assert c['category'] in B.NOMINAL_MM, c
    assert c['why_hard'] and c['brand_style'] and c['pages'], c['id']
    assert all(p.startswith('https://') for p in c['pages']), c['id']

sel = B.selection()
assert len(sel) == len(set(sel)) and set(sel) <= set(cands), 'selection ids must be unique candidates'
if (B.BENCH / 'selection.json').exists():
    assert len(sel) >= 12, 'the benchmark needs at least 12 photos'
    assert REQUIRED <= {cands[i]['category'] for i in sel}, 'selection misses a category'
    gen = B.generation_order()
    assert len(gen) <= B.MAX_GENERATIONS and len(set(gen)) == len(gen) and set(gen) <= set(sel), gen

# budget cap
assert B.budget_check(12, 480) == (True, 480, '')
assert not B.budget_check(13, 10_000)[0]
assert not B.budget_check(5, 480, already_generated=8)[0]
assert not B.budget_check(3, 80)[0]

# budget across runs: each task's own credits_consumed, else the nominal 40
import tempfile
with tempfile.TemporaryDirectory() as d:
    d = Path(d)
    (d / 'CB01.task.json').write_text(json.dumps({'task_id': 'x', 'credits_consumed': 40.0}))
    (d / 'CB02.task.json').write_text(json.dumps({'task_id': 'y'}))  # paid, still polling
    assert B.task_cost(d / 'CB01.task.json') == 40.0 and B.task_cost(d / 'CB02.task.json') is None
    assert B.spent_so_far(d) == 80
    (d / 'CB03.started.json').write_text('{}')  # sent, no answer: maybe charged
    assert B.spent_so_far(d) == 120

# page parsing
page = '''<html><head><meta property="og:image" content="/media/ring-front.jpg?w=1200&amp;h=1200">
<meta name="twitter:image" content="https://cdn.example.com/ring-tw.jpg"><link rel="image_src" href="https://x.y/logo.png">
<script type="application/ld+json">{"@type":"Product","image":["https://cdn.example.com/ring-ld.jpg"],
 "offers":{"image":{"url":"https://cdn.example.com/ring-offer.jpg"}}}</script></head></html>'''
imgs = B.page_images(page, 'https://shop.example.com/p/1')
assert imgs[0] == 'https://shop.example.com/media/ring-front.jpg?w=1200&h=1200', imgs
assert 'https://cdn.example.com/ring-ld.jpg' in imgs and 'https://cdn.example.com/ring-offer.jpg' in imgs, imgs
assert not any('logo' in u for u in imgs)

# dhash near-duplicate detection
a = Image.new('RGB', (600, 600), 'white')
ImageDraw.Draw(a).ellipse((100, 150, 500, 450), outline='black', width=40)
b = Image.new('RGB', (600, 600), 'white')
ImageDraw.Draw(b).rectangle((50, 50, 300, 550), fill='black')
ha, hb = B.dhash(a), B.dhash(a.resize((420, 420)).convert('L'))
assert np.count_nonzero(ha != hb) <= 20
assert np.count_nonzero(ha != B.dhash(b)) > 40

# readings (the designer reading per photo)
rp = B.BENCH / 'readings.json'
if rp.exists():
    readings = B.load_json('readings.json')['readings']
    try:
        import design_spec as D  # PR #30; validated when merged
    except ImportError:
        D = None
    assert set(readings) <= set(cands), 'every reading belongs to a candidate'
    for cid in sorted(set(sel) | set(readings)):  # the selected photos, and the gate's extra designs (#181)
        r = readings[cid]
        assert isinstance(r['sculpted'], list) and r['engineered'] and r['difficulties'], cid  # sculpted may be empty: pure ornament designs
        spec = r['design_spec']
        assert spec['piece']['category'] in ('ring', 'pendant', 'earring', 'bracelet', 'necklace'), cid
        if D is not None:
            errs = D.validate(D.from_dict(spec))
            assert not errs, (cid, errs)

# recorded judgments
jp = B.BENCH / 'judgments.json'
if jp.exists():
    import judge as J
    rec = J.RecordedVisionProvider(str(jp))
    for cid in rec.data:
        # '<id>+<region>[+…]': the form an escalation's regions step delivered (verify.judgment_key, #136/#146)
        assert cid.split('+')[0] in cands and all(r in ('surface_pave', 'lattice', 'shank', 'findings', 'envelope')
                                                  for r in cid.split('+')[1:]), cid
        assert J.rubric_verdict(rec.judge([], None, key=cid)) in (J.MATCH, J.PARTIAL, J.DIFFERENT)

print(f'bench_complex OK: {len(cands)} candidates, {len(sel)} selected')
