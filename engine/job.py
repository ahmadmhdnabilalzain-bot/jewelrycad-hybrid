"""Phase 3: the end-to-end customer job. One photo + the main size + the customer's choices → a factory package.
Rings (Phase 3) and, since #208, pendants, necklaces, earrings and bracelets (Phase 4: steps 6-9 differ, below).

usage (library):
    job_dir = run_job('photo.png', 7, karat=18, weight_version='recommended', stone_type='cz', job_dir='jobs/x')
usage (CLI, what .github/workflows/job.yml runs):
    uv run python engine/job.py photo.png --us 7 --karat 18 --weight recommended --stone cz --out jobs/x \
        [--glb a.glb --glb b.glb] [--spec-key H1]

job_dir gets the metal STL, the 3DM, the spec sheet PDF, the renders, and `job_report.json` with every step's
{step, status, verdict, seconds, module, report}:
    status   ok | skipped | failed | stub   (stub = a clearly marked adapter while the real module is not merged)
    verdict  pass | warn | fail | n/a       (the step's own judgement of its result)

Steps (PLAN.md §2), each calling the module that owns it; nothing here re-implements another module:
     0 photo_gate    photo_gate.check_many            photo QUALITY, the only allowed decline (ledger #50) (PR #65)
     1 preprocess    preprocess.preprocess            background, floor and shadow removal   (PR #31)
     2 understand    understand.understand            photo → DesignSpec                    (PR #30)
     2b one_copy     preprocess.preprocess(copies=)   several views / a pair → ONE copy to image-to-3D (#228)
     3 recommend     recommend.recommend              every hidden dimension, stone sizes    (PR #30)
     4 stone_options stone_policy.options_for / construction_rules  for the chosen stone type (main)
     5 image_to_3d   tools/tripo_generate.py (V3, international region first), or reused GLBs; with several
                     candidates the one whose silhouettes best match the photo wins (judge.silhouette_match)
     6 repair        repair.repair (Tripo floor sheets on)                                  (PR #25)
     7 canonicalise  pipeline.canonicalise; scaled so the AI finger hole is the ordered ID   (PR #39 / #18)
     7b symmetry     symmetry.symmetrize: mirror-average the left/right halves when the photo reads `mirror` and
                     the AI mesh has the same motifs on both sides (#129)
     8 shank         shank.resize_ring to the exact ordered ID, head rigid                  (PR #18)
     9 seat_detect   seat_detect.detect: the stones on the AI mesh (melted pavé fields, domes), measured; then
                     recommend(seat_mm=…) and the stone rules again with the measured widths      (#113)
    10 seats         seats.seat_only at the head apex with the stone type's construction rules (main / PR #42);
                     detected pavé fields → complex_seats (surface_pave seats, beads, skin, open back) (#67)
    11 lighten       lighten.versions for the chosen weight version; weight.exact grams     (PR #41)
    11b castfix      castfix.fix: shank pad, widened necks (thickness/flow FAIL only)       (#135)
    12 castability   castability.analyse                                                    (PR #36)
    13 render        render.render_job (Blender Cycles, Phase 3b): render_01.png … hero first, karat gold; a STUB
                     (judge.render_mesh views) where Blender isn't installed
    14 export        export.deliver: metal STL + 3DM + spec sheet                           (main)
    15 judge         judge.silhouette_match of the delivered metal vs the photo (automatic signal)

Non-ring pieces (#208, engine/nonring.py) replace steps 6-9: cast_part (the cast part out of the whole-photo AI mesh
at real size: one earring of the pair, the bought chain or ear wire stripped, a bracelet loop scaled to the ordered
length) → repair → trim (to the part's hull) → symmetry → findings (pendant.make_pendant, earring.make_earring with
the pair, a bracelet's bought chain and clasp; tennis/line bracelets: bracelet.line_bracelet) → seats. No bore, no
shank; the size is optional ({'length_mm': L} or {'wrist_mm': W} for bracelets; a ring size is ignored).

A photo that fails the gate ends the job with status `declined` and `requests`: what to upload next, in plain
language. That is the only decline; nothing later declines for design complexity. When several photos are given,
the job goes ahead if any one passes: the best passing photo is the main input and the others are recorded as
extra views for the Tripo multi-view route.

Modules that are not merged yet are looked up at call time. A missing module makes its step `skipped` (or a
marked `stub`), the mesh passes through, and the job's status becomes `partial`, never `ok`.
"""
from __future__ import annotations

import contextlib
import hashlib
import importlib
import json
import math
import os
import shutil
import sys
import time
import traceback
from pathlib import Path

import numpy as np
import trimesh

ENGINE = Path(__file__).resolve().parent
ROOT = ENGINE.parent
sys.path.insert(0, str(ENGINE))
sys.path.insert(0, str(ROOT / 'tools'))
import tripo_settings  # noqa: E402

KARATS = (18, 21, 22, 14)
WEIGHT_VERSIONS = ('recommended', 'lightest')
NOMINAL_MM = 22.0       # a Tripo GLB is unitless (~1 across): scaled to this before repair, then to the ordered ID
SCALE_RANGE = (0.25, 4.0)  # canonicalise: bore → ordered ID scale; outside it the bore was missed
# A figurative head's top above the finger, x ID: the designer files reach 0.25-0.41 for figures and 0.72 for the
# mermaid's 10 mm centre in claws (analysis/pairs, GROUP_figurative §C). An AI figure standing far above that sits
# on a bore Tripo invented (a top-view photo shows no finger hole; the gate's CB04 lions: 1.46 x ID, 48 g), so the
# figure is scaled down to FIGURE_RISE_MAX and the shank resize brings the bore back to the order (#135).
FIGURE_RISE_MAX = 0.8
FIGURE_GOAL_MIN_MM = 11.0  # the scaled bore stays inside shank.RING_ID_RANGE (10-30) for the resize to find it
# ...unless the photo itself shows the finger hole and sizes the figure against it (#275: CB05's David Webb tiger, a
# view along the finger, stands 1.13 x ID in the photo and 1.03 on Tripo's bore; shrinking it would break the photo).
# The photo's bore: the largest enclosed background hole, round (a view within ~45 deg of the finger axis), filled
# like an ellipse and at least PHOTO_BORE_MIN of the piece's extent (smaller holes are openwork, CB02's gap 0.22 round)
PHOTO_BORE_ROUND, PHOTO_BORE_FILL, PHOTO_BORE_MIN = 0.7, 0.8, 0.3
TRIPO_CREDITS = tripo_settings.credits()      # one detailed-geometry generation
GOLD_COLOURS = ('yellow', 'rose', 'white')
NON_RING_SIZE_KEYS = ('length_mm', 'wrist_mm')  # bracelets: the ordered length or the wrist; pendants, earrings: none


def module(name):
    """engine/<name>.py (or tools/<name>.py), or None while it isn't merged. Errors inside a module still raise."""
    try:
        return importlib.import_module(name)
    except ModuleNotFoundError as e:
        if e.name == name:
            return None
        raise


class Skip(Exception):
    """The step cannot run (a missing module or nothing to do): the data passes through unchanged."""


class Stub(Exception):
    """The step ran a marked adapter stub instead of its module; carries (result, report)."""

    def __init__(self, result, report):
        super().__init__(report.get('stub', 'stub'))
        self.result, self.report = result, report


def _jsonable(o):
    if isinstance(o, np.ndarray):
        return o.tolist() if o.size <= 64 else f'<array {o.shape}>'
    if isinstance(o, (np.floating, np.integer, np.bool_)):
        return o.item()
    if isinstance(o, Path):
        return str(o)
    if hasattr(o, 'to_dict'):
        return o.to_dict()
    return repr(o)


def mesh_faces(result):
    """Face count of a step's mesh result (a trimesh or a manifold3d Manifold, or a tuple led by one), else None."""
    if isinstance(result, tuple) and result:
        result = result[0]
    if hasattr(result, 'faces') and hasattr(result, 'vertices'):
        return int(len(result.faces))
    if hasattr(result, 'num_tri'):
        return int(result.num_tri())
    return None


class Steps:
    """Runs the steps and records {step, status, verdict, seconds, module, report} for each."""

    def __init__(self, on_change=None, clock=None):
        self.records = []
        self.on_change = on_change or (lambda: None)
        self.clock = clock  # deadline.StepClock: no step begins once the job's time is over

    def run(self, name, fn, *args, required=True, module_name=None):
        """fn(*args) → (result, report dict). required: a failure stops the job; otherwise it is recorded and
        the job continues with None (the caller keeps its input)."""
        t = time.time()
        print(f'[job] {name} ...', file=sys.stderr, flush=True)
        rec = {'step': name, 'module': module_name}
        result = None
        try:
            with self.clock.step(name) if self.clock else contextlib.nullcontext():
                result, rep = fn(*args)
            rec.update(status='ok', verdict=_verdict_of(rep), report=rep)
        except Skip as e:
            rec.update(status='skipped', verdict='n/a', report=str(e))
        except Stub as e:
            result = e.result
            rec.update(status='stub', verdict=_verdict_of(e.report), report=e.report)
        except Exception as e:
            rec.update(status='failed', verdict='fail', report=f'{type(e).__name__}: {e}',
                       traceback=traceback.format_exc(limit=6))
            rec['seconds'] = round(time.time() - t, 2)
            self.records.append(rec)
            self.on_change()
            if required:
                raise
            return None
        rec['seconds'] = round(time.time() - t, 2)
        release_memory()
        faces = mesh_faces(result)
        if faces is not None:  # every step's face count: a deliverable is never reduced unseen (ledger #57, #280)
            rec['faces'] = faces
        self.records.append(rec)
        self.on_change()
        print(f"[job] {name}: {rec['status']} / {rec['verdict']} in {rec['seconds']} s"
              + (f', {faces} faces' if faces is not None else ''), file=sys.stderr, flush=True)
        return result


def release_memory():
    """Hand the memory a step freed back to the OS before the next one (complex_seats._release does the same inside
    its rebuilds). glibc keeps the arenas of a step's big temporaries, so the job's footprint kept growing: H1 with
    the finish step (2.07 M faces) was killed at 13.9 GB in lighten, which needs ~4 GB on its own (#312)."""
    import ctypes
    import gc
    gc.collect()
    try:
        ctypes.CDLL('libc.so.6').malloc_trim(0)
    except OSError:  # not glibc
        pass


def last_report(steps, name):
    """The report of the last run of step `name` ({} when it did not run or reported no dict)."""
    rep = next((r.get('report') for r in reversed(steps.records) if r['step'] == name), None)
    return rep if isinstance(rep, dict) else {}


def pictured(steps, mesh):
    """The piece as it is worn, for the pictures, the comparison and the quality checks: a locket is cast with its lid
    laid clear of its case (cad_build's shut_mm) and shown shut. Every other piece is shown as cast."""
    dz = last_report(steps, 'cad_build').get('shut_mm')
    return module('cad.locket').shut(mesh, dz) if dz else mesh


def _verdict_of(rep):
    """A step's own verdict; no verdict is a pass, a word this list does not know ('skip') is a warning, not a pass."""
    if not isinstance(rep, dict) or rep.get('verdict') is None:
        return 'pass'
    return rep['verdict'] if rep['verdict'] in ('pass', 'warn', 'fail', 'n/a') else 'warn'


def _need(name, pr):
    m = module(name)
    if m is None:
        raise Skip(f'skipped: module not merged (engine/{name}.py, {pr})')
    return m


def karat_key(karat) -> str:
    k = int(str(karat).lower().rstrip('k'))
    if k not in KARATS:
        raise ValueError(f'karat {karat!r}: the product is gold 18k, 21k, 22k (rarely 14k)')
    return f'{k}k'


def metal_key(karat: str, colour: str):
    """export.METALS key for the karat and gold colour: (key, note). White gold is the palladium alloy (nickel-free,
    sold worldwide); a colour the karat isn't made in falls back to yellow, and the note says so."""
    E = module('export')
    keys = list(getattr(E, 'METALS', None) or getattr(E, 'DENSITY', {}))
    want = f'gold_{karat}_{colour}'
    for k in (want, want + '_pd', want + '_ni'):
        if k in keys:
            return k, None
    yellow = f'gold_{karat}_yellow'
    return yellow, f'{karat} {colour} gold is not a standard alloy here: quoted as {karat} yellow'


def target_id_mm(size) -> float | None:
    """US number or {'us'|'eu'|'uk'|'id_mm': v} → inner diameter mm (shank.ring_size_to_id when merged).
    None for a non-ring order: no size, or only a bracelet length / wrist."""
    if size is None or (isinstance(size, dict) and set(size) <= set(NON_RING_SIZE_KEYS)):
        return None
    spec = size if isinstance(size, dict) else {'us': size}
    shank = module('shank')
    if shank is not None:
        return float(shank.ring_size_to_id(**spec))
    if 'id_mm' in spec:
        return float(spec['id_mm'])
    if 'us' in spec:
        return 11.63 + 0.8128 * float(spec['us'])  # the US formula every designer file agrees with
    if 'eu' in spec:
        return float(spec['eu']) / math.pi
    raise ValueError(f'UK sizes need engine/shank.py: {spec}')


# ---------------------------------------------------------------- 1-4: photo → spec → dimensions → stones

def step_photo_gate(photos, views):
    """Photo quality, the only allowed reason to decline (ledger #50). → (MultiGate, report)."""
    G = module('photo_gate')
    if G is None:
        raise Skip('engine/photo_gate.py (PR #65) not merged: photos not gated')
    g = G.check_many(photos, views)
    return g, {**g.to_json(), 'verdict': 'pass' if g.ok else 'fail'}


def step_preprocess(photo, job_dir, pre=None):
    """pre: the photo gate's own preprocessing of this photo (one mask per photo), else preprocess runs here."""
    out = job_dir / 'input' / 'preprocessed.png'
    out.parent.mkdir(parents=True, exist_ok=True)
    if pre is not None:
        pre.image.save(out)
        return (out, pre.mask), {**pre.info, 'file': 'input/preprocessed.png', 'from': 'photo_gate'}
    P = module('preprocess')
    if P is None:  # STUB until PR #31 merges: the photo goes on as it is, and the mask is "not background-white"
        from PIL import Image, ImageOps
        im = ImageOps.exif_transpose(Image.open(photo)).convert('RGB')
        im.save(out)
        a = np.asarray(im, float) / 255
        mask = a.min(2) < 0.92
        raise Stub((out, mask), {'stub': 'STUB: engine/preprocess.py (PR #31) not merged; photo used unchanged',
                                 'verdict': 'warn', 'mask_fraction': round(float(mask.mean()), 4)})
    r = P.preprocess(photo)
    r.image.save(out)
    return (out, r.mask), {**r.info, 'file': 'input/preprocessed.png'}


def n_copies(spec) -> int:
    """How many copies of the piece the photo shows (DesignSpec view.copies; 1 when the reading has no view)."""
    return int(getattr(getattr(spec, 'view', None), 'copies', 1) or 1)


def step_one_copy(photo, job_dir, spec):
    """The photo shows several copies of the piece (several views, a pair: spec.view.copies >= 2): image-to-3D and
    the judge get ONE copy (preprocess one_copy), so Tripo builds one piece, not the copies fused (#228)."""
    copies = n_copies(spec)
    r = _need('preprocess', 'PR #31').preprocess(photo, copies=copies)
    if not r.info['copies'].get('kept_xyxy'):  # the whole photo goes on, as before
        return None, {**r.info, 'verdict': 'n/a', 'note': f'the {copies} copies touch in the photo (one component); '
                                                           'the mesh side splits them (parts.split_copies)'}
    out = job_dir / 'input' / 'one_copy.png'
    r.image.save(out)
    return (out, r.mask), {**r.info, 'file': 'input/one_copy.png'}


def step_understand(photo, spec_key, provider):
    U = _need('understand', 'PR #30')
    if provider is None and spec_key is None:
        provider = U.AnthropicProvider()  # launch-time reader; needs ANTHROPIC_API_KEY
    spec = U.understand(photo, key=spec_key, provider=provider)
    return spec, {'provider': getattr(provider, 'name', 'recorded'), 'key': spec_key, 'piece': spec.piece.type,
                  'stones': [{'role': g.role, 'shape': g.shape, 'count': g.count, 'setting': g.setting}
                             for g in spec.stones], 'spec': spec.to_dict()}


def step_reading_check(spec, photo, extra_views, spec_key, provider, multiview_views):
    """Hold the reading to understand.READ_CONFIDENCE_MIN before any Tripo spend (#337): a low-confidence reading
    is read again with the extra views, then a multiview reading. → (accepted spec or None, report); None
    escalates the job (reason 'reading'), never a photo request: the photo gate already passed the photo."""
    U = _need('understand', 'PR #30')
    if provider is None and spec_key is not None:
        provider = U.RecordedProvider()
    return U.check_reading(spec, provider, key=spec_key, photo=photo, extra_views=extra_views,
                           multiview=multiview_views)


def step_recommend(spec, ring_size, karat):
    R = _need('recommend', 'PR #30')
    size = ring_size if isinstance(ring_size, dict) else {} if ring_size is None else {'us_size': ring_size}
    size = {{'us': 'us_size', 'eu': 'eu_size'}.get(k, k): v for k, v in size.items()}
    if spec.piece.category != 'ring':  # a ring size in a non-ring order (the gate's one order) is not a size
        size = {k: v for k, v in size.items() if k in NON_RING_SIZE_KEYS}
    rec = R.recommend(spec, karat=int(karat.rstrip('k')), **size)
    return rec, {'piece': rec.piece, 'id_mm': float(rec.size['id_mm']) if rec.size.get('id_mm') else None,
                 'shank': rec.shank_kwargs(), 'settings': rec.settings(), 'warnings': rec.warnings}


def policy_input(spec, rec, karat):
    """DesignSpec + Recommendation → the stone_policy.options_for input."""
    stones = []
    for g, s in zip(spec.stones, rec.stones):
        stones.append({'role': g.role, 'cut': g.shape if g.shape != 'mixed' else 'round',
                       'size_mm': float(s['size']['width']), 'count': int(g.count), 'setting': g.setting,
                       'colour': g.colour, 'prong_count': g.prongs})
    return {'category': spec.piece.category, 'karat': int(karat.rstrip('k')), 'stones': stones}


def step_stone_options(spec, rec, karat, stone_type):
    S = _need('stone_policy', 'main')
    if spec is None or rec is None:
        raise Skip('skipped: no DesignSpec / recommendation to choose stones for')
    pin = policy_input(spec, rec, karat)
    if not pin['stones']:
        raise Skip('skipped: no stones in the design')
    opts = S.options_for(pin)
    offered = [o['stone_type'] for o in opts]
    if stone_type not in offered:
        raise ValueError(f'stone type {stone_type!r} is not offered for this design; options: {offered}')
    rules = [S.construction_rules(stone_type, s['cut'], s['size_mm'], pin['karat'], s['setting'],
                                  stone_colour=s['colour'])
             for s in pin['stones']]
    chosen = next(o for o in opts if o['stone_type'] == stone_type)
    return ({'input': pin, 'rules': rules, 'option': chosen},
            {'offered': offered, 'chosen': stone_type, 'cast_in_place': chosen['cast_in_place'],
             'changes': chosen['changes'], 'per_stone': chosen['per_stone']})


# ---------------------------------------------------------------- 5: image-to-3D

def tripo_generate(image_path, out_dir, budget=TRIPO_CREDITS):
    """One Tripo V3 image-to-model task with tools/tripo_generate.py (international region first). The balance
    is probed first and the task is refused when it is below one generation. Returns (glb_path, report)."""
    T = module('tripo_generate')
    if T is None:
        raise RuntimeError('tools/tripo_generate.py missing')
    hdr = {'Authorization': f'Bearer {T.api_key()}'}
    base = T.pick_base(hdr)
    before = T.balance(base, hdr)
    need = getattr(T, 'CREDITS_PER_RUN', TRIPO_CREDITS)
    if before < need or need > budget:
        raise RuntimeError(f'Tripo budget: balance {before}, one generation needs {need}, job budget {budget}')
    out_dir.mkdir(parents=True, exist_ok=True)
    T.generate(base, 'tripo', Path(image_path), tripo_settings.MODEL, hdr, out_dir)
    after = T.balance(base, hdr)
    return out_dir / 'tripo.glb', {'region': base, 'balance_before': before, 'balance_after': after,
                                   'credits': round(before - after, 1)}


def load_glb(path):
    """Tripo GLB (unitless) → trimesh at the nominal size (repair.load_mesh/scale_to when merged)."""
    repair = module('repair')
    if repair is not None:
        return repair.scale_to(repair.load_mesh(path, units='none'), NOMINAL_MM)
    m = trimesh.load(path, force='mesh', process=False)
    m.apply_scale(NOMINAL_MM / float(m.extents.max()))
    return m


def step_image_to_3d(glbs, preprocessed, mask, job_dir, generate, budget):
    """Reuse the given GLB candidates, or generate one from the preprocessed photo. With several candidates the
    one whose silhouettes best match the photo's object mask wins (PLAN §2 step 3)."""
    rep = {}
    if not glbs:
        if generate is None:
            raise RuntimeError('no GLB given and Tripo generation is disabled')
        g, rep['tripo'] = generate(preprocessed, job_dir / 'tripo', budget)
        glbs = [g]
    J = module('judge')
    cands = []
    for g in glbs:
        m = load_glb(g)
        sil = J.silhouette_match(m, mask) if (J is not None and mask is not None and len(glbs) > 1) else None
        cands.append({'glb': str(g), 'faces': len(m.faces), 'silhouette': sil, '_mesh': m})
    best = max(cands, key=lambda c: c['silhouette']['iou'] if c['silhouette'] else 0)
    rep['candidates'] = [{k: v for k, v in c.items() if k != '_mesh'} for c in cands]
    rep['chosen'] = best['glb']
    rep['reused'] = 'tripo' not in rep
    return best['_mesh'], rep


# ---------------------------------------------------------------- 6-9: repair, frame, shank, seats

def step_repair(mesh, floor):
    R = _need('repair', 'PR #25')
    out, rep = R.repair(mesh, floor=floor)
    rep = {k: v for k, v in rep.items() if k not in ('floor_sheets',)} | {'floor_sheets': len(rep.get('floor_sheets', []))}
    cut = [t for t in rep.get('floor_trim', []) if t['trimmed']]  # metal cut off as a photo floor is always reported
    rep['verdict'] = 'fail' if not rep.get('watertight') else 'warn' if cut else 'pass'
    return out, rep


def hidden_shank(mesh, spec, photo, mask=None):
    """A ring whose AI mesh has no finger hole at all: Tripo made only what a top or front photo shows (a signet
    face over an open scoop, the launch gate's CB08). hidden_sides.complete puts the family's convention shank
    under the face, from the photo-matched pose, and marks it inferred (issue #75). Returns (mesh, report), or
    None when it does not apply (not a ring, an open shank, no completion that keeps the photo's outline)."""
    H, PM, J = module('hidden_sides'), module('photo_map'), module('judge')
    if spec is None or spec.piece.category != 'ring' or None in (H, PM, J):
        return None
    rgb, alpha = J.load_rgb(str(photo))
    pose = PM.fit_pose(mesh, rgb, alpha, mask=mask)
    out, rep = H.complete(mesh, pose, spec.to_dict())
    rep.pop('_hole', None)
    if not rep.get('changed') or not any('shank' in i.get('rule', '') for i in rep['inferred']):
        return None
    return out, rep


def figure_rise(mesh, id_mm):
    """A canonical ring's top above its finger hole (bore at the origin, head +Z), as a multiple of the ID."""
    return (float(np.asarray(mesh.vertices)[:, 2].max()) - id_mm / 2) / id_mm


def photo_figure_rise(mask):
    """The piece's top above the finger hole the photo shows, x that hole's ID (along the head direction: from the
    hole's centre to the mean of the pixels beyond the band), or None when the photo does not show a usable finger hole (a top view: CB04)."""
    from scipy import ndimage
    m = np.asarray(mask, bool) if mask is not None else None
    if m is None or m.ndim != 2 or not m.any():
        return None
    lab, n = ndimage.label(~m)
    border = np.unique(np.r_[lab[0], lab[-1], lab[:, 0], lab[:, -1]])
    size = np.bincount(lab.ravel(), minlength=n + 1)
    size[0], size[border] = 0, 0  # label 0 is the object itself
    if n == 0 or size.max() == 0:
        return None
    yy, xx = np.nonzero(lab == size.argmax())
    h, w = np.ptp(yy) + 1, np.ptp(xx) + 1
    ys, xs = np.nonzero(m)
    bore = max(h, w)
    if (min(h, w) / bore < PHOTO_BORE_ROUND or len(yy) / (np.pi / 4 * h * w) < PHOTO_BORE_FILL
            or bore < PHOTO_BORE_MIN * max(np.ptp(ys), np.ptp(xs))):
        return None
    q = np.stack([ys - (yy.max() + yy.min()) / 2, xs - (xx.max() + xx.min()) / 2], 1)
    far = q[np.hypot(*q.T) > 0.75 * bore]  # past the band: the head; its mean direction is the head direction
    u = far.mean(0) if len(far) else q[np.hypot(*q.T).argmax()]
    return float(((q @ (u / np.linalg.norm(u))).max() - bore / 2) / bore)


def figure_resizable(spec):
    """A figurative ring head on a shank that step_shank resizes head-rigid, so the figure can be scaled apart from
    its bore: shank.resize_shank (open, bypass, split... styles) or, on a closed shank, resize_ring's rigid head
    (closed_figure_goal checks the head is not ornament all around, #275). A figure that is the shank keeps its liner."""
    S, sh = module('shank'), getattr(spec, 'shank', None)
    head = getattr(spec, 'head', None)
    return (spec.piece.category == 'ring' and head is not None and head.style == 'head.figurative'
            and sh is not None and sh.style != 'shank.figure' and S is not None)


def closed_figure_goal(mesh, target_id, rise_max=FIGURE_RISE_MAX, bore_min=FIGURE_GOAL_MIN_MM, ai_bore=None):
    """The bore to scale a canonical closed-shank figure ring to, so that once shank.resize_ring brings the bore to
    target_id with the head rigid, the figure stands at rise_max x ID (#275). resize_ring lifts a wide head by more
    than the bore grows (its underside must clear the new finger circle: CB05's tiger, 75 deg a side, 4.4 mm for
    1.9 mm), so the plain rise_max / rise ratio would leave it at 0.94; the lift is solved in, by bisection.
    ai_bore: the canonical mesh's bore (unitless AI scale, outside shank.RING_ID_RANGE: CB05 9.9), searched +-20 %.
    Returns (bore_mm or None, report); None when resize_ring would bend the whole ring (head > ALL_AROUND_DEG)."""
    S = module('shank')
    try:
        hole = S.find_finger_hole(mesh, id_range=(0.8 * ai_bore, 1.2 * ai_bore) if ai_bore else S.RING_ID_RANGE)
    except ValueError:
        return None, {'skipped': 'no finger hole'}
    left, right, _, h = S.detect_head(mesh, hole)
    rep = {'head_deg': [round(left, 1), round(right, 1)], 'bore_mm': round(float(hole.id_mm), 4)}
    if max(left, right) > S.ALL_AROUND_DEG:
        return None, rep | {'skipped': 'ornament all around: resize_ring bends the whole ring'}
    hole = S.FingerHole(hole.id_mm, hole.axis, hole.center, h)
    phi, r, _, _ = S._polar(np.asarray(mesh.vertices, float), hole)
    qh, qs = r * np.cos(phi), r * np.sin(phi)
    inh = np.abs(np.degrees(phi)) <= np.where(phi >= 0, left, right)
    top, qh, qs, r1 = float(qh.max()), qh[inh], qs[inh], target_id / 2

    def rise(bore):
        k = bore / hole.id_mm
        return (k * top + S.rigid_lift(k * qh, k * qs, bore / 2, r1) - r1) / target_id

    lo, hi = bore_min, target_id
    if rise(hi) <= rise_max:
        return None, rep | {'rise_at_order': round(rise(hi), 3)}
    if rise(lo) >= rise_max:
        return lo, rep | {'rise_after': round(rise(lo), 3)}
    for _ in range(40):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if rise(mid) < rise_max else (lo, mid)
    return lo, rep | {'rise_after': round(rise(lo), 3)}


def step_canonicalise(mesh, target_id, spec=None, photo=None, mask=None):
    """Finger axis → Y, head → +Z (pipeline.canonicalise), then a uniform scale about the bore centre so the AI
    finger hole is the ordered ID: the photo has no scale, and the finger hole is the one size it shows.
    Two exceptions (issue #70), from the DesignSpec shank:
    - open / bypass / split... shanks with wide rigid figures: the hole is scaled to shank.nominal_scale_id, near
      the reference ring size as far as the figures' relief allows (never above the order), so a figure keeps one
      real size across larger ring sizes; step_shank's resize_shank then brings the bore to the order;
    - a figure that IS the shank (shank.figure): shank.liner_scale_id, room for the sizing liner step_shank fuses;
    - a figurative head standing above FIGURE_RISE_MAX x ID (figure_envelope, #135) on a head-rigid shank (open,
      #135; closed, resize_ring's rigid head with its lift solved in, #275): the AI bore is not the photo's, so the
      figure is scaled to the designer envelope and step_shank resizes the bore to the order. Never below the rise
      the photo itself shows against a finger hole it sees (photo_figure_rise).
    photo, mask: the preprocessed photo; when the mesh has no finger hole at all, `hidden_shank` completes it."""
    P = _need('pipeline', 'PR #39')
    out, rep = P.canonicalise(mesh)
    if rep['source'].startswith('rough') and photo is not None:
        done = hidden_shank(mesh, spec, photo, mask)
        if done is not None:  # the AI made only the face (a top-view signet, CB08): complete it, then frame it
            out, rep = P.canonicalise(done[0])
            rep['hidden_sides'] = done[1]
    goal = target_id
    sh = spec.shank if spec is not None else None
    S = module('shank')
    if sh is not None and S is not None and hasattr(S, 'liner_scale_id'):
        if sh.style == 'shank.figure':
            goal, rep['scale_policy'] = S.liner_scale_id(target_id), 'liner'
        elif sh.open or sh.style in S.STYLE_FAMILY:
            try:
                hole = S.find_finger_hole(out)
                sectors = S.detect_sectors(out, hole)[0]
                widths = [w for _, w in sectors]  # the worst-case bound: figure_relief_fn under-predicts CB03
                goal, rep['scale_policy'] = S.nominal_scale_id(target_id, widths), 'nominal'
                rep.update(rigid_sectors=sectors)
            except ValueError:
                pass
    if spec is not None and figure_resizable(spec) and rep['id_mm'] > 0:
        rise, seen = figure_rise(out, rep['id_mm']), photo_figure_rise(mask)
        rise_max = max(FIGURE_RISE_MAX, seen or 0.0)
        rep['figure_rise_over_id'] = round(rise, 3)
        if seen is not None:
            rep['photo_figure_rise_over_id'] = round(seen, 3)
        if rise > rise_max and (sh.open or sh.style in S.STYLE_FAMILY):
            goal = min(goal, max(target_id * rise_max / rise, FIGURE_GOAL_MIN_MM))
            rep['scale_policy'] = 'figure_envelope'
        elif rise > rise_max:  # closed: resize_ring's rigid head (#275)
            bore, rep['figure_envelope'] = closed_figure_goal(out, target_id, rise_max, ai_bore=rep['id_mm'])
            if bore is not None:
                goal = min(goal, bore * rep['id_mm'] / rep['figure_envelope']['bore_mm'])
                rep['scale_policy'] = 'figure_envelope'
    k = goal / rep['id_mm'] if rep['id_mm'] > 0 else float('inf')
    if not SCALE_RANGE[0] <= k <= SCALE_RANGE[1]:
        # a missed bore (CB08: the repaired solid closed it, a 0.018 mm rough hole) would scale the ring x962 to
        # 20 m, and every later step ran the gate runner out of memory for an hour per attempt: fail fast instead
        raise ValueError(f"no finger hole found ({rep['source']}: a {rep['id_mm']} mm bore would need a x{k:.3g} "
                         f'scale to {goal:.2f} mm; accepted x{SCALE_RANGE[0]}-{SCALE_RANGE[1]})')
    out.apply_scale(k)
    rep.update(scale=round(k, 5), id_after_scale_mm=round(rep['id_mm'] * k, 4),
               extents_mm=np.round(out.extents, 3).tolist())
    return out, rep


def step_symmetry(mesh, spec, ring=True):
    """Tripo makes a symmetric ring lopsided; the designer builds it symmetric. Gated by the photo reading and the
    measured mirror match (symmetry.should_symmetrize); a result that is not watertight is not used."""
    S = _need('symmetry', '#129')
    out, rep = S.symmetrize(mesh, getattr(spec, 'symmetry', None), ring=ring)
    if not rep.get('applied'):
        return mesh, rep | {'verdict': 'n/a'}
    if not rep.get('watertight'):
        return mesh, rep | {'verdict': 'warn', 'kept': 'input (the averaged mesh is not watertight)'}
    return out, rep | {'verdict': 'pass'}


def _manifold(mesh):
    import manifold3d as m3
    return m3.Manifold(m3.Mesh(vert_properties=np.asarray(mesh.vertices, np.float32),
                               tri_verts=np.asarray(mesh.faces, np.uint32)))


def solid_ok(mesh) -> bool:
    """A closed, valid solid by manifold3d (CONVENTIONS §7: never trimesh.is_watertight, which rejects a pinch
    edge shared by four faces that manifold3d and every slicer accept)."""
    import manifold3d as m3
    man = _manifold(mesh)
    return man.status() == m3.Error.NoError and man.volume() > 0


def _trimesh(man):
    o = man.to_mesh()
    return trimesh.Trimesh(np.asarray(o.vert_properties)[:, :3], np.asarray(o.tri_verts), process=True)


def attach_parts(man, max_gap=1.0, overlap=0.15, min_mm3=1.0):
    """A ring casts as one piece: an AI part floating within max_gap of the main body (e.g. a bezel disc Tripo made
    as its own shell) is moved onto it along the closest approach, `overlap` deep, and unioned. Slivers below
    min_mm3 are dropped; parts farther away are left as they are (and fail castability honestly)."""
    from scipy.spatial import cKDTree
    parts = sorted(man.decompose(), key=lambda p: -p.volume())
    main, rep = parts[0], {'attached': [], 'dropped_mm3': 0.0, 'left_apart': []}
    pts = lambda p, n: _trimesh(p).sample(n, seed=0)  # noqa: E731
    for p in parts[1:]:
        if p.volume() < min_mm3:
            rep['dropped_mm3'] += round(p.volume(), 4)
            continue
        a, b = pts(p, 20000), pts(main, 200000)
        d, i = cKDTree(b).query(a)
        j = int(np.argmin(d))
        if d[j] > max_gap:
            rep['left_apart'].append({'mm3': round(p.volume(), 2), 'gap_mm': round(float(d[j]), 3)})
            main = main + p
            continue
        v = b[i[j]] - a[j]
        n = np.linalg.norm(v)
        move = v / n * (n + overlap) if n > 1e-9 else np.zeros(3)
        main = main + p.translate(move.tolist())
        rep['attached'].append({'mm3': round(p.volume(), 2), 'gap_mm': round(float(n), 3),
                                'moved_mm': round(float(np.linalg.norm(move)), 3)})
    return main, rep


HEAD_SCALE_LIMITS = (0.7, 1.15)  # the AI head is resized at most this much towards the recommended size


def head_target(rec):
    """Recommended head size: ('width', mm) along the finger axis when there is a centre stone (halo OD + rims or
    stone + 2 x 0.5 metal, recommend.head_params), else ('height', mm above the finger)."""
    c = rec.construction.get('halo_od')
    if c is not None:
        return 'width', float(c) + 1.0  # + 2 x 0.5 outer rim (bench prong_head metal around the stone)
    if rec.head.get('width') is not None and any(g['group'].value.startswith('centre') and g['count'].value == 1
                                                 for g in rec.stones):
        return 'width', float(rec.head['width'])
    return 'height', float(rec.head['height_above_finger'])


def rebuild_shank(mesh, rec, target_id):
    """PLAN §2 step 5 for rings: the AI shank is replaced by the exact shank at the ordered ID with the recommended
    section (shank.make_shank), and the AI head is kept from the top of that shank up, resized towards the
    recommended head size about the point where it sits on the shank, with the bore cut exact. AI meshes fill the
    shoulders solid and get the shank section wrong; the head is the design. mesh: canonical, bore at the origin,
    finger axis Y, head +Z, scaled so its finger hole is target_id."""
    import manifold3d as m3
    S = module('shank')
    kw = rec.shank_kwargs() | {'id_mm': target_id}
    band = S.make_shank(**kw)
    R, tt = target_id / 2, kw['thickness_top']
    V = np.asarray(mesh.vertices)
    kind, want = head_target(rec)
    upper = V[V[:, 2] > R + 0.6 * tt]
    have = float(np.ptp(upper[:, 1])) if kind == 'width' else float(V[:, 2].max() - R)
    k = float(np.clip(want / have, *HEAD_SCALE_LIMITS)) if have > 0 else 1.0
    big = 400.0
    cut = R + 0.6 * tt / k  # after scaling about (0, 0, R) the head's base sits 0.6 x T_top into the band
    above = m3.Manifold.cube([big, big, big]).translate([-big / 2, -big / 2, cut])
    head = (_manifold(mesh) ^ above).translate([0, 0, -R]).scale([k, k, k]).translate([0, 0, R])
    bore = m3.Manifold.cylinder(big, R, R, 512).rotate([90, 0, 0]).translate([0, big / 2, 0])
    out, parts = attach_parts((head - bore) + _manifold(band))
    return _trimesh(out), {'mode': 'rebuild', 'parts': parts, 'shank': {k_: round(v, 3) if isinstance(v, float) else v
                                                       for k_, v in kw.items()},
                           'head_measure': kind, 'head_ai_mm': round(have, 3), 'head_recommended_mm': round(want, 3),
                           'head_scale': round(k, 4), 'head_scale_clamped': not (want / have == k) if have else None,
                           'cut_z_mm': round(cut, 3), 'volume_ai_mm3': round(_manifold(mesh).volume(), 1),
                           'volume_mm3': round(out.volume(), 1), 'bodies': len(out.decompose())}


# shank styles whose band is construction, not design: the exact shank replaces the AI band. Every other style
# (split, bypass, crossover, twisted, wire bundle, shared prong, cathedral...) is part of the concept and is kept.
REBUILD_SHANKS = {'shank.plain', 'shank.pave', 'shank.tapered', 'shank.reverse_tapered', 'shank.euro',
                  'shank.knife_edge', 'shank.channel'}


def shank_is_construction(spec):
    sh = getattr(spec, 'shank', None)
    return (sh is not None and sh.style in REBUILD_SHANKS and not sh.open
            and 'shank_style' not in (getattr(spec, 'concept', None) or []))


FIT_T, FIT_W = (0.35, 1.0), (0.7, 1.0)  # section fit: thickness / width ratios allowed (thin only)
FIT_SKIN = 0.8  # mm: the outer layer (beads, pavé, texture) moves rigidly; only the metal under it is compressed
FIT_BLEND_DEG = 15.0
SHANK_FLOOR, FLOOR_MARGIN = 1.0, 0.15  # CONVENTIONS §4 shank ≥ 1.0; the fit stays a margin above it


def head_half_angle(mesh, rec, R):
    """Half-angle (deg from +Z) of the head sector: the recommended head width (else the AI head's width across
    the top) plus 1 mm each side, seen from the bore centre; 20-60 deg."""
    w = None
    if rec is not None:
        kind, want = head_target(rec)
        w = want if kind == 'width' else None
    if w is None:
        V = np.asarray(mesh.vertices)
        top = V[V[:, 2] > R + 0.5 * (V[:, 2].max() - R)]
        w = float(np.ptp(top[:, 0]))
    return float(np.clip(np.degrees(np.arctan2(w / 2 + 1.0, R)), 20.0, 60.0)), w


def fit_section(mesh, rec, target_id, width=True, bin_deg=2.0, wall_floor=False):
    """Bring the AI shank's section towards the recommended one, keeping its design: outside the head sector every
    vertex's height above the bore is scaled by kt(phi) and (width=True) its offset from the band's centre line along
    the finger axis by kw(phi). kt = recommended T(phi) / AI T(phi) (the recommended section lofted bottom → top like
    shank.make_shank), clamped to FIT_T, smoothed over ±10 deg and blended to 1 over FIT_BLEND_DEG at the head.
    Layered: the outer FIT_SKIN mm (beads, pavé, texture) is shifted in rigidly and only the core under it is
    compressed, so surface detail keeps its height. Tripo fills shoulders solid and thickens bands; this removes
    that metal and the design keeps its look.
    The bore (r = ID / 2) and the faces are untouched, so the ID and watertightness are kept exactly."""
    from scipy.ndimage import uniform_filter1d
    kw_ = rec.shank_kwargs()
    R = target_id / 2
    head, head_w = head_half_angle(mesh, rec, R)
    V = np.asarray(mesh.vertices, float).copy()
    phi = np.degrees(np.arctan2(V[:, 0], V[:, 2]))  # 0 = head (+Z), ±180 = bottom
    r = np.hypot(V[:, 0], V[:, 2])
    nb = int(round(360 / bin_deg))
    idx = np.clip(((phi + 180) / bin_deg).astype(int), 0, nb - 1)
    t_ai, w_ai, yc = np.zeros(nb), np.zeros(nb), np.zeros(nb)
    for b in range(nb):
        sel = idx == b
        if sel.sum() < 8:
            t_ai[b] = np.nan
            continue
        t_ai[b] = np.percentile(r[sel], 99.5) - R
        lo, hi = np.percentile(V[sel, 1], [0.5, 99.5])
        w_ai[b], yc[b] = hi - lo, (lo + hi) / 2
    centers = -180 + bin_deg * (np.arange(nb) + 0.5)
    u = np.clip((180 - np.abs(centers)) / (180 - head), 0, 1)  # 0 at the bottom, 1 at the head boundary
    f = (1 - np.cos(np.pi * u)) / 2
    t_rec = kw_['thickness_bottom'] + (kw_['thickness_top'] - kw_['thickness_bottom']) * f
    w_rec = kw_['width_bottom'] + (kw_['width_top'] - kw_['width_bottom']) * f
    ok = np.isfinite(t_ai) & (t_ai > 0.05)
    kt = np.where(ok, np.clip(t_rec / np.where(ok, t_ai, 1), *FIT_T), 1.0)
    kw = np.where(ok & (w_ai > 0.05), np.clip(w_rec / np.where(w_ai > 0.05, w_ai, 1), *FIT_W), 1.0) if width \
        else np.ones(nb)
    n = max(1, int(round(10 / bin_deg)))
    kt, kw = (uniform_filter1d(k, 2 * n + 1, mode='wrap') for k in (kt, kw))
    # smoothing must not take a bin below the recommended section, nor near the casting floor (an AI band's peak
    # thickness overstates its D-shaped section, so the floor gets a margin)
    t_min = np.maximum(t_rec, SHANK_FLOOR + FLOOR_MARGIN)
    kt = np.where(ok, np.clip(np.maximum(kt, t_min / np.where(ok, t_ai, 1)), None, 1.0), 1.0)
    yc = uniform_filter1d(np.where(ok, yc, np.nanmedian(yc[ok])), 2 * n + 1, mode='wrap')
    S = module('shank')
    raised = 0
    if wall_floor and S is not None and hasattr(S, 'fit_kt_floor'):  # no wall thinned below the floor (#138)
        from scipy.ndimage import maximum_filter1d
        floor = S.fit_kt_floor(t_ai, S.layer_runs(mesh, R, centers, yc, w_ai), skin=FIT_SKIN)
        kt_layer = uniform_filter1d(maximum_filter1d(floor, 2 * n + 1, mode='wrap'), 2 * n + 1, mode='wrap')
        raised = int((ok & (kt_layer > kt + 1e-6)).sum())
        kt = np.where(ok, np.maximum(kt, kt_layer), kt)
    g = 1 - _smoothstep((np.abs(centers) - head) / FIT_BLEND_DEG)  # 1 in the head sector → 0 past the blend
    kt, kw = 1 + (kt - 1) * (1 - g), 1 + (kw - 1) * (1 - g)
    ph = np.r_[centers - 360, centers, centers + 360]
    kt_v = np.interp(phi, ph, np.tile(kt, 3))
    kw_v = np.interp(phi, ph, np.tile(kw, 3))
    yc_v = np.interp(phi, ph, np.tile(yc, 3))
    # layered: the outer skin L keeps its relief (shifted in by dt), the core under it is compressed
    t_v = np.interp(phi, ph, np.tile(np.where(ok, t_ai, 0), 3))
    t_new = t_v * kt_v
    dt = t_v - t_new
    L = np.minimum(FIT_SKIN, 0.5 * t_new)
    hgt = r - R
    core = (t_new - L) / np.maximum(t_v - L, 1e-6)
    h_new = np.where(hgt >= t_v - L, hgt - dt, hgt * core)
    r_new = np.where((r >= R - 1e-6) & (dt > 1e-6), R + np.maximum(h_new, 0), r)
    s_ = np.where(r > 1e-9, r_new / np.where(r > 1e-9, r, 1), 1.0)
    V[:, 0] *= s_
    V[:, 2] *= s_
    V[:, 1] = yc_v + (V[:, 1] - yc_v) * kw_v
    out = trimesh.Trimesh(V, np.asarray(mesh.faces), process=False)
    band = np.abs(centers) > head + FIT_BLEND_DEG
    return out, {'mode': 'fit', 'head_half_deg': round(head, 1), 'head_width_mm': round(head_w, 2),
                 'width_fitted': width, 'shank': {k: round(v, 3) if isinstance(v, float) else v for k, v in kw_.items()},
                 'ai_t_bottom_mm': round(float(np.nanmedian(t_ai[np.abs(centers) > 160])), 3),
                 'ai_t_max_band_mm': round(float(np.nanmax(np.where(band, t_ai, np.nan))), 3),
                 'kt_min': round(float(kt.min()), 3), 'kw_min': round(float(kw.min()), 3),
                 'layer_floor_bins': raised,
                 'volume_ai_mm3': round(float(_manifold(mesh).volume()), 1),
                 'volume_mm3': round(float(_manifold(out).volume()), 1)}


def _smoothstep(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def step_shank(mesh, target_id, rec=None, mode='fit', spec=None):
    """The AI ring's shank at the exact ordered ID with the recommended section.
    mode 'fit' (default): attach near-touching parts, then fit_section (width too when the shank is construction,
    thickness only when the shank style is part of the design); 'rebuild': rebuild_shank (an exact make_shank band +
    the AI head; only for construction shanks); 'resize': keep the section. Then, only if the finger hole is not
    already the ID, shank.resize_ring bends the shank to it (reverted if it made the ID worse); an open or
    non-circular shank (DesignSpec shank.open, or a bypass/split/crossover/wire-bundle style) goes through
    shank.resize_shank instead: every head and terminal rigid, the open gap kept (issue #70). A figure that is the
    shank (style shank.figure) keeps its form and gets shank.add_sizing_liner at the exact ID instead."""
    S = _need('shank', 'PR #18')
    construction = spec is None or shank_is_construction(spec)
    if spec is not None and spec.shank is not None and spec.shank.style == 'shank.figure' \
            and hasattr(S, 'add_sizing_liner'):  # body-as-shank: the figure stays, a liner sizes it (#70)
        out, rep = S.add_sizing_liner(mesh, target_id)
        rep['mode'] = 'liner'
    elif mode == 'rebuild' and rec is not None and rec.shank and construction:
        out, rep = rebuild_shank(mesh, rec, target_id)
    else:
        man, parts = attach_parts(_manifold(mesh))
        mesh = _trimesh(man)
        rep = {'mode': 'resize', 'parts': parts}
        if mode == 'fit' and rec is not None and rec.shank:
            # from the mesh's own bore, not the order: an open/split ring arrives at shank.nominal_scale_id, below
            # the order above US 6.5, and measured from target/2 its band was never fitted and its shoulders were
            # compressed as band, so resize_shank lost the rigid head (#271). A closed ring is already at the order.
            bore = float(S.measure_id(mesh))
            fitted, fit = fit_section(mesh, rec, bore, width=construction)
            flag = S.thin_wall_flag(fitted) if hasattr(S, 'thin_wall_flag') else None
            if flag:  # castability would warn of a thin solid shank: fit again, no wall below the floor (#138)
                fitted, fit = fit_section(mesh, rec, bore, width=construction, wall_floor=True)
                fit['wall_floor'] = flag
            mesh = fitted
            rep.update(fit, parts=parts)
        out = mesh
        before = float(S.measure_id(mesh))
        rep['id_before_mm'] = round(before, 4)
        if abs(before - target_id) > 0.02:
            sh = spec.shank if spec is not None else None
            if sh is not None and (sh.open or sh.style in S.STYLE_FAMILY):  # bypass, coil, split, open... (#70)
                out = S.resize_shank(mesh, target_id, style=sh.style, open_=sh.open)
                r = out.metadata['resize']
                rep.update(family=r['family'], lifts_mm=[round(x, 4) for x in r.get('lifts', [r.get('lift')])],
                           sectors=r.get('sectors', r.get('head_deg')))
            else:
                out = S.resize_ring(mesh, target_id)
                r = out.metadata['resize']
                rep.update(lift_mm=round(r['lift'], 4), head_deg=r['head_deg'])
            if abs(float(S.measure_id(out)) - target_id) > abs(before - target_id):  # never make the ID worse
                out, rep['resize'] = mesh, 'reverted: resize_ring moved the ID away from the target'
    measured = float(S.measure_id(out))
    err = measured - target_id
    return out, rep | {'id_target_mm': round(target_id, 4), 'id_measured_mm': round(measured, 4),
                       'id_error_mm': round(err, 4), 'solid': solid_ok(out),
                       'verdict': 'pass' if abs(err) <= 0.05 and solid_ok(out) else 'fail'}


def head_apex(mesh, stone_d):
    """Where the centre stone's table is, in the canonical frame (head +Z): the head's centre in X/Y (bbox centre of
    the top 30 % of the piece) and the highest metal within stone_d / 4 of it (AI meshes model the stone as a flat
    metal face there)."""
    V = np.asarray(mesh.vertices)
    z0, z1 = V[:, 2].min(), V[:, 2].max()
    top = V[V[:, 2] >= z1 - 0.3 * (z1 - z0)]
    c = (top[:, :2].min(0) + top[:, :2].max(0)) / 2
    near = V[np.linalg.norm(V[:, :2] - c, axis=1) <= stone_d / 4]
    return np.array([c[0], c[1], near[:, 2].max() if len(near) else z1])


def thin_area(mesh):
    """castability's area below the fail floor (mm²), or None when castability isn't merged."""
    C = module('castability')
    if C is None:
        return None
    rep, _ = C.analyse(np.asarray(mesh.triangles, np.float64), kind='ring', scale=1.0)  # engine mesh: mm (#89)
    return float(((rep.get('checks') or {}).get('thickness') or {}).get('thin_area_mm2', {}).get('below_fail', 0.0))


SEAT_FIT = (1.0, 0.9, 0.8, 0.7)  # centre stone tried at these fractions of the recommended size, snapped to standard


def _snap_lw(shape, d):
    """(length, width) of the nearest standard stone of this cut by width."""
    R = module('recommend')
    if R is not None and hasattr(R, 'snap_stone'):
        s = R.snap_stone(shape, d)
        return float(s['length']), float(s['width'])
    d = float(module('seats').snap_stone(d))
    return d, d


def _length_axis(mesh, apex):
    """The head's long direction (X or Y) in the canonical frame, from the top 30 % of the piece around the apex:
    an elongated cut lies along the head the AI made (north-south along the finger is the trade default)."""
    V = np.asarray(mesh.vertices)
    z0, z1 = V[:, 2].min(), V[:, 2].max()
    top = V[(V[:, 2] >= z1 - 0.3 * (z1 - z0)) & (np.abs(V[:, 0] - apex[0]) < 8) & (np.abs(V[:, 1] - apex[1]) < 8)]
    ext = np.ptp(top[:, :2], axis=0) if len(top) else np.zeros(2)
    return np.array([1.0, 0, 0]) if ext[0] > ext[1] else np.array([0, 1.0, 0])


def step_seat_detect(mesh, spec, rec, stones, ring_size, karat, stone_type, pre):
    """The stones on the AI mesh (#113): seat_detect.detect with the preprocessed photo, then the recommendation
    and the stone rules again with the measured widths (recommend keeps a width only within 0.5–2× the photo's).
    Records what was measured against what was read."""
    SD = _need('seat_detect', '#113')
    if spec is None or rec is None or not spec.stones:
        raise Skip('skipped: no stones in the design')
    from PIL import Image
    photo = None
    if pre is not None and pre[0] is not None and Path(pre[0]).exists():
        rgb = np.asarray(Image.open(pre[0]).convert('RGB'))
        photo = np.dstack([rgb, np.where(np.asarray(pre[1], bool), 255, 0).astype(np.uint8)]) \
            if pre[1] is not None and np.asarray(pre[1]).shape == rgb.shape[:2] else rgb
    det = SD.detect(mesh, spec, photo=photo)
    det.field = None
    measured = SD.seat_mm(det)
    R = _need('recommend', 'PR #30')
    size = ring_size if isinstance(ring_size, dict) else {} if ring_size is None else {'us_size': ring_size}
    size = {{'us': 'us_size', 'eu': 'eu_size'}.get(k, k): v for k, v in size.items()}
    if spec.piece.category != 'ring':
        size = {k: v for k, v in size.items() if k in NON_RING_SIZE_KEYS}
    rec2 = R.recommend(spec, karat=int(karat.rstrip('k')), seat_mm=measured, **size)
    stones2, _ = step_stone_options(spec, rec2, karat, stone_type)
    rows = [{'group': i, 'role': g.role, 'read_mm': round(float(a['size']['width']), 2),
             'measured_mm': measured.get(i), 'used_mm': round(float(b['size']['width']), 2)}
            for i, (g, a, b) in enumerate(zip(spec.stones, rec.stones, rec2.stones))]
    for g in det.groups:
        if g.get('found') != 'none':
            g['width_mm'] = rows[g['group']]['used_mm']
    return (det, rec2, stones2), {'stone_sizes': rows, 'fields': det.report.get('fields'),
                                  'label': det.report.get('label'), 'warnings': rec2.warnings}


HALO_MIN = 6        # a halo row read with at least this many stones gets its own seats round the centre
HALO_GAP = 0.05     # mm between halo girdles and from the centre girdle (seats.halo_head's pavé gap)
HALO_FIT = (1.0, 0.9, 0.8)  # halo melee tried at these fractions of the recommended size, snapped to standard


def _halo_seats(seats, S, export, mesh, centre, w, n, stone_type, karat, wall=0.0, colour=None):
    """The read halo's n melee seated on a ring round the centre seat (#144: rg168's 10 halo stones were listed
    only, so the job delivered 3 seat pits for 10 pavé stones read). seats.halo_head's ring: radius
    (centre + halo) / 2 + HALO_GAP (+ the bezel `wall` round a bezel-set centre), widened until n stones fit at
    HALO_GAP apart. Round centres only: an oval or fancy centre's halo follows its outline, not a circle. Each
    seat is cut into the AI halo at the top of the metal under it (a ray down the head axis), facing up the head
    axis, with the stone type's pavé construction rules. The ring is kept only when the piece stays one closed
    solid and castability's thin area does not grow (+0.5 mm², the centre seat's guard); else the next standard
    size down. None when no size fits.
    Returns (mesh, gems, row update, settings) or None."""
    c = float(min(centre['size_mm']))
    frame = centre['seat_frame']
    o, z = frame[:3, 3], frame[:3, 2]
    if z[2] < 0.99 or centre['shape'] != 'round':
        return None  # a head that does not face up the canonical +Z (the ring heights assume it), or no round centre
    before = thin_area(mesh)
    above = float(np.asarray(mesh.vertices)[:, 2].max()) + 1.0
    tried = set()
    for f in HALO_FIT:
        m = float(seats.snap_stone(w * f))
        if m in tried:
            continue
        tried.add(m)
        R = max((c + m) / 2 + HALO_GAP + wall, (m + HALO_GAP) / (2 * math.sin(math.pi / n)))
        r_m = S.construction_rules(stone_type, 'round', m, karat, 'pave', stone_colour=colour)
        kw = r_m['seats_kwargs']['seat_only']
        sets, gems = [], []
        a = 2 * math.pi * np.arange(n) / n
        xy = o[:2] + R * np.stack([np.cos(a), np.sin(a)], 1)
        hit, ray, _ = mesh.ray.intersects_location(np.column_stack([xy, np.full(n, above)]),
                                                   np.tile([0.0, 0.0, -1.0], (n, 1)))
        for k in range(n):
            if not (ray == k).any():
                break  # no metal under this seat: not a halo ring at this size
            p = xy[k]
            # the metal's top, never above the centre's girdle
            top = min(float(hit[ray == k, 2].max()), float(o[2]) + seats.girdle_level('round', c))
            seat = seats.frame_at(np.array([p[0], p[1], top - seats.table_level('round', m)]),
                                  np.array([0.0, 0.0, 1.0]), np.array([1.0, 0.0, 0.0]))
            sets.append(seats.seat_only(m, seat, seats.girdle_height(m), **kw))
            gems.append(export.Stone('round', (m,), tuple(seat[:3, 3] + seat[:3, 2] * seats.girdle_level('round', m)),
                                     (0.0, 0.0, 1.0), r_m['setting'], (1.0, 0.0, 0.0),
                                     **r_m.get('export_stone', {})))
        else:
            cand = seats.apply_settings(mesh, sets)
            after = thin_area(cand)
            if solid_ok(cand) and (before is None or after <= before + 0.5):
                return cand, gems, {'seat': f'{n} seats cut on a ring r {R:.2f} round the centre', 'count': n,
                                    'seats_cut': n,
                                    'size_mm': [m, m], 'setting': r_m['setting'],
                                    'cast_in_place': r_m['cast_in_place'], 'fitted_from_mm': w if m != w else None}, sets
    return None


def _level(rule, shape, d):
    """seats.girdle_level / table_level of a stone that gets no seat: a cut seats does not know counts as round."""
    return rule(shape if shape in module('seats').SEATED_SHAPES else 'round', d)


def _seat_groups(det, spec):
    """The detected stone groups complex_seats seats: the pavé fields and the single stones, but not the centre (cut
    first, at the head's top) nor the coloured stones step_inlays sets from the photo."""
    I = module('inlays') if spec.piece.category == 'ring' else None  # only the ring path runs the inlays step
    read = {'stones': [{k: getattr(g, k, None) for k in ('colour', 'setting', 'shape')} for g in spec.stones]}
    inlaid = {i for i, _ in I.stone_groups(read)} if I is not None else set()
    out = []
    for g in det.groups if det is not None else []:
        if g.get('found') not in ('pave_fields', 'domes') or not g.get('width_mm'):
            continue
        single = g['found'] == 'domes'
        if single and (g['group'] in inlaid or (g.get('role') == 'centre' and int(g.get('count') or 1) == 1)):
            continue
        out.append(g)
    return out


def step_seats(mesh, spec, rec, stones, stone_type, cut, det=None):
    """The centre stone's seat, cut at the head centre with the chosen stone type's construction rules, plus the
    gem solids for the 3DM and the spec sheet. AI meshes model the stone as metal: the seat removes that body
    for every cut (seats.fancy_seat; rounds keep seats.seat_only) and seats the stone in it.
    The stone is fitted to the AI head like a designer fits it: the recommended size first, then the next
    standard sizes down, keeping the first whose seat leaves no more metal below the casting floor than the AI
    form had (castability guard). Where the AI opening is smaller than the stone, or no metal of the form rises over
    its girdle, the opening is re-walled at the bezel wall of that stone (a rim) before a smaller stone is tried
    (#81: H1 was cut at 6.45 against 8.13).
    det: seat_detect's detection; its pavé fields get freeform seats, its single stones a seat each
    (complex_seats, #67). Every row says how many seats were cut (`seats_cut`) and, in `seat`, why others were not."""
    seats, export, S = _need('seats', 'main'), _need('export', 'main'), _need('stone_policy', 'main')
    if spec is None or rec is None or stones is None:
        raise Skip('skipped: no stones chosen')
    from cad.quality import STONE
    seat_rules, CS = _need('seat_rules', 'main'), _need('complex_seats', '#67')
    bodies, places = CS._bodies, None
    gems, rows, out, guard, centre, built, halo = [], [], mesh, None, None, [], None
    karat = int(str(stones['input']['karat']).rstrip('k'))
    for i, (g, s) in enumerate(zip(spec.stones, rec.stones)):
        w, L = float(s['size']['width']), float(s['size']['length'])
        rules = stones['rules'][i]
        colour = getattr(g, 'colour', None)
        rows.append({'group': i, 'role': g.role, 'shape': g.shape, 'colour': colour, 'count': int(g.count),
                     'count_read': int(g.count), 'seats_cut': 0, 'size_mm': [L, w], 'setting': rules['setting'],
                     'cast_in_place': rules['cast_in_place'],
                     'seat': 'not cut: not located on the form' if cut else 'not cut: seats switched off'})
        if g.role == 'halo' and g.shape == 'round' and int(g.count) >= HALO_MIN:
            halo = (i, int(g.count), w, colour)
        if g.role != 'centre' or g.count != 1:
            continue  # seated below, where seat_detect found them
        d, seat, u, up, apex_of = w, None, np.array([1.0, 0, 0]), np.array([0.0, 0, 1]), lambda d: head_apex(mesh, d)
        if spec.piece.category != 'ring':  # no head on top: the stone stands where that kind of piece carries it
            places, why = CS.main_stones(mesh, spec.piece.category, g.shape, L, w, g.setting, karat)
            if why:
                rows[-1]['seat'] = f'not cut: {why}'
                continue
            u, up, apex_of = places[0].long, places[0].normal, lambda d: places[0].top
        if cut and g.shape in seats.SEATED_SHAPES:
            before = thin_area(mesh)
            guard = {'thin_below_fail_mm2_before': before, 'tried': []}
            u = _length_axis(mesh, head_apex(mesh, w)) if places is None and g.shape not in ('round', 'asscher') else u
            for f in SEAT_FIT:
                Lf, d = _snap_lw(g.shape, w * f)
                if guard['tried'] and d >= guard['tried'][-1]['stone_mm']:
                    continue
                r_d = S.construction_rules(stone_type, g.shape, d, karat, g.setting, stone_colour=colour)
                kw = r_d['seats_kwargs']['seat_only']
                pav = kw.get('pavilion_deg', seats.GEM['pavilion_deg'])
                seat = seats.frame_at(apex_of(d) - up * seats.table_level(
                    g.shape, d, pav, kw.get('crown_deg', seats.GEM['crown_deg'])), up, u)
                walls = seat_rules.bezel_walls(d, karat)
                form = _manifold(mesh)
                bare = seats.apply_settings(form, [seats.single_seat(g.shape, Lf, d, seat, **kw)])
                remains = seats.stone_remains(bare, g.shape, Lf, d, seat, pav)
                for rim in (False, True):
                    st = seats.single_seat(g.shape, Lf, d, seat, **kw)
                    sets = [seats.stone_rim(g.shape, Lf, d, seat, walls, **kw), st] if rim else [st]
                    st.cutters.append(remains - sets[0].bases[0] if rim else remains)
                    man = seats.apply_settings(form, sets)
                    cand = _trimesh(man)
                    gap = seats.held_gap(man, g.shape, Lf, d, seat, pav)
                    row = {'stone_mm': d, 'rim': rim, 'held_gap_deg': round(gap)}
                    guard['tried'].append(row)
                    if gap > STONE['max_gap_deg']:  # no metal over the girdle: the stone would lift out
                        continue
                    row['bodies'] = bodies(man)
                    if row['bodies'] > bodies(form):  # the hole for the culet cuts a narrow head off its shank
                        continue
                    after = row['thin_below_fail_mm2'] = thin_area(cand)
                    if before is None or after <= before + 0.5:
                        break
                else:
                    continue
                out, rules = cand, r_d
                rows[-1].update(seats_cut=1, seat='cut at the head centre' + (', opening re-walled' if rim else ''),
                                size_mm=[Lf, d], setting=r_d['setting'], cast_in_place=r_d['cast_in_place'],
                                fitted_from_mm=w if d != w else None, rim_wall_mm=walls[0] if rim else None)
                L = Lf
                centre = {'shape': g.shape, 'size_mm': (Lf, d), 'seat_frame': seat, 'stone': st,
                          'setting': r_d['setting'], 'rim': rim}
                break
            else:
                d, rows[-1]['seat'] = w, 'not cut: no standard size is held without thinning or severing the head'
        elif cut:
            rows[-1]['seat'] = f'not cut: no seat is known for a {g.shape} stone'
        if out is mesh or seat is None:
            seat = seats.frame_at(apex_of(d) - up * _level(seats.table_level, g.shape, d), up, u)
        zg = _level(seats.girdle_level, g.shape, d)
        gems.append(export.Stone(g.shape, (d,) if g.shape == 'round' else (L, d),
                                 tuple(seat[:3, 3] + seat[:3, 2] * zg), tuple(up),
                                 rules['setting'], tuple(u), **rules.get('export_stone', {})))
        if centre is not None and places is not None and places[1:]:  # the other earring carries the same stone
            out, pair, why = CS.seat_alike(out, places[1:], g.shape, centre['size_mm'], rules, karat)
            built += [sets[-1] for sets in pair]
            gems += [CS._gem(sets[-1].stones[0], sets[-1], stone_type) for sets in pair]
            rows[-1].update(count=len(places), seats_cut=1 + len(pair),
                            seat='; '.join([rows[-1]['seat'], f'{1 + len(pair)} of {len(places)} earrings', *why]))
    found = _seat_groups(det, spec) if cut else []
    halo_paved = False
    if found:  # detected pavé fields and single stones → complex_seats.build, as on the bench (#67)
        import copy
        det_p = copy.copy(det)
        det_p.groups = found
        taken = [(st.meta['seat_frame'][:3, 3], max(centre['size_mm']) / 2) for st in [centre['stone'], *built]] \
            if centre is not None else []
        b = CS.build(out, det_p, spec, stone_type=stone_type, karat=karat, taken=taken)
        out = b.metal
        for br in b.rows:
            rows[br['group']].update({k: br[k] for k in ('count', 'seats_cut', 'size_mm', 'setting', 'cast_in_place',
                                                         'seat', 'not_cut', 'skipped_fields', 'measured', 'count_fit')
                                      if k in br})
        built += b.settings
        gems += b.gems
        halo_paved = any(br['role'] == 'halo' and br.get('count') for br in b.rows)
    if halo is not None and centre is not None and not halo_paved:  # the ring round the centre just cut; when
        # the detected pavé fields (above) already seated the halo it is never seated twice. rg168: its halo is
        # detected as a field, but too small for complex_seats ('no field large enough', 0 stones): the ring seats it
        i, n, w, colour = halo
        bezel = centre.get('rim') or centre.get('setting') == 'bezel'
        wall = seat_rules.bezel_walls(min(centre['size_mm']), karat)[0] if bezel else 0.0
        got = _halo_seats(seats, S, export, out, centre, w, n, stone_type, karat, wall, colour)
        if got is None:
            rows[i]['seat'] = 'not cut: no halo ring seats without thinning the head'
        else:
            out, more, row, sets = got
            gems += more
            built += sets
            rows[i].update(row)
    for r in rows:  # a stone without a seat is not in the resin: the caster's schedule must not count it
        r['cast_in_place'] = bool(r['cast_in_place'] and r['seats_cut'])
    wt = solid_ok(out)
    if centre is not None:
        built.append(centre['stone'])
    return (out, gems, rows, centre, built), {'stones': rows, 'gems_placed': len(gems), 'solid': wt, 'guard': guard,
                                       'verdict': 'pass' if wt else 'fail'}


GALLERY_FLOOR = (1.0, 0.75, 0.5, 0.3)  # fractions of the seat → shank-top depth tried when a core would sever the head
GALLERY_LADDER = ((0.0, 0.40, True), (0.0, 0.25, True), (0.0, None, True), (0.0, None, False),
                  (0.25, None, True), (0.25, None, False))
# (extra inset over the karat wall, window ratio or None for the core only, core follows the head), most metal saved
# first; the first rung that keeps castability's thin area is kept. The head-following core
# (seats._following_core) keeps the wall on baskets that narrow toward the shank, where a straight prism broke
# through (blind v2 rev 6: H1's thin area grew 1.2 → 4.1 mm² as its prism got smaller); the prism stays as a
# fallback, it passed on H6's straight basket (rev 6: −76.6 mm³) where the terraced core did not (rev 8, #81).


def step_gallery(mesh, centre, rec, karat, target_id):
    """Open the basket under the centre stone (#81): seats.open_gallery from the seat plane down to the shank top
    (bore radius + the recommended top thickness, never under the karat's classic shank minimum), walls at the
    karat's bezel minimum or thicker. Side windows only under an open prong basket. GALLERY_LADDER is tried in
    order and the first rung is kept whose cut leaves
    castability's area below the fail floor no larger than before (+0.5 mm², the same guard as the seat)."""
    seats, K = _need('seats', 'main'), module('karat')
    if centre is None or not hasattr(seats, 'open_gallery'):
        raise Skip('skipped: no centre seat cut')
    wall = float(K.part_minimum('bezel_wall', karat)) if K is not None else 0.45
    t_min = float(K.part_minimum('shank_classic', karat)) if K is not None else 1.7
    t_top = float((rec.shank if rec is not None else {}).get('thickness_top') or t_min)
    floor_z = target_id / 2 + max(t_top, t_min)
    seat = centre['seat_frame']
    L, W = centre['size_mm']
    shape = 'oval' if centre['shape'] == 'cabochon' else centre['shape']
    depth = float(seat[2, 3] - floor_z)
    man = _manifold(mesh)
    before, v0 = thin_area(mesh), float(man.volume())
    tried = []
    open_basket = centre.get('setting') == 'prong' and not centre.get('rim')
    n_bodies = len(man.decompose())
    for extra, ratio, follow in GALLERY_LADDER:
        if ratio is not None and not open_basket:
            continue  # windows only under a prong basket: on a bezel or halo head they show as notches (rev 10 H1)
        for k in GALLERY_FLOOR:  # the full depth first, then shallower: a core must never sever the head
            gal = seats.open_gallery(shape, L, W, seat, depth * k, wall + extra, windows=ratio is not None,
                                     window_ratio=ratio or 0.0, metal=man if follow else None)
            row = {'wall_mm': wall + extra, 'windows': ratio, 'following': follow, 'depth_mm': round(depth * k, 3)}
            if not gal.cutters:
                tried.append(row | {'skipped': gal.meta.get('skipped')})
                break
            if ratio is not None and not gal.meta['windows']:
                break  # too shallow for windows: the core-only rung follows
            if follow and gal.cutters[0].volume() < 0.3 * seats._section(shape, L, W, -(wall + extra)).area() * depth * k:
                tried.append(row | {'skipped': 'following core under 30 % of the prism: the prism rung decides'})
                break  # a sliver of a core (rev 10 H6: 2.3 mm³) would stop the ladder before the prism
            cand_m = seats.apply_settings(man, [gal])
            if len(cand_m.decompose()) != n_bodies:
                tried.append(row | {'skipped': 'severs the head from the shank'})
                continue  # rev 11 H6: the basket narrows to a bulb under the claws; a full-depth core cut it off
            cand = _trimesh(cand_m)
            after = thin_area(cand)
            ok = solid_ok(cand) and (before is None or after <= before + 0.5)
            tried.append(row | {'thin_below_fail_mm2': after, 'kept': ok})
            if ok:
                return cand, {'windows': ratio, 'following': follow, 'wall_mm': wall + extra,
                              'floor_depth_mm': round(depth * k, 3), 'floor_z_mm': round(float(seat[2, 3]) - depth * k, 3),
                              'removed_mm3': round(v0 - float(cand_m.volume()), 2),
                              'thin_below_fail_mm2_before': before, 'tried': tried, 'verdict': 'pass'}
            break
    return mesh, {'kept': False, 'floor_depth_mm': round(depth, 3), 'tried': tried,
                  'thin_below_fail_mm2_before': before, 'verdict': 'pass'}


def step_recipe(spec, recipe):
    E = _need('escalate', '#57')
    out = E.apply_recipe(spec, recipe)
    return out, {'recipe': recipe, 'settings': [g.setting for g in out.stones]}


def step_repair_parts(mesh, floor):
    E = _need('escalate', '#57')
    out, rep = E.repair_by_parts(mesh, floor)
    rep['verdict'] = 'pass' if rep.get('watertight') else 'fail'
    return out, rep


INLAY_KEEP_OUT_MM = 0.6  # pavé stays this far outside an inlay stone's girdle (the bezel wall + a bead's room)


def step_inlays(mesh, spec, photo, karat):
    """The coloured stones and colour inlays of the photo (engine/inlays.py, #69): eyes, a cabochon nose, enamel,
    onyx, lacquer. Tripo models each as metal; each is found in the photo, mapped onto the mesh by the
    photo-matched pose and cut as its holder (bezel cup, shaped seat) or a keyed cell. The cut is kept only when
    the piece stays one valid solid. Returns ((mesh, gems, inlay solids, keep-out [(point, radius)], photo-paved
    points or None), report)."""
    I = _need('inlays', '#69')
    if spec is None or photo is None:
        raise Skip('skipped: no reading or photo')
    d = spec.to_dict()
    if not I.stone_groups(d) and not I.inlay_materials(d):  # nothing to cut: the step has run, the piece passes on
        return (mesh, [], [], [], None), {'verdict': 'n/a', 'reason': 'no coloured stone or inlay in the design'}
    J = _need('judge', 'main')
    rgb, alpha = J.load_rgb(str(photo))
    k = int(karat.rstrip('k'))
    split = I.run_copies(mesh, rgb, alpha, d, karat=k) if I.copies(d) >= 2 else None
    pose = plan = None
    if split is not None:
        res = split[0]
    else:
        res, pose, _, plan = I.run(mesh, rgb, alpha, d, karat=k)
    rep = {'stones': res.report.get('stones'), 'inlays': res.report.get('inlays'),
           'missing': res.report.get('missing'), 'notes': res.report.get('notes'),
           'chips_dropped': res.report.get('chips_dropped'), 'gems_added': len(res.stones)}
    if not res.stones and not res.inlays:
        rep['verdict'] = 'skip'
        return (mesh, [], [], [], None), rep
    rep['solid'] = solid_ok(res.mesh)
    if not rep['solid']:  # never trade a closed solid for the holders: the piece goes on uncut
        rep['verdict'] = 'fail'
        return (mesh, [], [], [], None), rep
    keep = [(np.asarray(g.position, float), max(g.size_mm) / 2 + INLAY_KEEP_OUT_MM) for g in res.stones]
    keep += [(np.asarray(s.centroid, float), float(np.ptp(s.vertices, axis=0).max()) / 2 + INLAY_KEEP_OUT_MM)
             for _, s, _ in res.inlays]
    prefer = None
    E = module('escalate')
    if pose is not None and E is not None and any(E.covers_piece(g) for g in spec.stones):
        # a covering pavé field: where the photo shows it, through the pose the holders were placed with (#136)
        import pave_extent as PE
        prefer = PE.paved_points(mesh, pose, PE.photo_pave_mask(rgb, pose.mask), getattr(plan, 'head_plane', None))
        rep['photo_pave_points'] = len(prefer)
    rep['verdict'] = 'pass'
    return (res.mesh, list(res.stones), list(res.inlays), keep, prefer), rep


def step_regions(mesh, spec, rec, regions, stone_type, karat, target_id, keep_out=(), prefer=None,
                 mask=None):
    """The escalation's region rebuild (engine/escalate.py) after the seats; the new pavé stones go in the 3DM.
    keep_out: [(point, radius)] the pavé leaves alone (the inlay holders); prefer: surface points the photo shows
    paved (step_inlays), paved first; mask: the photo's silhouette (the envelope region's cap height, #146)."""
    E, seats, export = _need('escalate', '#57'), _need('seats', 'main'), _need('export', 'main')
    (out, settings), rep = E.step_regions(mesh, spec, rec, regions, stone_type, int(karat.rstrip('k')), target_id,
                                          keep_out=keep_out, prefer=prefer, photo_mask=mask)
    kind = lambda d: _need('stone_policy', 'main').construction_rules(  # what the customer ordered, not always diamond
        stone_type, 'round', d, int(karat.rstrip('k')), 'pave', cast_in_place=False).get('export_stone', {})
    gems = [export.Stone('round', (float(d),), tuple(f[:3, 3] + f[:3, 2] * seats.girdle_level('round', d)),
                         tuple(f[:3, 2]), s.kind, **kind(float(d))) for s in settings for d, f, _k in s.stones]
    gems += [g for s in settings for g in getattr(s, 'gems', ())]  # regions that place their own gem solids
    rep.update(gems_added=len(gems), solid=solid_ok(out))
    rep['verdict'] = 'pass' if rep['solid'] else 'fail'
    return (out, gems, bool(rep.get('replaces_ring'))), rep


# ---------------------------------------------------------------- 10-14: weight, checks, renders, files

def step_lighten(mesh, karat, version, spec, colour):
    L, W = _need('lighten', 'PR #41'), _need('weight', 'PR #41')
    v = L.versions(mesh, karat=karat, category=spec.piece.category if spec else 'ring',
                   piece_type=spec.piece.type if spec else None, spec=spec)
    if hasattr(L, 'printer_guard'):  # a scoop may not fail a printer grade the input passed (#351)
        v = L.printer_guard(mesh, v)
    rec_m, light_m = L.to_trimesh(v['recommended'].manifold), L.to_trimesh(v['lightest'].manifold)
    grams = W.exact(rec_m, light_m, colour=colour)
    chosen = rec_m if version == 'recommended' else light_m
    return (chosen, grams), {'version': version, 'karat': karat, 'grams': grams,
                             'recommended': v['recommended'].summary(), 'lightest': v['lightest'].summary()}


def step_weigh(mesh, karat, version, colour):
    """A CAD ring's weight (engine/weight.exact): its sections are the designers' gauges already, so there is no
    lighter version to cut (lighten's versions ran > 6000 s on W1's 143-stone spiral without finishing); the
    recommended and the lightest are the built ring."""
    W = _need('weight', 'PR #41')
    grams = W.exact(mesh, mesh, colour=colour)
    return (mesh, grams), {'version': version, 'karat': karat, 'grams': grams,
                           'note': 'CAD: built at the designers\' gauges, no lighter version'}


def step_castfix(mesh, grams, karat, colour, seat_settings=(), kind='ring'):
    """Castability repair (engine/castfix.py): metal added under the solid-shank floor (from outside the
    finger circle) and along starved necks, only when castability FAILs on thickness/flow; grams follow.
    seat_settings: the settings step_seats cut; castfix keeps out of their cutters (#67: it filled CB21's pavé)."""
    CF, W = _need('castfix', '#135'), _need('weight', 'PR #41')
    CS = module('complex_seats')
    keep = CS.keep_out(list(seat_settings)) if CS is not None and seat_settings else None
    out, rep = CF.fix(mesh, keep_out=keep, kind=kind)
    rep['keep_out_settings'] = len(seat_settings)
    if rep.get('changed') and CS is not None:  # the widened spine's float32 copy pinches (CB16): finish it
        out, rep['finish'] = CS.finish(out)
    if rep.get('changed'):
        grams = W.exact(out, colour=colour)   # both versions are the repaired metal: the lighter one failed castability too
    rep['grams'] = grams
    return (out, grams), rep


def step_castability(mesh, kind='ring', karat=None, stone_rows=(), stone_type=None, gems=()):
    """kind None for non-ring pieces: no shank rule (verify.check_castability does the same). karat and the stone rows
    add the soft-gold warnings of the order (karat_warnings, printed on the spec sheet)."""
    C = _need('castability', 'PR #36')
    # the job's own valid solid: repair-lite's 10 µm weld breaks dense paved manifolds (#185, CB02: 153 seats with
    # through-holes read as 'no closed solid')
    rep, _ = C.analyse(np.asarray(mesh.triangles, np.float64), kind=kind, scale=1.0,  # engine mesh: mm (#89)
                       solid=_manifold(mesh) if solid_ok(mesh) else None, karat=karat, stones=gems,
                       parts=[{'setting': 'claw' if r['setting'] == 'prong' else r['setting'], 'stone': stone_type}
                              for r in stone_rows])
    return rep, rep


def sheet_warnings(metal_note, cast, rec) -> list:
    """Every warning the factory must read: the alloy's, the ordered karat's, the recommendation's."""
    FN = _need('factory_notes', 'main')
    texts = ([metal_note] if metal_note else []) + [w['text'] for w in (cast or {}).get('karat_warnings') or []]
    return texts + [FN.plain_warning(w) for w in (rec.warnings if rec is not None else [])]


def cast_bodies(steps) -> int:
    """The separate castings of this order, as its builder declared them (verify.cast_bodies expects the same)."""
    V = _need('verify', '#137')
    return next((n for step in V.BODY_STEPS for n in [last_report(steps, step).get('cast_bodies')] if n), 1)


def handwork(steps) -> list:
    """What the factory finishes by hand after casting: the notes of every step that leaves something to it."""
    FN = _need('factory_notes', 'main')
    notes = [n for step in ('cad_build', 'texture', 'fine_detail', 'inlays', 'findings', 'assemble') for n in last_report(steps, step).get('notes') or []]
    return list(dict.fromkeys(FN.plain_warning(str(n)) for n in notes))


RENDER_VIEWS = {'front': (0, 0, 0), 'three_quarter': (35, 25, 0), 'side': (90, 0, 0), 'top': (0, 89, 0),
                'back': (180, 15, 0), 'low': (20, -20, 0)}


def attempt_failed(records) -> str | None:
    """Why this attempt can no longer be delivered before its renders (castability FAIL: verify's castability check
    fails it; the quality gate's fail: verify.undeliverable_steps; a build the judge still sees differ from the photo),
    else None. In-session Cycles at the final
    preset costs about 17 min a view (#361), so a doomed attempt never renders."""
    for r in records:
        if r.get('step') in ('castability', 'quality', 'photo_match', 'closures') and r.get('verdict') == 'fail':
            return f"{r['step']} failed this attempt"
    return None


def _skip_render(why):
    raise Skip(f'skipped: {why}; it cannot be delivered, so no catalogue renders')


def step_check_render(mesh, gems, job_dir, gold_colour, karat=None, render_kwargs=None, inlays=()):
    """The check renders (engine/render_schedule.py stage 1): the four small views the verdict is taken from."""
    R = module('render')
    if R is None or not hasattr(R, 'job_piece') or R.find_blender() is None:
        return step_render(mesh, gems, job_dir, gold_colour, karat, render_kwargs, inlays)  # the stub's views, as before
    import render_schedule
    kw = {k: v for k, v in (render_kwargs or {}).items() if k in ('exposure', 'reframe', 'kind', 'conventional')}
    piece = R.job_piece(mesh, gems, metal=gold_colour, karat=karat, name=job_dir.name, invent_stones=False,
                        inlays=inlays, **kw)
    files, rep = render_schedule.render_checks(piece, job_dir / 'renders', R.vision_provider())
    return files, _blender_record(rep, files, job_dir)


def _blender_record(rep, files, job_dir):
    """The render step's record from a set's summary (render_schedule.collect)."""
    options = rep.get('options') or {}
    return {'renderer': 'blender', 'metal': rep.get('metal'), 'preset': rep.get('preset'),
            'render_s': rep.get('render_s'), 'verdict_renders': rep.get('verdict'), 'seats': rep.get('seats'),
            'gate': {opt: {k: o.get(k) for k in ('gate', 'catalogue_views')} for opt, o in options.items()},
            'missing': rep.get('missing') or [], 'rejected': rep.get('rejected') or [],
            'files': [str(Path(f).relative_to(job_dir)) for f in files],
            # verify takes a view's recorded verdict only for these very pictures
            'sha256': {str(Path(f).relative_to(job_dir)): hashlib.sha256(Path(f).read_bytes()).hexdigest()
                       for f in files},
            'verdict': 'pass' if rep.get('verdict') == 'catalogue' else 'fail'}


def step_render(mesh, gems, job_dir, gold_colour, karat=None, render_kwargs=None, inlays=(), sub='renders'):
    out_dir = job_dir / sub
    out_dir.mkdir(parents=True, exist_ok=True)
    R = module('render')
    if R is not None and hasattr(R, 'render_job') and R.find_blender() is not None:  # Phase 3b Blender (Cycles)
        # only the job's own stones (#285, #194): a detected seat the job did not fill stays empty and fails the
        # with-stones gate, so a render never shows a stone the spec sheet and the STL do not have
        files = R.render_job(mesh, gems, out_dir, metal=gold_colour, karat=karat, name=job_dir.name,
                             invent_stones=False, inlays=inlays, **(render_kwargs or {}))
        # render_job's two-option summary (#302, ledger #53): renders/with_stones/ and renders/metal_only/, one
        # gate per option; the verdict is catalogue only when both options are (#346)
        return files, _blender_record(json.loads((out_dir / 'render_report.json').read_text()), files, job_dir)
    J = _need('judge', 'main')
    from PIL import Image
    imgs = J.render_mesh(mesh, list(RENDER_VIEWS.values()), size=768, n_points=1_500_000, metal=gold_colour)
    files = []
    for name, im in zip(RENDER_VIEWS, imgs):
        p = out_dir / f'{name}.png'
        Image.fromarray(im).save(p)
        files.append(p)
    raise Stub(files, {'stub': 'STUB: Blender renders (Phase 3b) not merged; judge.render_mesh point-splat views',
                       'renderer': 'judge.render_mesh', 'files': [f'{sub}/{p.name}' for p in files],
                       'verdict': 'warn'})


RENDER_INPUT = 'render_input.pkl'
DEFERRED = 'deferred until the other checks pass (retry.guarded_job)'


def step_defer_render(mesh, gems, job_dir, gold_colour, karat=None, render_kwargs=None, inlays=()):
    """run_job(render=False): keep what step_render needs, render later with render_deferred."""
    import pickle
    (job_dir / RENDER_INPUT).write_bytes(pickle.dumps({'mesh': mesh, 'gems': gems, 'gold_colour': gold_colour,
                                                       'karat': karat, 'render_kwargs': render_kwargs,
                                                       'inlays': list(inlays)}))
    raise Skip(DEFERRED)


def render_check(job_dir, render_kwargs=None) -> dict:
    """The check renders of a run_job(render=False) job; the inputs stay for the catalogue renders. render_kwargs: the
    set-up changed after a failed check; the catalogue renders then use it too."""
    import pickle
    f = Path(job_dir) / RENDER_INPUT
    if render_kwargs:
        a = pickle.loads(f.read_bytes())
        f.write_bytes(pickle.dumps(a | {'render_kwargs': {**(a['render_kwargs'] or {}), **render_kwargs}}))
    return _render_saved(job_dir, step_check_render)


def render_deferred(job_dir) -> dict:
    """The catalogue render of a run_job(render=False) job; its inputs stay in the folder when pictures are missing, so
    the same call (or engine/render_schedule.py on another runner) goes on with those."""
    rec = _render_saved(job_dir, step_render)
    if rec['status'] != 'failed' and not rec['report'].get('missing'):
        (Path(job_dir) / RENDER_INPUT).unlink()
    return rec


def _render_saved(job_dir, step) -> dict:
    """`step` on the saved render inputs: its record replaces the render step's in job_report.json, with the renders in
    output and the status summarised again. Catalogue renders (step_render) come after the verdict, so only the views that
    passed go to output, and a run that crashed leaves the check renders and their record as they were."""
    import pickle
    job_dir = Path(job_dir)
    a = pickle.loads((job_dir / RENDER_INPUT).read_bytes())
    report = json.loads((job_dir / 'job_report.json').read_text())
    steps = Steps()
    stl = (report.get('output', {}).get('files') or {}).get('stl')  # draw what was delivered; a job that wrote none keeps its mesh
    mesh = trimesh.load(job_dir / stl, force='mesh') if stl else a['mesh']
    renders = steps.run('render', step, mesh, a['gems'], job_dir, a['gold_colour'], a['karat'],
                        a['render_kwargs'], a.get('inlays', ()),  # a folder saved before the fills were kept has none
                        required=False, module_name='render')
    rec = steps.records[0]
    if step is step_render:
        if rec['status'] == 'failed':
            report['catalogue_render_error'] = rec['report']
            (job_dir / 'job_report.json').write_text(json.dumps(report, indent=1, default=_jsonable))
            return rec
        below = set(rec['report'].get('rejected') or [])
        renders = [p for p in renders or [] if str(Path(p).relative_to(job_dir / 'renders')) not in below]
    report['steps'] = [rec if s.get('step') == 'render' else s for s in report.get('steps', [])]
    report.setdefault('output', {})['renders'] = [str(Path(p).relative_to(job_dir)) for p in renders or []]
    if report.get('status') in ('ok', 'partial'):
        report['status'] = summarise(report['steps'])
    (job_dir / 'job_report.json').write_text(json.dumps(report, indent=1, default=_jsonable))
    return rec


def written_gate(stl, gems, scale=1.0) -> dict:
    """The last reading, of the file itself: the STL as written, loaded again, every stone against that metal (held,
    seated, pavé beads, stones apart). -> {'sha256': of the bytes judged, 'problems'}. Nothing may write it again."""
    sha = hashlib.sha256(Path(stl).read_bytes()).hexdigest()
    if not gems:
        return {'sha256': sha, 'problems': []}
    Q, P, seats = _need('cad.quality', '#357'), _need('bench.pave', 'main'), _need('seats', 'main')
    stones = list(gems)
    mesh = trimesh.load(stl, force='mesh')
    mesh.apply_scale(1 / scale)  # a shrink-compensated file is judged at the true size the stones are
    man = seats.trimesh_to_manifold(mesh)
    problems = list(Q.stone_checks(man, stones)['problems'])
    beads = P.held_beads(man, stones)
    problems += [f'stone {i}: {beads[i]} beads hold it, {P.BEADS} are needed'
                 for i, g in enumerate(stones) if g.setting == 'pave' and beads[i] < P.BEADS]
    return {'sha256': sha, 'problems': problems + P.stone_gap.problems(stones)[0]}


def same_file(stl, gate):
    """Refuses to hand over any file but the one the gate read."""
    if hashlib.sha256(Path(stl).read_bytes()).hexdigest() != gate['sha256']:
        raise RuntimeError(f'{Path(stl).name} changed after the gate read it')


def step_export(job_dir, mesh, gems, meta, inlays=()):
    """The factory package. Its STL is read back after writing (export.stl_topology): a file that is not one clean
    closed solid (non-manifold or open edges, degenerate faces past the tolerance, a second body) fails the step,
    and verify.undeliverable_steps refuses the job; the job's `output.solid` is that read-back, never the in-memory
    mesh (011 reported a solid while its STL had 24 non-manifold edges)."""
    E = _need('export', 'main')
    out = E.deliver(job_dir, mesh, gems, meta, inlays=inlays)
    rep = {k: [Path(p).name for p in v] if isinstance(v, list) else Path(v).name for k, v in out.items()}
    integ = json.loads(Path(out['manifest']).read_text()).get('stl_integrity') or {}
    rep['stl_integrity'] = integ
    gate = written_gate(out['stl'], gems, E.shrink_factor(meta))
    manifest = json.loads(Path(out['manifest']).read_text())
    Path(out['manifest']).write_text(json.dumps(manifest | {'gate': gate}, indent=1))
    rep['gate'] = gate
    rep['verdict'] = 'pass' if integ.get('clean') and not gate['problems'] else 'fail'
    return out, rep


def step_judge(mesh, mask):
    J = _need('judge', 'main')
    if mask is None:
        raise Skip('skipped: no photo mask')
    sil = J.silhouette_match(mesh, mask)
    return sil, {'silhouette': sil, 'note': 'automatic signal only; the design verdict is the vision rubric'}


def rows_from_gems(gems, rows):
    """The spec sheet's stone rows after a whole-ring rebuild that sets one uniform row of its own (a bar row
    fitted to the photo's bar, #241; a bypass's jaw-set ends): the row is its gems' shape, size and setting, set
    after casting; the role is the old row's of the same shape and count. Mixed sizes (a graded pavé dome) keep
    the read rows."""
    groups = {}
    for g in gems:
        groups.setdefault((g.shape, tuple(round(float(v), 3) for v in g.size_mm), g.setting), []).append(g)
    if len(groups) != 1:
        return rows
    out = []
    for (shape, size, setting), gs in groups.items():
        old = next((r for r in rows if r.get('shape') == shape and int(r.get('count', 0)) == len(gs)), None)
        out.append({**(old or {'role': 'side'}), 'shape': shape, 'count': len(gs), 'size_mm': [size[0], size[-1]],
                    'setting': setting, 'cast_in_place': False, 'seats_cut': len(gs), 'seat': 'rebuilt with the ring'})
    return out


def rows_with_inlays(rows, inlaid):
    """The stone rows after the inlays step (its report's `stones`): each coloured stone it set counts in the row of
    its role and colour. A row whose seats are cut already keeps them."""
    out, left = [], list(inlaid)
    for r in rows:
        mine = [s for s in left if (s['role'], s['colour']) == (r['role'], r['colour'])][:r['count_read']]
        if mine and not r['seats_cut']:
            left = [s for s in left if not any(s is m for m in mine)]
            r = {**r, 'count': len(mine), 'seats_cut': len(mine), 'size_mm': [float(v) for v in mine[0]['size']],
                 'setting': mine[0]['setting'], 'cast_in_place': all(s['cast_in_place'] for s in mine),
                 'seat': f"cut from the photo at {len(mine)} of {r['count_read']} stones (inlays)"}
        out.append(r)
    return out


def detect_and_seat(steps, keep, mesh, spec, rec, stones, stone_type, cut_seats, karat, ring_size, pre):
    """Steps seat_detect (#113: the stones on the AI mesh, measured; recommend again with the measured widths) and
    seats (the centre seat; the detected pavé fields as freeform seats, #67).
    Returns (mesh, gems, stone_rows, centre, seat_settings, the recommendation with the measured sizes)."""
    detected = steps.run('seat_detect', step_seat_detect, mesh, spec, rec, stones, ring_size, karat, stone_type,
                         pre, required=False, module_name='seat_detect')
    det = None
    if detected is not None:
        det, rec, stones = detected
    seated = steps.run('seats', step_seats, mesh, spec, rec, stones, stone_type, cut_seats, det,
                       required=False, module_name='seats')
    if seated is None:
        return mesh, [], [], None, [], rec
    keep('seats', seated[0])
    return *seated, rec


def ring_geometry(steps, keep, mesh, spec, rec, stones, stone_type, cut_seats, karat, floor, target_id, shank_mode,
                  regions, parts, pre=None, mask=None, photo=None, ring_size=None):
    """Steps 6-9 for a ring: repair, the finger-hole frame at the ordered ID, symmetry, the exact shank, the stones
    detected and seated, the open gallery, the photo's inlays and the escalation's rebuilt regions.
    Returns (mesh, gems, stone_rows, inlay_solids, seat_settings)."""
    mesh = keep('repair', (steps.run('repair', step_repair_parts, mesh, floor, module_name='escalate') if parts
                           else steps.run('repair', step_repair, mesh, floor, module_name='repair')) or mesh)
    mesh = steps.run('canonicalise', step_canonicalise, mesh, target_id, spec, pre, mask,
                     module_name='pipeline') or mesh
    mesh = keep('symmetry', steps.run('symmetry', step_symmetry, mesh, spec, required=False,
                                      module_name='symmetry') or mesh)
    E = module('escalate')
    # standard constructions rebuilt as clean CAD on the first attempt (#254), then the escalation's own regions
    regions = list(dict.fromkeys([*(E.main_path_regions(spec) if E is not None else []), *(regions or [])]))
    if 'shank' in regions:
        shank_mode = 'rebuild'  # the shank region: an exact make_shank band + the AI head
    whole = E.replaces_ring(spec, regions) if E is not None and hasattr(E, 'replaces_ring') else None
    args = (steps, keep, spec, rec, stones, stone_type, cut_seats, karat, target_id, shank_mode, regions, mask,
            photo, ring_size, pre)
    out = _ring_from_shank(*args, mesh, whole)
    if whole and whole not in out[-1]:
        # the region found nothing to rebuild after all: the Tripo band is fitted to the order, as before #282
        out = _ring_from_shank(*args, mesh, None)
    return out[:-1]


def step_shank_replaced(region):
    """The shank step when `region` rebuilds the whole ring at the ordered ID (escalate.replaces_ring, #282): the
    Tripo band is not fitted to the order, since the rebuild measures it and throws it away."""
    return None, {'verdict': 'n/a', 'replaced_by': region,
                  'note': f'the {region} region rebuilds the whole ring at the ordered ID'}


def _ring_from_shank(steps, keep, spec, rec, stones, stone_type, cut_seats, karat, target_id, shank_mode, regions,
                     mask, photo, ring_size, pre, mesh, whole):
    """ring_geometry from the shank step on. whole: the whole-ring region that replaces the Tripo band, so the
    band is not fitted. Returns (mesh, gems, stone_rows, inlay_solids, seat_settings, whole-ring regions rebuilt)."""
    if whole:
        steps.run('shank', step_shank_replaced, whole, module_name='shank')
        ai_form = None  # the region rebuilds the whole ring: no Tripo skin is delivered to finish
    else:
        mesh = keep('shank', steps.run('shank', step_shank, mesh, target_id, rec, shank_mode, spec,
                                       module_name='shank') or mesh)
        ai_form = mesh  # what finish polishes: the Tripo skin left here (#312)
    shank_rep = last_report(steps, 'shank')
    mesh, gems, stone_rows, centre, seat_settings, rec = detect_and_seat(
        steps, keep, mesh, spec, rec, stones, stone_type, cut_seats, karat, ring_size, (pre, mask))
    mesh = keep('gallery', steps.run('gallery', step_gallery, mesh, centre, rec, int(karat.rstrip('k')), target_id,
                                     required=False, module_name='seats') or mesh)
    inlay_solids, keep_out, prefer = [], [], None

    def inlays():
        nonlocal mesh, gems, stone_rows, inlay_solids, keep_out, prefer
        inl = steps.run('inlays', step_inlays, mesh, spec, photo, karat, required=False, module_name='inlays')
        if inl is not None:
            mesh, more, inlay_solids, keep_out, prefer = inl
            gems = gems + more
            if more:
                stone_rows = rows_with_inlays(stone_rows, last_report(steps, 'inlays')['stones'])
            keep('inlays', mesh)

    E = module('escalate')
    new_ring = E is not None and any(r in E.WHOLE_RING for r in regions)
    if not new_ring:  # else the inlays go in the ring that is delivered, after the regions step has built it
        inlays()
    rebuilt_whole = []
    if [r for r in regions if r != 'shank']:
        rebuilt = steps.run('regions', step_regions, mesh, spec, rec, regions, stone_type, karat, target_id,
                            keep_out, prefer, mask, required=False, module_name='escalate')
        if rebuilt is not None:
            mesh, more, whole_seats = rebuilt
            gems = more if whole_seats else gems + more  # a whole-ring rebuild (pavé dome) drops the old seats
            if whole_seats and more:
                stone_rows = rows_from_gems(more, stone_rows)
            seat_settings = [] if whole_seats else seat_settings
            keep('regions', mesh)
            rebuilt_whole = (steps.records[-1].get('report') or {}).get('whole_ring') or []
    if new_ring and (rebuilt_whole or not whole):  # not when ring_geometry starts again on the fitted band
        inlays()
    mesh = keep('finish', steps.run('finish', step_finish, mesh, ai_form, spec, gems, inlay_solids, shank_rep,
                                    target_id, required=False, module_name='finish') or mesh)
    return mesh, gems, stone_rows, inlay_solids, seat_settings, rebuilt_whole


def step_fine_detail(mesh, pre, mask, reading, target_id, inlaid=False, kind='ring'):
    """Lettering, intaglio and crisp relief walls below 0.5 mm rebuilt from the photo on the clean face
    (engine/fine_detail.py, #76/#135): the AI melts them into a soft dip (CB13's SECRET DOORS). Needs the
    fine-detail reading of the photo; kept only when it is one closed body, reads back, leaves the bore and is no
    worse to cast (fine_detail.rebuild), else the mesh goes on unchanged. inlaid: the inlay step (#69) already cut
    the photo's colour inlays, so the reading's enamel layers are left to it (a groove is never cut twice)."""
    if not reading:
        return None, {'verdict': 'n/a', 'note': 'no fine-detail reading of this photo'}
    if inlaid:
        reading = {**reading, 'layers': [L for L in reading.get('layers', [])
                                         if not str(L.get('technique', '')).startswith('enamel.')]}
    FD = _need('fine_detail', '#135')
    from PIL import Image
    a = np.asarray(Image.open(pre).convert('RGBA'), float) / 255
    alpha = a[..., 3] if a[..., 3].min() < 1 else np.asarray(mask, float)
    try:
        out, rep = FD.rebuild(mesh, a[..., :3], alpha, reading, kind, target_id)
    except FD.Unchanged as e:
        return None, {'verdict': 'warn', 'applied': False, 'kept': 'the mesh as it was', 'reason': str(e)[:2000]}
    return out, rep


SEAT_GUARD_MM = 0.8  # metal kept untextured round each placed stone: the seat, its beads and prongs stay crisp


def step_texture(mesh, spec, target_id, gems=(), inlays=()):
    """Textures and band engraving from the reading (engine/texture.py, #141/#143) on the clean surface: never on
    the bore, nor within SEAT_GUARD_MM of a stone's girdle. texture.step_texture keeps its result only when
    castability is no worse, so this step can only add the detail, never break the casting. The inlay cells
    (enamel, onyx) are guarded the same way, so their walls stay clean."""
    T = _need('texture', '#233')
    zones = [(np.asarray(g.position, float), 0.5 * max(g.dims) + SEAT_GUARD_MM) for g in gems]
    zones += [(np.asarray(s.centroid, float), 0.5 * float(np.ptp(s.vertices, axis=0).max()) + SEAT_GUARD_MM)
              for _, s, _ in inlays]   # step_inlays' inlay solids: (name, solid, info), as export.export_3dm takes

    def protect(V):   # evaluated on the texture's refined mesh, so the guard is exact however coarse the input
        return np.logical_or.reduce([np.linalg.norm(V - c, axis=1) <= r for c, r in zones])

    return T.step_texture(mesh, spec, target_id, protect=protect if zones else None)


FINISH_MAX_EDGE = float(os.environ.get('FINISH_MAX_EDGE', 0.06))  # finish.apply subdivides to this mean edge (mm)
FINISH_ID_MM = 0.01  # the finish must leave the finger hole where the shank step put it (#312 guard)
FINISH_REFINE = os.environ.get('FINISH_REFINE', 'local')  # subdivide only the skin still over FINISH_MAX_EDGE, not the CAD
FINISH_MEASURE = os.environ.get('FINISH_MEASURE') == '1'  # FM.score before/after in the job: 232 s on H6, off
# by default (analysis/finish_job/run_step.py records the detail metrics instead)
FINISH_MIN_SKIN = 0.02  # below this share of the surface on the AI form the piece is CAD: nothing to finish
SKIN_MM = 0.03       # a face within this of the AI form is still the Tripo skin; anything else was built as CAD
SKIN_SPACING = 0.02  # surface samples of the AI form for that test, besides its vertices and face centres


def on_skin(base, tol=SKIN_MM):
    """f(points) → bool: the point lies on the AI form `base` (within tol). Dense samples answer most points; the
    ones near the threshold get the exact closest point, so no lone face of a polished area is frozen by a sampling
    gap (a frozen face pins its vertices and would leave a dimple)."""
    from scipy.spatial import cKDTree
    n = int(min(3_000_000, max(20_000, base.area / SKIN_SPACING ** 2)))
    pts = np.vstack([base.vertices, base.triangles_center, trimesh.sample.sample_surface(base, n, seed=3)[0]])
    tree = cKDTree(pts)

    def test(P):
        d, _ = tree.query(P, distance_upper_bound=3 * tol, workers=-1)  # farther ones: inf, off the skin
        near = (d > 0.5 * tol) & (d < 3 * tol)
        if near.any():
            _, d[near], _ = trimesh.proximity.closest_point(base, P[near])
        return d <= tol
    return test


def bore_radius(mesh):
    """Nearest metal to the finger axis (Y through the origin, the job's ring frame) seen along it: the radius of
    the bore's inscribed circle about the axis. The finish freezes everything within the protected bore, so a change
    here bounds how far the finish moved the finger hole, in milliseconds instead of a shank.measure_id call."""
    V = np.asarray(mesh.vertices, float)
    return float(np.hypot(V[:, 0], V[:, 2]).min())


def step_finish(mesh, base, spec, gems=(), inlays=(), shank_rep=None, target_id=None):
    """House-level finish (engine/finish.py, #197/#206) on the metal that is still the Tripo skin (#312, ledger
    #52/#57): faces on `base`, the AI form as the shank step left it. Everything built as CAD after it (seats,
    beads, prongs, the gallery, inlay cells, the escalation's regions, a rebuilt band or a sizing liner) and the
    metal within SEAT_GUARD_MM of a stone or an inlay is protected, so a seat stays exactly where it was cut.
    finish.apply keeps a stage only when the mesh stays watertight, the volume within 1 % and castability no worse;
    on a ring the finger hole must also stay the same (±FINISH_ID_MM: bore_radius bounds the move, and only a bound
    over that is measured exactly with shank.measure_id), else it is finished again with the bore
    protected, and if that still moves it the mesh goes on unfinished.
    Only the mesh path delivers a Tripo skin, so only it runs this step: a ring built without CAD, and the
    non-ring categories. A full-CAD ring, its sculpted figures included
    (cad.sculpt rebuilds them as subdivision surfaces), never reaches it (ledger #59)."""
    Fi = _need('finish', '#206')
    if base is None:
        raise Skip('skipped: no AI form to finish (a fully rebuilt piece)')
    if not mesh.is_watertight:  # a weld of coincident vertices pinches an edge to 4 faces (H6's gallery STL)
        mesh = _trimesh(_manifold(mesh))
    skin = on_skin(base)
    zones = [(np.asarray(g.position, float), 0.5 * max(g.dims) + SEAT_GUARD_MM) for g in gems]
    zones += [(np.asarray(s.centroid, float), 0.5 * float(np.ptp(s.vertices, axis=0).max()) + SEAT_GUARD_MM)
              for _, s, _ in inlays]
    sr = shank_rep if isinstance(shank_rep, dict) else {}
    ring = target_id is not None
    R = target_id / 2 if ring else None
    cad_bore = {'rebuild': R + 0.05, 'liner': R + float(sr.get('liner_t', 0.0)) + 0.05}.get(sr.get('mode')) \
        if ring else None

    def protect(C, bore=None):
        cad = ~skin(C)
        for c, r in zones:
            cad |= np.linalg.norm(C - c, axis=1) <= r
        if sr.get('mode') == 'rebuild' and sr.get('cut_z_mm') is not None:  # the exact band under the AI head
            cad |= C[:, 2] < float(sr['cut_z_mm'])
        if bore is not None:
            cad |= np.hypot(C[:, 0], C[:, 2]) <= bore
        return cad
    kept = float(mesh.area_faces[~protect(np.asarray(mesh.triangles_center), cad_bore)].sum() / mesh.area)
    if kept < FINISH_MIN_SKIN:
        raise Skip(f'skipped: {kept:.1%} of the surface is still the Tripo skin, the rest is CAD')
    S = module('shank') if ring else None
    r0 = bore_radius(mesh) if ring else None
    id0 = []  # the exact ID, measured only when the cheap bound says the bore may have moved (258 s a call on H6)
    tries = []
    baseline = {}  # the input's castability and printer measure, measured once for both tries (#312)
    # the bore is protected from the first try: the polish moved it 0.012 mm on H6 and 0.012-0.017 on the synthetic
    # band, so an unprotected first try always ran twice (#312); the second try stays as the ID guard's fallback
    for bore in dict.fromkeys([max(cad_bore or 0.0, R + 0.05), max(cad_bore or 0.0, R + 0.3)] if ring else [None]):
        out, rep = Fi.apply(mesh, spec, protect=lambda C, b=bore: protect(C, b), max_edge=FINISH_MAX_EDGE,
                            refine=FINISH_REFINE, measure=FINISH_MEASURE, baseline=baseline)
        moved, how = None, None
        if rep.get('applied') and ring:
            moved, how = round(2 * (bore_radius(out) - r0), 4), 'bound'
            if abs(moved) > FINISH_ID_MM:  # the bound says it may have moved: the exact answer decides
                id0 = id0 or [float(S.measure_id(mesh))]
                moved, how = round(float(S.measure_id(out)) - id0[0], 4), 'exact'
        tries.append({'bore_protected_mm': None if bore is None else round(bore, 3), 'applied': rep.get('applied'),
                      'id_moved_mm': moved, 'id_check': how})
        if not rep.get('applied') or moved is None or abs(moved) <= FINISH_ID_MM:
            break
    rep['tries'], rep['skin_share'] = tries, round(kept, 4)
    if rep.get('applied') and tries[-1]['id_moved_mm'] is not None and abs(tries[-1]['id_moved_mm']) > FINISH_ID_MM:
        return mesh, rep | {'applied': False, 'verdict': 'warn', 'why': 'the finish moved the finger hole'}
    if not rep.get('applied'):
        out = mesh
    return out, rep


def step_cast_part(mesh, spec, rec, order_mm=None):
    N = _need('nonring', '#208')
    cp = N.cast_part(mesh, spec, rec, order_mm=order_mm)
    return cp, cp.report


def step_repair_part(cp, floor):
    N = _need('nonring', '#208')
    out, rep = N.repair_part(cp, floor)
    rep = {k: v for k, v in rep.items() if k not in ('floor_sheets',)} | {'floor_sheets': len(rep.get('floor_sheets', []))}
    rep['verdict'] = 'pass' if rep.get('watertight') and rep.get('solid') else 'fail'
    return out, rep


def step_trim(mesh, hull):
    N, S = _need('nonring', '#208'), _need('seats', 'main')
    man, rep = N.trim(mesh, hull)
    return S.manifold_to_trimesh(man), rep


def step_findings(mesh, spec, rec, karat):
    """The Phase 4 builder of the category: a pendant's bail, an earring's eye or post seat and the pair, a
    bracelet's bought chain and clasp (engine/pendant.py, earring.py, bracelet.py via engine/nonring.py).
    Returns (metal, bought findings, the AI form in that metal: the skin the finish polishes, on both earrings)."""
    N, S = _need('nonring', '#208'), _need('seats', 'main')
    metal, bought, rep, form = N.build(S.trimesh_to_manifold(mesh), spec, int(karat.rstrip('k')), rec)
    pair = spec.piece.category == 'earring'
    return ((S.manifold_to_trimesh(metal), bought, S.manifold_to_trimesh(form) if pair else mesh),
            rep | {'bought': bought, 'cast_bodies': 2 if pair else 1})


LINE_CLASP_BODIES = 2  # bracelet.line_bracelet's layout: the links, then the clasp's box and its tongue


def step_line_bracelet(spec, rec, karat):
    N, S = _need('nonring', '#208'), _need('seats', 'main')
    metal, bought, rep = N.line_bracelet(spec, rec, int(karat.rstrip('k')))
    return (S.manifold_to_trimesh(metal), bought), rep | {'cast_bodies': rep['links'] + LINE_CLASP_BODIES}


def non_ring_geometry(steps, keep, mesh, spec, rec, stones, stone_type, cut_seats, karat, floor, ring_size=None,
                      pre=None):
    """Steps 6-9 for pendants, necklaces, earrings and bracelets (#208): the cast part out of the whole-photo AI
    mesh at real size (engine/nonring.py), repaired at full resolution and trimmed to its hull, symmetry, then the
    category's findings (Phase 4 builders) and the stone rows. Tennis and line bracelets are rebuilt as standard
    links. A reading with jointed parts is built from them (engine/parts.py, NOTESA-01) or the job fails, never the
    fused AI mesh. No bore, no shank. Returns (mesh, gems, stone_rows, bought, seat_settings)."""
    N = _need('nonring', '#208')
    import parts as PT
    graph = None  # the reading's jointed parts, checked before any mesh work
    if PT.jointed(spec) and not N.is_line_bracelet(spec):
        graph = steps.run('part_graph', PT.step_part_graph, spec, module_name='parts')
    ai_form = None  # what finish polishes (#312): the cast part's Tripo skin; a line bracelet is all standard links
    if N.is_line_bracelet(spec):
        mesh, bought = steps.run('findings', step_line_bracelet, spec, rec, karat, module_name='bracelet')
        keep('findings', mesh)
    else:
        order_mm = ring_size.get('length_mm') if isinstance(ring_size, dict) else None
        cp = steps.run('cast_part', step_cast_part, mesh, spec, rec, order_mm, module_name='nonring')
        mesh = keep('repair', steps.run('repair', step_repair_part, cp, floor, module_name='nonring'))
        mesh = keep('trim', steps.run('trim', step_trim, mesh, cp.hull, module_name='nonring'))
        mesh = keep('symmetry', steps.run('symmetry', step_symmetry, mesh, spec, False, required=False,
                                          module_name='symmetry') or mesh)
        whole = spec
        if graph:
            mesh = keep('sculpted_part', steps.run('sculpted_part', PT.step_sculpted_part, mesh, cp, graph, karat,
                                                   module_name='parts'))
            spec, rec, stones = PT.head_reading(spec, rec, stones, graph, PT.copies_of(spec))
        ai_form = mesh
        if not graph:
            mesh, bought, ai_form = steps.run('findings', step_findings, mesh, spec, rec, karat, module_name='nonring')
            keep('findings', mesh)
    mesh, gems, rows, _centre, seat_settings, _rec = detect_and_seat(steps, keep, mesh, spec, rec, stones, stone_type,
                                                                     cut_seats, karat, ring_size, pre)
    mesh = keep('finish', steps.run('finish', step_finish, mesh, ai_form, spec, gems, required=False,
                                    module_name='finish') or mesh)
    if graph:
        mesh, gems, rows, bought, hang = steps.run('assemble', PT.step_assemble, mesh, gems, rows, graph, whole,
                                                   stone_type, karat,
                                                   module_name='parts')
        keep('assemble', mesh), keep('hang', hang)
        seat_settings = []  # they are in the head's own frame; the castings are laid out flat
    return mesh, gems, rows, bought, seat_settings


# ---------------------------------------------------------------- the job

# ---------------------------------------------------------------- full CAD (analysis/FULL_CAD.md, #288)
# The piece designed and built as CAD (engine/cad): the Tripo mesh is the designer's sketch, measured (cad.fit) and
# never delivered; the reading and the sketch become a complete design intent (cad.intent); every element is built by
# its library builder and unioned (cad.plan). A PlanGap (an element no builder covers) or any failure stops the job with
# its reason (report['cad_escalation']): never a half-CAD ring, and never the mesh path's piece in its place (#59, #66).

def step_cad_reference(mesh, spec, target_id, floor, photo=None):
    """The sketch in the job's frame at the ordered ID (the repair and canonicalise steps every job uses), measured:
    (its fit, the framed sketch the quality gate checks the piece's provenance against)."""
    F = _need('cad.fit', '#293')
    from cad.types import Ref
    m, rep_r = step_repair(mesh, floor)
    m, rep_c = step_canonicalise(m, target_id, spec)
    f = F.fit(Ref(spec, m, str(photo) if photo else None, target_id))
    return (f, m), {'id_mm': round(float(f.id_mm), 3), 'arms': len(f.arms), 'stones': len(f.stones),
               'head_mm': [round(float(f.head.width_x_mm), 2), round(float(f.head.width_y_mm), 2)],
               'notes': f.notes, 'canonicalise': {k: v for k, v in rep_c.items() if not isinstance(v, (list, dict))}}


def refuse_without_fittings(spec):
    """Stops a kind whose fittings this engine cannot make, before any paid generation: as a pendant a brooch would get a
    bail, which it must not have."""
    if spec.piece.type.startswith('brooch'):
        raise RuntimeError('a brooch closes with a pin and a catch, and the automatic engine makes only bails: '
                           'design it at the bench (sizing_findings/findings.csv FCW-110 to FCW-112)')


def designs_without_sketch(spec, target_id, karat, stone_type) -> bool:
    """Whether the exact CAD has a builder for everything the reading names, so the piece can be designed from the
    reading's own proportions when there is no 3D sketch. Asked before the sketch is made: a no costs nothing."""
    I = module('cad.intent')
    if I is None or spec is None or spec.piece.category != 'ring':
        return False
    try:
        return not I.design_intent(spec, None, id_mm=target_id, karat=int(str(karat).rstrip('k')),
                                   stone_type=stone_type).missing
    except Exception:  # noqa: BLE001 - the designer cannot place it without a sketch
        return False


def step_cad_intent(spec, fit, target_id, karat, job_dir, replay=None, overrides=None, stone_type=None,
                    order=None):
    """The design intent (cad.intent.design_intent), or a recorded one (development, like spec_key). Saved as
    cad/intent.json in the job. overrides: the photo-vs-CAD judge's corrections (always designed afresh)."""
    I = _need('cad.intent', '#295')
    if replay is not None and not overrides:
        d = json.loads(Path(replay).read_text()) if isinstance(replay, (str, Path)) else dict(replay)
        source = f'recorded: {Path(replay).name}' if isinstance(replay, (str, Path)) else 'recorded'
    else:
        if spec is None:
            raise Skip('skipped: no DesignSpec to design from')
        it = I.design_intent(spec, fit, id_mm=target_id, karat=int(str(karat).rstrip('k')), overrides=overrides,
                             stone_type=stone_type, order=order)
        d, source = json.loads(it.to_json()), 'designed' + (f' with corrections {overrides}' if overrides else '')
    if target_id and abs(float(d['id_mm'] or 0.0) - target_id) > 0.05:
        raise ValueError(f"the intent's finger hole {d['id_mm']} mm is not the order's {target_id:.2f} mm")
    (job_dir / 'cad').mkdir(exist_ok=True)
    (job_dir / 'cad' / 'intent.json').write_text(json.dumps(d, indent=1, default=_jsonable))
    return d, {'source': source, 'elements': [f"{e.get('name')}: {e.get('template')}" for e in d['elements']],
               'stones': len(d['stones']), 'missing': d.get('missing') or [],
               'decisions': len(d.get('report') or []), 'file': 'cad/intent.json'}


def cad_stone_rows(gems, stones):
    """The spec sheet's rows of a CAD-built ring: its stones grouped by shape, size and setting. Each gem is marked with
    its row's cast-in-place answer, so the manifest and the sheet agree."""
    read = (stones or {}).get('input') or {}
    kind = ((stones or {}).get('option') or {}).get('stone_type')
    colours = {s['cut']: s.get('colour') for s in read.get('stones', [])}
    groups = {}
    for g in gems:
        groups.setdefault((g.shape, tuple(round(float(v), 3) for v in g.size_mm), g.setting), []).append(g)
    biggest = max((max(k[1]) for k in groups), default=0)
    rows = []
    for (shape, size, setting), gs in sorted(groups.items(), key=lambda kv: -max(kv[0][1])):
        role = 'centre' if len(gs) == 1 and max(size) == biggest else 'pave' if setting == 'pave' else 'side'
        cast = kind is not None and _need('stone_policy', 'main').construction_rules(
            kind, shape, size[-1], read['karat'], setting, stone_colour=colours.get(shape))['cast_in_place']
        for g in gs:
            g.extra['cast_in_place'] = cast
        rows.append({'role': role, 'shape': shape, 'colour': colours.get(shape), 'count': len(gs),
                     'seats_cut': len(gs), 'size_mm': [size[0], size[-1]], 'setting': setting, 'cast_in_place': cast,
                     'seat': 'built with the ring (full CAD)'})
    return rows


COLOURED_GEMS = {'pink': 'pink_sapphire', 'red': 'ruby', 'blue': 'sapphire', 'green': 'emerald', 'purple': 'amethyst',
                 'violet': 'amethyst', 'yellow': 'citrine', 'orange': 'citrine', 'light_blue': 'aquamarine',
                 'aqua': 'aquamarine', 'peach': 'morganite', 'champagne': 'morganite', 'pale_pink': 'morganite'}
PALE_CZ = ('peach', 'champagne', 'pale_pink')  # in CZ: render/library.py's peach_cz (W2's pale pink ovals)
ORDERED_GEMS = {'cz': 'cubic_zirconia', 'diamond': 'diamond', 'lab_diamond': 'lab_diamond', 'moissanite': 'moissanite'}


def gem_material(stone_type, colour):
    """The render material of one stone group: the ordered stone type in the colour the photo shows (W3: a pink
    cushion ordered in CZ renders pink CZ, never white). Colourless keeps the ordered type; a colour with no matching
    stone of that type renders as the coloured gem the photo reads (render/library.py GEMS)."""
    c = str(colour or 'colourless').lower().replace(' ', '_').replace('-', '_')
    base = ORDERED_GEMS.get(str(stone_type or 'cz').lower(), str(stone_type or 'diamond'))
    if c in ('colourless', 'white', 'clear', 'none', ''):  # a colourless sapphire is not a blue one
        return module('render').LIB.coloured_gem(base, 'white') or base
    if c == 'pink' and base == 'cubic_zirconia':
        return 'pink_cz'
    if c in PALE_CZ and base == 'cubic_zirconia':
        return 'peach_cz'
    own = module('render').LIB.coloured_gem(base, c)  # a green garnet is a tsavorite, a yellow diamond a diamond
    return own or COLOURED_GEMS.get(c, base)


def colour_stones(d, spec, stone_type):
    """Every intent stone gets its group's material (cad.plan reads s['material'])."""
    import re
    groups = getattr(spec, 'stones', None) or []
    for s in d.get('stones', []):
        g = s.get('group')
        if isinstance(g, int) and 0 <= g < len(groups):
            colour = getattr(groups[g], 'colour', None)
            # the reading's words grade a colour its field cannot: "pale pink" (W2) is a peach-pink, not a pink CZ
            words = ' '.join([getattr(spec, 'notes', None) or '', getattr(groups[g], 'setting_detail', None) or ''])
            if str(colour or '').lower() == 'pink' and re.search(r'\b(pale|light|soft|blush)[ -]pink', words.lower()):
                colour = 'pale_pink'
            s['material'] = gem_material(stone_type, colour)
    return d


def step_changes(spec, wishes, target_id, karat, stone_type):
    """The customer's wishes about the design (engine/changes.py), settled before anything is paid for or built: the
    ones the designer can place are in the reading and the overrides from here on."""
    C, I = _need('changes', "the customer's changes"), _need('cad.intent', '#295')
    plan = C.settle(spec, wishes, lambda s, ov: I.design_intent(s, None, id_mm=target_id, karat=int(str(karat).rstrip('k')),
                                                                overrides=ov or None, stone_type=stone_type))
    return plan, {'wishes': [{'text': w.text, 'edits': [vars(e) for e in w.edits], 'taken': w.ok, 'note': w.note}
                             for w in plan.wishes], 'overrides': plan.overrides}


def step_changes_made(plan, spec, fit, target_id, karat, stone_type, overrides, built):
    """What the wishes did, measured: the piece as built against the same piece built without them."""
    C, I, iso = _need('changes', "the customer's changes"), _need('cad.intent', '#295'), _need('cad.isolate', '#288')
    k = int(str(karat).rstrip('k'))
    after = C.measure(built[0], built[1], target_id)
    plain = I.design_intent(spec, fit, id_mm=target_id, karat=k, overrides=overrides or None, stone_type=stone_type)
    mesh, placed, _ = iso.build(json.loads(plain.to_json()), k)
    before = C.measure(mesh, [s.to_export() for s in placed], target_id)
    said = C.answers(plan, before, after)
    return said, {'changes': said, 'before': before, 'after': after}


def step_quality(mesh, gems, karat, cad_info, cast_rep):
    """The CAD quality gate (engine/cad/quality.py): the delivered mesh graded against its own exact build; a fail is
    undeliverable (verify.undeliverable_steps)."""
    Q = _need('cad.quality', '#357')
    kind = 'ring' if cad_info['category'] == 'ring' else None  # castability's shank rule is a ring's
    return Q.step_quality(mesh, gems, kind, karat, cad_info['cad_mesh'], None, cast_rep, cad_info.get('reference'),
                          cad_info['expected_stones'], reading=cad_info.get('reading'), sketch=cad_info.get('sketch'),
                          claims=cad_info.get('claims'), rebuilt_from=cad_info.get('rebuilt_from'))


def step_cad_build(d, karat, stones):
    """Every element built and unioned (cad.plan.build → to_mesh, in a child process: a crash of the CAD kernel is this
    step's failure, never the job's): (mesh, gems, stone rows, the reading's fields the build answers)."""
    iso = _need('cad.isolate', '#288')
    mesh, placed, rep = iso.build(d, int(str(karat).rstrip('k')))
    gems = [s.to_export() for s in placed]
    bodies = len(mesh.split(only_watertight=False))
    solid = bool(mesh.is_watertight)
    rows = cad_stone_rows(gems, stones)
    return (mesh, gems, rows, rep['claims']), {
        **rep, 'stone_rows': rows, 'faces': len(mesh.faces), 'watertight': solid, 'bodies': bodies,
        'volume_mm3': round(float(mesh.volume), 2) if solid else None,
        'verdict': 'pass' if solid and bodies == rep['cast_bodies'] else 'warn'}


def step_closures(found):
    """What opens, measured on the build (bench/closures, run by the builder on its own bodies): a closure that does not
    work fails the attempt."""
    if found['failing']:
        raise RuntimeError('a closure of this piece does not work: ' + '; '.join(found['failing']))
    return found, {**found, 'verdict': 'pass'}


COMPARE_VIEWS = ('hero', 'front', 'top')
UPRIGHT_COMPARE_VIEWS = ('hero', 'front', 'high')  # a pendant or an earring stands up: render.VIEWS has no top there


def step_photo_detail(pre, mask, spec, target_id):
    """How many pixels the photo gives its smallest stones (engine/cad/compare.detail): below 10 the counts are
    uncertain and the customer is asked for a closer photo."""
    C = _need('cad.compare', "the founder's review of H6")
    if spec.piece.category != 'ring':
        raise Skip(f'skipped: a {spec.piece.category} has no finger hole to scale the photo by')
    rep = C.detail(pre, spec, float(target_id or 17.32), mask)
    return rep, rep


def step_compare(mesh, gems, photo, job_dir, design, rnd, judge, colour, karat, category='ring', asked=()):
    """Photo vs CAD (engine/cad/compare.py): the piece rendered beside the photo, the judge's structural answers for
    both, the mismatches and the corrections they call for. A missing answer (development: the session judges)
    leaves the request in compare/ and stops the loop. asked: the questions where the customer wants the piece to
    differ from the photo (changes.on_purpose)."""
    C = _need('cad.compare', 'the founder\'s review of W1')
    R = module('render')
    if R is None or R.find_blender() is None:
        raise Skip('skipped: no renderer for the compare sheet')
    out = job_dir / 'compare' / f'round_{rnd}'
    kind = 'pendant' if category == 'necklace' else category  # a necklace is seen as its centre piece (render.VIEWS)
    views = UPRIGHT_COMPARE_VIEWS if kind in ('pendant', 'earring') else COMPARE_VIEWS
    job = R.RenderJob(mesh, list(gems), R.metal_key(colour, karat), kind=kind, preset='preview',
                      views=list(views), name=f'{design}_compare_{rnd}', conventional=True)
    R.render(job, out, judge=False)
    sheet, _ = C.sheet(photo, [out / f'{v}.png' for v in views], out / 'sheet.jpg')
    digest = C.build_digest(mesh, gems)  # the build, not the image: Cycles' noise differs run to run
    try:
        ans = C.ask(C.provider(judge), design, rnd, sheet, digest)
    except C.Pending as p:
        (job_dir / 'compare' / 'request.json').write_text(json.dumps(p.request, indent=1))
        why = p.request.get('refused')  # an answer exists but may not decide this build (rule R2)
        raise Stub(None, {'stub': f'PENDING: the judge has not answered {sheet.relative_to(job_dir)} '
                                  f'(compare/request.json)' + (f'; the recorded answer was refused: {why}' if why else ''),
                          'sheet': str(sheet.relative_to(job_dir)), 'builder_id': p.request.get('builder_id'),
                          'sheet_sha': digest, 'verdict': 'warn'})
    found = [m for m in C.mismatches(ans) if m['key'] not in asked]
    ov, open_ = C.corrections(found, ans.get('photo') or {})
    verdict = 'pass' if not found else 'warn' if ov else 'fail'
    return (ov, open_, found), {'judge': getattr(C.provider(judge), 'name', str(judge)), 'sheet_sha': digest,
                                'answered_by': {'judge': ans.get('judge'), 'judge_id': ans.get('judge_id')},
                                'sheet': str(sheet.relative_to(job_dir)), 'mismatches': found, 'corrections': ov,
                                'open': open_, 'notes': ans.get('notes'), 'verdict': verdict}


def step_photo_match(still):
    """What the judge still sees different between the photo and the last build: a named failure of the piece."""
    raise RuntimeError('the build still differs from the photo: ' + '; '.join(
        f"{m['key']} (photo {m['photo']}, CAD {m['cad']})" for m in still))


def cad_geometry(steps, keep, mesh, spec, stones, karat, floor, target_id, photo, job_dir, intent=None,
                 judge=None, design='design', colour='yellow', stone_type='cz', wishes=None, order=None):
    """The full-CAD steps for a piece of any category cad.categories builds: (mesh, gems, stone_rows, inlay_solids,
    seat_settings, cad_info), or None when it cannot be built (the failed step's record says why). With a judge, the build is compared with the photo and
    rebuilt with the judge's corrections, at most cad.compare.ROUNDS times, and the last rebuild is judged too; what
    still differs is the photo_match step's failure, never dropped. wishes: (changes.Plan, the reading without it):
    `spec` has the customer's wishes in it, and where they differ from the photo the judge is not followed."""
    plan, plain_spec = wishes or (None, spec)
    own = dict(plan.overrides) if plan is not None else {}
    fit = framed = None
    if intent is None and mesh is not None and target_id is not None:  # the sketch is measured from its finger hole
        fit, framed = steps.run('cad_reference', step_cad_reference, mesh, spec, target_id, floor, photo,
                                required=False, module_name='cad.fit') or (None, None)
    d = steps.run('cad_intent', step_cad_intent, spec, fit, target_id, karat, job_dir, intent, own or None, stone_type,
                  order,
                  required=False, module_name='cad.intent')
    category = module('cad.categories').of_intent(d) if d else spec.piece.category if spec is not None else 'ring'
    built = None
    if d is not None:
        colour_stones(d, spec, stone_type)
        built = steps.run('cad_build', step_cad_build, d, karat, stones, required=False, module_name='cad.plan')
    general, placed = built is None, None
    if general:  # a named gap in the exact CAD: the general body builds the whole piece (cad.freeform_piece)
        F = module('cad.freeform_piece')
        body = spec is not None and F.is_gap(steps.records) and steps.run(
            'general_body', F.step_general_body, spec, framed if framed is not None else mesh, d, fit, target_id,
            karat, order or {}, lambda c: gem_material(stone_type, c), required=False, module_name='cad.freeform_piece')
        if not body:
            return None
        built, placed = (body[0], body[1], cad_stone_rows(body[1], stones), body[2]), body[3]
        steps.records[-1]['report']['stone_rows'] = built[2]  # verify reads how the stones are cast from them
    overrides = {}
    if judge is not None and photo is not None:
        C = module('cad.compare')
        still, asked = [], module('changes').on_purpose(plan)
        for rnd in range(C.ROUNDS + 1 if C else 0):
            res = steps.run(f'compare_{rnd}', step_compare, pictured(steps, built[0]), built[1], photo, job_dir, design, rnd, judge,
                            colour, karat, category, asked, required=False, module_name='cad.compare')
            if not res:
                break  # pending (the session answers), skipped or failed: the build stands as it is
            ov, open_, still = res
            if general or not still or rnd == C.ROUNDS or not ov or all(overrides.get(k) == v for k, v in ov.items()):
                break  # the same ring, the last round, or nothing a correction changes
            overrides.update(ov)
            d2 = steps.run(f'cad_intent_{rnd + 1}', step_cad_intent, spec, fit, target_id, karat, job_dir, None,
                           {**overrides, **own}, stone_type, order, required=False, module_name='cad.intent')
            if d2:
                colour_stones(d2, spec, stone_type)
            b2 = d2 and steps.run(f'cad_build_{rnd + 1}', step_cad_build, d2, karat, stones, required=False,
                                  module_name='cad.plan')
            if not b2:
                break
            if len(b2[0].faces) == len(built[0].faces) and abs(b2[0].volume - built[0].volume) < 1e-3:
                steps.records[-1]['report']['no_effect'] = sorted(ov)  # the builders ignore it: still open
                break
            built, d, still = b2, d2, []  # the next round judges this build
        if still:
            steps.run('photo_match', step_photo_match, still, required=False, module_name='cad.compare')
    said = None
    if plan is not None and plan.edits and not general:  # the general body is not measured for a wish: unanswered
        said = steps.run('changes_made', step_changes_made, plan, plain_spec, fit, target_id, karat, stone_type, overrides,
                         built, required=False, module_name='changes')
    if plan is not None and said is None:  # not measured: nobody may say that it was made
        said = module('changes').answers(plan, None, None)
    m, gems, rows, claims = built
    found = None if general else next((r['report'].get('closures') for r in reversed(steps.records)
                                       if r['step'].startswith('cad_build') and isinstance(r.get('report'), dict)), None)
    if found:
        steps.run('closures', step_closures, found, required=False, module_name='bench.closures')
    # the exact build and the intent's stone count, for the quality gate (engine/cad/quality.py, track G)
    # and the reading and the sketch, for its design-content check (cad.content: is everything the reading asks for
    # built, and as much head as the sketch shows?)
    expected = sum(g.count for g in spec.stones) if general else module('cad.coverage').expected_stones(d)
    return keep('cad', m), gems, rows, [], [], {'cad_mesh': m, 'category': category,
                                                'expected_stones': expected,
                                                'reading': spec, 'sketch': mesh, 'reference': framed,
                                                'rebuilt_from': placed,
                                                'claims': claims if general or d.get('counts') else None,
                                                'changes': said}


def run_job(photo, ring_size, karat=18, weight_version='recommended', stone_type='cz', job_dir=None, *,
            glb=None, spec_key=None, understand_provider=None, generate=tripo_generate, tripo_budget=TRIPO_CREDITS,
            design=None, gold_colour=None, cut_seats=True, floor=True, shank_mode='fit', extra_photos=(), views=None,
            render_kwargs=None, regions=None, recipe=None, parts=False, detail_reading=None, multiview_views=None,
            cad=False, intent=None, judge='session', render=True, cad_only=True, clock=None, changes=None):
    """photo + ring size + karat + weight version + stone type → job_dir (STL, 3DM, spec sheet, renders,
    job_report.json). glb: a reused Tripo GLB or a list of candidates (no credits spent); otherwise one Tripo
    generation runs (`generate`, mockable). spec_key: replay a recorded DesignSpec reading (development,
    founder #35); else understand_provider, else the Anthropic reader. extra_photos: the customer's 2nd and 3rd
    photos; views: the understanding step's view reading per photo (photo_gate keys), when known.
    Escalation knobs (engine/escalate.py, issue #57): regions = regions rebuilt procedurally on this mesh
    (surface_pave, envelope, lattice, shank, findings); recipe = an alternative construction recipe (recipes.yaml);
    parts = repair the Tripo mesh part by part. detail_reading: the photo's fine-detail reading (lettering, intaglio;
    engine/fine_detail.py), recorded in development like spec_key. multiview_views: generated views of the hidden
    sides (image paths, or a callable → paths) for the multiview re-read of an unsure reading (#337).
    cad: build a ring as CAD (engine/cad, #288): the Tripo mesh is only the sketch it is designed from; intent: a
    recorded design intent JSON to build (development; no Tripo generation unless glb is given). A PlanGap or any
    failure of the CAD steps stops the job with its reason (report['cad_escalation']). Rendered with and without
    stones (renders/with_stones/, renders/metal_only/: render.render_job). judge: the photo-vs-CAD judge of the CAD
    path (engine/cad/compare.py): 'session' (development: the Claude session's recorded answers), 'anthropic' (launch), None (no comparison).
    render=False: the catalogue render is deferred (its inputs saved to RENDER_INPUT): retry.guarded_job renders
    with render_deferred only once every other check passed, so a failing attempt costs no Cycles time (#361).
    cad_only (with cad; CAD-only delivery, ledger #59/#66): always True. A piece whose CAD steps fail, and a non-ring
    piece (no CAD path yet), stops there; the mesh path's piece never stands in for it, so False is refused.
    clock: the job's deadline.StepClock (retry.guarded_job), asked before every step.
    changes: the customer's wishes about the design, oldest first ([{'text', ...}], engine/changes.py); what became of
    each is report['changes']. Only a full-CAD build makes them."""
    if cad and not cad_only:
        raise ValueError('a full-CAD job has no mesh fallback (ledger #59, #66): cad_only=False is refused')
    photos = [Path(photo)] + [Path(p) for p in extra_photos]
    photo = photos[0]
    karat = karat_key(karat)
    if weight_version not in WEIGHT_VERSIONS:
        raise ValueError(f'weight_version {weight_version!r}: one of {WEIGHT_VERSIONS}')
    design = design or photo.stem
    job_dir = Path(job_dir or ROOT / 'jobs' / design)
    job_dir.mkdir(parents=True, exist_ok=True)
    target_id = target_id_mm(ring_size)
    glbs = [glb] if isinstance(glb, (str, Path)) else list(glb or [])
    report = {}
    write = lambda: (job_dir / 'job_report.json').write_text(json.dumps(report, indent=1, default=_jsonable))  # noqa: E731
    steps = Steps(on_change=write, clock=clock)
    keep_work = os.environ.get('JOB_KEEP_WORK') == '1'  # debugging: the mesh after each geometry step

    def keep(name, m):
        if keep_work and m is not None:
            (job_dir / 'work').mkdir(exist_ok=True)
            m.export(job_dir / 'work' / f'{name}.stl')
        return m
    report |= {'design': design, 'photo': photo.name,
              'order': {'ring_size': ring_size, 'target_id_mm': round(target_id, 4) if target_id else None,
                        'karat': karat,
                        'weight_version': weight_version, 'stone_type': stone_type},
              'steps': steps.records}
    t0 = time.time()
    try:
        (job_dir / 'input').mkdir(exist_ok=True)
        for p in photos:
            shutil.copy(p, job_dir / 'input' / p.name)
        gate = steps.run('photo_gate', step_photo_gate, photos, views, module_name='photo_gate')
        gated = None
        if gate is not None:
            if not gate.ok:  # the only decline: ask for a better photo, never a failure shown to the customer
                report['status'] = 'declined'
                report['requests'] = gate.requests
                return job_dir
            photo = photos[gate.primary]
            gated = gate.results[gate.primary].pre
            report['photo'] = photo.name
            report['extra_views'] = [photos[i].name for i in gate.extra_views]
        pre, mask = steps.run('preprocess', step_preprocess, photo, job_dir, gated, module_name='preprocess')
        spec = steps.run('understand', step_understand, photo, spec_key, understand_provider,
                         required=False, module_name='understand')
        if spec is not None and hasattr(module('understand'), 'check_reading'):
            # #337: an unsure reading is read again with more views before any spend, else escalated (0 credits)
            extra = [photos[i] for i in gate.extra_views] if gate is not None else photos[1:]
            first = spec
            spec = steps.run('reading_check', step_reading_check, first, photo, extra, spec_key, understand_provider,
                             multiview_views, required=False, module_name='understand')
            check = steps.records[-1]
            if spec is not None and spec is not first:  # the re-read is the job's reading from here on
                read = next(r for r in steps.records if r['step'] == 'understand')
                read['report'] = {**read['report'], 'first_spec': read['report'].get('spec'),
                                  'spec': spec.to_dict(), 'reread': check['report'].get('accepted')}
                write()
        if spec is None:
            # #285: a piece built without its reading is raw AI metal (W2: the pink ovals came out as gold plates);
            # escalate before any Tripo credit, export or render. The verify gate fails it too (#304)
            read = steps.records[-1]
            report['status'] = 'escalated'
            report['escalation'] = {'reason': 'reading', 'step': read['step'], 'step_status': read['status'],
                                    'detail': read['report']}
            report['error'] = (f"reading unsure after every re-read: {read['report'].get('reason')}"
                               if read['step'] == 'reading_check' and read['status'] == 'ok'
                               else f"understanding {read['status']}: {read['report']}")
            return job_dir
        detail = steps.run('photo_detail', step_photo_detail, pre, mask, spec, target_id, required=False,
                           module_name='cad.compare') if spec is not None else None
        if detail and detail.get('request'):  # too coarse to count the small stones: ask, never invent them
            report.setdefault('photo_requests', []).append(detail['request'])
        if n_copies(spec) >= 2:
            one = steps.run('one_copy', step_one_copy, photo, job_dir, spec, required=False, module_name='preprocess')
            if one is not None:
                pre, mask = one
        non_ring = spec is not None and spec.piece.category != 'ring'
        if non_ring:  # Phase 4 categories (#208): no finger size; the order keeps only a bracelet length / wrist
            refuse_without_fittings(spec)
            report['order']['category'] = spec.piece.category
            report['order']['target_id_mm'] = target_id = None
        elif target_id is None:
            raise ValueError('a ring order needs a ring size')
        if recipe and spec is not None:
            spec = steps.run('recipe', step_recipe, spec, recipe, required=False, module_name='escalate') or spec
        plan, plain_spec = None, spec
        if changes:
            plan = steps.run('changes', step_changes, spec, changes, target_id, karat, stone_type, required=False,
                             module_name='changes') if cad and intent is None else None
            report['changes'] = [{'text': c['text'], 'applied': False} for c in changes]  # until it is measured
            if plan is not None and plan.edits:
                spec = plan.spec
                read = next(r for r in steps.records if r['step'] == 'understand')
                read['report'] = {**read['report'], 'spec_before_changes': read['report'].get('spec'), 'spec': spec.to_dict()}
                write()
        rec = steps.run('recommend', step_recommend, spec, ring_size, karat, required=False, module_name='recommend') \
            if spec is not None else None
        stones = steps.run('stone_options', step_stone_options, spec, rec, karat, stone_type,
                           module_name='stone_policy')
        colour = gold_colour or (spec.metal.colour if spec is not None and spec.metal.colour in GOLD_COLOURS
                                 else 'yellow')
        report['order']['gold_colour'] = colour
        # a kind with no exact builder is built by the general body from a sketch the job already holds (--glb):
        # without one it stops here by name, before any paid generation
        if cad and not glbs and spec is not None and spec.piece.category not in _need('cad.categories', 'full CAD').BUILDERS:
            report['cad_escalation'] = {'step': 'cad_intent', 'why': f'no CAD path for a {spec.piece.category}',
                                        'to': 'none (cad_only)', 'no_builder_for': spec.piece.category}
            raise RuntimeError(f'full CAD failed (no mesh fallback): {report["cad_escalation"]}')
        if (pp := module('preprocess')) is not None:  # the photo is cut out: the model's memory is the CAD's now
            pp.release_models()
            release_memory()
        mesh = None
        builders = _need('cad.categories', 'full CAD').BUILDERS
        sketchless = cad and not glbs and (intent is not None or spec is not None
                                           and not builders[spec.piece.category].needs_sketch)
        if not sketchless:  # a recorded intent and a kind designed from the reading alone need no sketch: 0 credits
            alone = cad and designs_without_sketch(spec, target_id, karat, stone_type)
            mesh = steps.run('image_to_3d', step_image_to_3d, glbs, pre, mask, job_dir, generate, tripo_budget,
                             required=not alone, module_name='tripo_generate')
            if mesh is None:  # the sketch service is down or the credit cap is reached: no reason to fail this piece
                report['sketch'] = 'none: designed from the reading alone'
        gems, stone_rows, bought, inlay_solids = [], [], [], []
        if non_ring and not cad:
            mesh, gems, stone_rows, bought, seat_settings = non_ring_geometry(steps, keep, mesh, spec, rec, stones,
                                                                              stone_type, cut_seats, karat, floor,
                                                                              ring_size, (pre, mask))
        else:
            built = cad_geometry(steps, keep, mesh, spec, stones, karat, floor, target_id, pre or photo, job_dir,
                                 intent, judge, design, colour, stone_type,
                                  (plan, plain_spec) if plan is not None else None,
                                  ring_size if isinstance(ring_size, dict) else None) if cad else None
            if cad and built is None:
                failed = next((r for r in reversed(steps.records) if r['step'].startswith('cad_')), None)
                report['cad_escalation'] = {'step': failed and failed['step'], 'why': failed and failed['report'],
                                            'to': 'none (cad_only)'}
                raise RuntimeError(f"full CAD failed (no mesh fallback): {report['cad_escalation']}")
            report['construction'] = 'full_cad' if cad else 'mesh'
            if cad:
                mesh, gems, stone_rows, inlay_solids, seat_settings, cad_info = built
                if cad_info['changes'] is not None:
                    report['changes'] = cad_info['changes']
            else:
                mesh, gems, stone_rows, inlay_solids, seat_settings = ring_geometry(
                    steps, keep, mesh, spec, rec, stones, stone_type, cut_seats, karat, floor, target_id, shank_mode,
                    regions, parts, pre, mask, photo, ring_size)
        if not cad:  # a CAD ring's surfaces are its intent's (crisp edges, flowing skins), not a displacement
            mesh = keep('texture', steps.run('texture', step_texture, mesh, spec, target_id, gems, inlay_solids,
                                             required=False, module_name='texture') or mesh)
        if detail_reading is None and spec is not None and (DR := module('detail_reading')) and DR.wanted(spec):
            detail_reading = steps.run('detail_reading', DR.step, photo, job_dir, spec_key, understand_provider,
                                       required=False, module_name='detail_reading')
        if detail_reading:  # last of the surface detail: the texture's displacement never moves the
            # crisp letters (textured after them, CB13 welded into 224 bare edges on the STL write, #135)
            mesh = keep('fine_detail', steps.run('fine_detail', step_fine_detail, mesh, pre, mask, detail_reading,
                                                 target_id, bool(inlay_solids), 'plate' if non_ring else 'ring',
                                                 required=False,
                                                 module_name='fine_detail') or mesh)
        light = steps.run('weigh', step_weigh, mesh, karat, weight_version, colour, required=False, module_name='weight') \
            if cad else steps.run('lighten', step_lighten, mesh, karat, weight_version, spec, colour,
                                  required=False, module_name='lighten')
        grams = None
        if light is not None:
            mesh, grams = light
            keep('lighten', mesh)
        fixed = steps.run('castfix', step_castfix, mesh, grams, karat, colour, seat_settings, None if non_ring else 'ring',
                          required=False, module_name='castfix')
        if fixed is not None:
            mesh, grams = fixed
            keep('castfix', mesh)
        cast = steps.run('castability', step_castability, mesh, None if non_ring else 'ring', int(karat.rstrip('k')),
                         stone_rows, stone_type, gems, module_name='castability')
        if cad:  # track G: lumpy or soft surfaces, floating or missing stones, sub-floor gauges -> escalate, never deliver
            steps.run('quality', step_quality, pictured(steps, mesh), gems, karat,
                      {**cad_info, 'cad_mesh': pictured(steps, cad_info['cad_mesh'])}, cast, required=False,
                      module_name='cad.quality')
        if cad:  # a CAD ring is in the export convention already: no pose guess (a spiral has no head to find);
            # its seats are exactly its placements (graded by the quality gate: floating, missing seats), so the
            # render does not guess seats off the mesh (W1's spiral back bars read as 3 empty seats)
            render_kwargs = {**(render_kwargs or {}), 'conventional': True, 'seats': []}
        weights = grams[karat] if grams else None
        metal, metal_note = metal_key(karat, colour)
        FN, k = _need('factory_notes', 'main'), int(karat.rstrip('k'))
        casting = FN.casting_of_rows(stone_rows, stone_type, k, colour)  # a block of its own on the sheet
        bought = bought or last_report(steps, 'cad_build').get('bought') or []  # a CAD build declares its bench list
        meta = {'design': design, 'metal': metal, 'inner_diameter_mm': target_id,
                'cast_bodies': cast_bodies(steps),
                # the canonical frame (pipeline.canonicalise): the finger hole is on +Y through the origin;
                # a non-ring piece has none
                'finger_hole': None if non_ring else {'id_mm': target_id, 'center': (0.0, 0.0, 0.0),
                                                      'axis': (0.0, 1.0, 0.0)},
                'warnings': sheet_warnings(metal_note, cast, rec),
                'casting': casting,
                'handwork': handwork(steps),
                'bought_findings': bought,
                'notes': (f"Gold {karat} {colour}; weight version: {weight_version}"
                          + (f" (recommended ≈ {weights['recommended']} g, lightest ≈ {weights['lightest']} g)"
                             if weights else '')
                          + f"; stones: {stone_type}"
                          + ''.join(f"; {r['count']} x {r['role']} {r['shape']} {r['size_mm'][1]} mm {r['setting']}"
                                    f"{' cast in place' if r['cast_in_place'] else ' set after casting'}"
                                    for r in stone_rows)
                          + ('' if casting else '; ' + FN.standard_casting(k, colour, bool(stone_rows)))
                          + ''.join(f"; bought, not cast: {b['item']} {b['spec']} x{b.get('qty', 1)}" for b in bought))}
        # castability's measured wall (1st percentile of local thickness); export's own ray estimate is skipped,
        # it needs > 14 GB on a 500k-face AI mesh
        p1 = ((cast or {}).get('checks', {}).get('thickness', {}).get('thickness_mm') or {}).get('p1')
        if p1 is not None:
            meta['min_wall_mm'] = p1
        spots = [s['thickness_mm'] for s in (cast or {}).get('checks', {}).get('thickness', {}).get('locations') or []]
        if spots:
            meta['thinnest_spot_mm'] = min(spots)
        files = steps.run('export', step_export, job_dir, mesh, gems, meta, inlay_solids, module_name='export')
        doomed = attempt_failed(steps.records)
        if doomed:  # castability or the quality gate already failed this attempt
            renders = steps.run('render', _skip_render, doomed, required=False, module_name='render')
        elif render:  # drawn from the written file: what the customer gets, not the mesh in memory
            stl = (files or {}).get('stl')
            renders = steps.run('render', step_render, pictured(steps, trimesh.load(stl, force='mesh') if stl else mesh), gems, job_dir,
                                colour, karat, render_kwargs, inlay_solids, required=False, module_name='render')
        else:  # retry.guarded_job renders it once every other check passed (#361)
            renders = steps.run('render', step_defer_render, pictured(steps, mesh), gems, job_dir, colour, karat, render_kwargs, inlay_solids,
                                required=False, module_name='render')
        steps.run('judge', step_judge, mesh, mask, required=False, module_name='judge')
        # the claim is the delivered file's (export read it back), not the in-memory mesh's index topology
        integ = next((r['report'].get('stl_integrity') for r in reversed(steps.records)
                      if r['step'] == 'export' and isinstance(r.get('report'), dict)), None)
        solid = bool(integ.get('clean')) if isinstance(integ, dict) and integ else False
        gate = next((r['report'].get('gate') for r in reversed(steps.records)
                     if r['step'] == 'export' and isinstance(r.get('report'), dict)), None)
        if gate:
            same_file(files['stl'], gate)
        report['output'] = {'solid': solid, 'stl_integrity': integ, 'volume_mm3': round(float(_manifold(mesh).volume()), 3) if solid else None,
                            'extents_mm': np.round(mesh.extents, 3).tolist(), 'faces': len(mesh.faces),
                            'grams': grams, 'castability': cast.get('verdict') if cast else None,
                            'renders': [str(Path(p).relative_to(job_dir)) for p in renders or []],
                            'files': {k: [str(Path(p).relative_to(job_dir)) for p in v] if isinstance(v, list)
                                      else Path(v).name for k, v in (files or {}).items()}}
        report['status'] = summarise(steps.records)
    except Exception as e:
        report['status'] = 'failed'
        report['error'] = f'{type(e).__name__}: {e}'
        raise
    finally:
        report['seconds'] = round(time.time() - t0, 1)
        write()
    return job_dir


def summarise(records):
    """ok: every step ran its real module and none failed; partial: a skip, stub or non-required failure."""
    if any(r['status'] in ('skipped', 'stub', 'failed') for r in records):
        return 'partial'
    return 'ok'


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description='Run one end-to-end ring job (PLAN Phase 3).')
    ap.add_argument('photo')
    ap.add_argument('extra_photos', nargs='*', help="the customer's 2nd and 3rd photos (extra views)")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument('--us', type=float)
    g.add_argument('--eu', type=float)
    g.add_argument('--id-mm', type=float)
    ap.add_argument('--karat', required=True, help='18, 21, 22 (rarely 14)')
    ap.add_argument('--weight', default='recommended', choices=WEIGHT_VERSIONS)
    ap.add_argument('--stone', default='cz')
    ap.add_argument('--glb', action='append', help='reuse a Tripo GLB (repeat for candidates); no credits')
    ap.add_argument('--spec-key', help='replay a recorded DesignSpec reading (analysis/understanding/readings.json)')
    ap.add_argument('--design')
    ap.add_argument('--budget', type=float, default=TRIPO_CREDITS, help='max Tripo credits for this job')
    ap.add_argument('--no-seats', action='store_true')
    ap.add_argument('--shank-mode', default='fit', choices=('fit', 'rebuild', 'resize'))
    ap.add_argument('--cad', action='store_true', help='build the ring as CAD (engine/cad, #288); Tripo = sketch')
    ap.add_argument('--intent', help='a recorded design intent JSON to build (with --cad; no Tripo generation)')
    ap.add_argument('--judge', default='session', help="photo-vs-CAD judge: session (development) | anthropic | none")
    ap.add_argument('--out', required=True)
    a = ap.parse_args(argv)
    size = {'us': a.us} if a.us is not None else {'eu': a.eu} if a.eu is not None else {'id_mm': a.id_mm}
    try:
        run_job(a.photo, size, a.karat, a.weight, a.stone, a.out, glb=a.glb, spec_key=a.spec_key, design=a.design,
                tripo_budget=a.budget, cut_seats=not a.no_seats, shank_mode=a.shank_mode,
                extra_photos=a.extra_photos, cad=a.cad or bool(a.intent), intent=a.intent,
                judge=None if a.judge == 'none' else a.judge)
    finally:
        rp = Path(a.out) / 'job_report.json'
        if rp.exists():
            r = json.loads(rp.read_text())
            print(json.dumps({'status': r.get('status'), 'error': r.get('error'), 'requests': r.get('requests'),
                              'steps': [(s['step'], s['status'], s['verdict'], s['seconds']) for s in r['steps']],
                              'output': r.get('output')}, indent=1, default=str))


if __name__ == '__main__':
    main()
