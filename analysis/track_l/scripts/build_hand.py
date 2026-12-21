"""Build a hand-written reading (analysis/track_l/intents/*_hand.json) through the engine's pendant CAD path:
cad.intent.design_intent(spec, overrides) → cad.plan.build → to_mesh, then the job's own castability and quality
steps. usage: build_hand.py HAND.json OUT_DIR"""
import json, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / 'engine')]
import job
import understand as U
from cad import intent as I, plan

src, out = Path(sys.argv[1]), Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)
h = json.loads(src.read_text())
spec = U.parse_spec(h['spec'])
t0 = time.time()
it = I.design_intent(spec, None, karat=18, overrides=h.get('overrides'))
d = json.loads(it.to_json())
(out / 'intent.json').write_text(json.dumps(d, indent=1))
(mesh, gems, rows), build = job.step_cad_build(d, '18k', [])
mesh.export(out / 'ours.stl')
kind = spec.piece.category
cast, cast_rec = job.step_castability(mesh, kind)
q, q_rec = job.step_quality(mesh, gems, '18k', {'cad_mesh': mesh, 'expected_stones': len(d.get('stones') or [])},
                            cast, kind)
rep = {'source': src.name, 'seconds': round(time.time() - t0, 1), 'build': build,
       'castability': {'verdict': cast.get('verdict'), 'checks': {k: v.get('verdict') for k, v in cast['checks'].items()},
                       'reasons': cast.get('reasons')},
       'quality': q_rec}
(out / 'report.json').write_text(json.dumps(rep, indent=1, default=str))
print(json.dumps({'build': {k: build[k] for k in ('watertight', 'bodies', 'expected_bodies', 'volume_mm3', 'verdict')},
                  'castability': rep['castability']['verdict'], 'quality': q_rec['verdict'],
                  'quality_failing': q_rec.get('failing'), 'seconds': rep['seconds']}, indent=1, default=str))
