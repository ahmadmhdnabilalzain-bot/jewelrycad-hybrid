"""Standard and lightweight versions of one finished piece, each with its own files, sign-off and weights (brief 21).

    rep = two_versions(piece, out_dir)        # writes standard/, lightweight/ and versions.json
    rep['standard']['weight']['cast_g'], rep['lightweight'] or rep['lightweight_reason']
    two_versions(piece, out_dir, lighter=build(photo, LIGHT))     # the builder's own lighter build, e.g. a thinner wall

Standard is the piece exactly as built (the one that is judged against the photo). Lightweight takes gold out of
concealed masses only (engine/lighten.py: walls stay at the karat floors), or is `lighter`: the same piece built with a
thinner wall, for one that is hollow by design or whose balance decides where gold may go. Either way it is delivered
only when it saves gold, shows none of it (bench.shown_loss: no view meets the metal further off than on the standard, not
even through an openwork head) AND passes the whole sign-off; otherwise there is one version and the reason, never two equal
files with two names. Where the taken gold would show, that metal stays in and the lightening is made again, KEEP_ROUNDS
times at most. A builder's own lighter piece is built by their code: it is refused with the views that show the difference.

Debugging: versions.json names the strategy lighten chose, what castability or the printer bar rejected, what was kept
because a view would have seen it go (lightening.kept_visible: view, mm2 and depth of each round), from which views that was
judged (lightweight_views: without a camera the photo's is not among them) and every failing check
of a version that was not delivered.
"""
from __future__ import annotations

import gc
import json
import shutil
from dataclasses import dataclass, replace
from pathlib import Path
from unittest.mock import patch

import numpy as np
import trimesh

import export
import lighten
import seats

from . import break_through, checklist, corrections as declared, shown_loss, shut_opening, split
from .piece import Piece

CARAT_G = 0.2
KEEP_ROUNDS = 4            # what one lightening shows is kept at once; the next can only show what that uncovered
SAME_PLACE_MM = 0.05       # a stone of the lighter version lies this near to its twin in the standard
# the second pass, only when the first scoop fails the printer's turn grade: the same cavity, its field read without the
# kinks that leave needle facets (lighten._spline_voxels). Same mesh size, so no piece is too large for it
SMOOTH_CAVITY = {'spline_field': True}
SCOOP_POINTS = 20000         # on the lighter mesh, about half of them on the scoop
FACE_UP = ('brooch', 'cufflinks', 'tie_bar', 'head_ornament')      # built face +Z, the back behind (cad.dress)
MIN_SAVING = 0.01          # under 1 % the offer says the light version saves very little; it is still made (founder, row 122)
LEAST_SAVED_MM3 = 0.65     # about 0.01 g of 18k: less than a sheet can name is no saving at all
# what the order says where no lighter version can be made: an answer, not a fault
NOTHING_LIGHTER = 'nothing to take out without it being seen or too thin'
NOTHING = 'nothing to take out'
# Estimates, never measurements. Both sources are confidence L in knowledge/expert/metals_casting.
POLISH_LOSS = (0.015, 0.0225, 0.03)  # low, typical, high share of the cast weight (casting_rules cast.finish.loss_polish)
FEEDERS = (1.0, 1.2)       # sprue and button beside the piece, x its weight (vs_designer_files vs.tree_volume)
ENAMEL_G_CM3 = (2.4, 3.5)    # estimate: enamel is a glass, the lead-bearing ones the heavier; no source in the knowledge
SOURCES = {'polished_g': 'estimate: cast less 1.5-3 % lost in filing and polishing (casting_rules.csv '
                         'cast.finish.loss_polish, low confidence)',
           'melt_g': 'estimate: piece plus sprue and button of 1.0-1.2 x its weight, which return to stock '
                     '(vs_designer_files.csv vs.tree_volume, low confidence)'}


def stones_grams(stones, material: str) -> float:
    """A stone that names its own material keeps it; export.Stone's default 'diamond' means nobody said."""
    said = [s if s.material != 'diamond' else replace(s, material=material) for s in stones]
    return round(sum(export.carat(s) for s in said) * CARAT_G, 3)


def weights(cast_g: float, stones_g: float, bought_g: float = 0.0) -> dict:
    """cast_g: the castings; bought_g: chains, rings and pins, gold that is neither melted nor lost in polishing."""
    low, typical, high = POLISH_LOSS
    gold = cast_g + bought_g
    return {'cast_g': cast_g, 'bought_g': bought_g, 'gold_g': round(gold, 3), 'stones_g': stones_g,
            'total_g': round(gold + stones_g, 3), 'polished_g': round(cast_g * (1 - typical) + bought_g, 3),
            'polished_g_range': [round(cast_g * (1 - high) + bought_g, 3), round(cast_g * (1 - low) + bought_g, 3)],
            'melt_g': [round(cast_g * (1 + f), 3) for f in FEEDERS]}


def saving(light_cast_g: float, light_bought_g: float, share_of_casting: float, standard_bought_g: float) -> tuple[float, float]:
    """(grams of gold the light version saves, their share of the standard's finished gold). share_of_casting: of the
    standard's casting."""
    cast_saved = light_cast_g * share_of_casting / (1 - share_of_casting)
    grams = cast_saved + standard_bought_g - light_bought_g
    return grams, grams / (light_cast_g + cast_saved + standard_bought_g)


def enamel_grams(fills) -> list[float]:
    """[low, high] weight of the enamel laid in after casting; [] without any."""
    mm3 = sum(abs(float(m.volume)) for name, m in fills if name.startswith('enamel_'))
    return [round(mm3 * g / 1000, 2) for g in ENAMEL_G_CM3] if mm3 else []


def _linked(assembly, metal):
    """The linked bodies as they are in this version: each part keeps the metal that is still there."""
    if assembly is None:
        return None
    left = seats.trimesh_to_manifold(metal)
    return replace(assembly, parts=[(name, body ^ left) for name, body in assembly.parts])


def _same_gold(assembly, metal) -> bool:
    """The linked bodies hold exactly the gold of the metal: a build that cut its metal after making them does not."""
    whole = float(abs(metal.volume))
    return assembly is None or abs(sum(body.volume() for _, body in assembly.parts) - whole) <= 1e-6 * whole


def _set_form(piece: Piece, metal):
    """piece.as_set with whatever `metal` lost against piece.metal (a lighter version) taken off it too."""
    if piece.as_set is None:
        return None
    removed = seats.trimesh_to_manifold(piece.metal) - seats.trimesh_to_manifold(metal)
    return seats.manifold_to_trimesh(seats.trimesh_to_manifold(piece.as_set) - removed)


def lighter_piece(piece: Piece, metal) -> Piece:
    """The piece with less metal: its joined parts and its declared castings lose what it lost."""
    left = seats.trimesh_to_manifold(metal)
    parts = tuple((name, seats.manifold_to_trimesh(seats.trimesh_to_manifold(m) ^ left)) for name, m in piece.parts)
    return replace(piece, metal=metal, as_set=_set_form(piece, metal), parts=parts, castings=split.lighter_castings(piece, metal))


def _signed(piece: Piece, out_dir: Path, photo, elements=None, corrections: tuple = (), cut: bool = True) -> dict:
    """corrections: the reading's (bench.corrections): told on the spec sheet, their places not compared with the photo,
    and their boxes held to their bounds. cut: gold has come out of the metal, so it comes out of the linked bodies too."""
    widened = any(e.get('widened') if isinstance(e, dict) else e.widened for e in elements or ())
    if corrections and photo is not None:                # only what the bounds allow is left out of the comparison
        try:
            shown = ~break_through.read(photo).clear
            corrections = declared.held(corrections, shown)
        except (break_through.cutout.NotPlain, ValueError):
            corrections = tuple(replace(c, excuses=False) for c in corrections)
            shown = None
    holes = None if photo is None else break_through.check(piece, photo, widened, corrections)
    if holes is not None:
        shut = shut_opening.check(piece, shut_opening.traced(elements), photo, corrections)
        holes = holes | {k: [*holes[k], *shut[k]] for k in ('problems', 'notes')}
    if corrections:
        piece = replace(piece, remarks=(*piece.remarks, *(line for line in declared.for_customer(corrections)
                                                          if line not in piece.remarks)))
        if holes is not None and not holes.get('unchecked'):
            if shown is None:
                holes['problems'].append('the declared corrections could not be held against the photo')
            else:
                holes['problems'] += declared.faults(corrections, shown)
    rep = checklist.sign_off(piece.metal, piece.stones, piece.order, out_dir, photo_stones=piece.photo_stones,
                             findings=piece.findings, assembly=_linked(piece.assembly, piece.metal) if cut else piece.assembly, fills=piece.fills,
                             plated=piece.plated, remarks=piece.remarks, as_set=piece.as_set, holes=holes,
                             camera=piece.camera, words=piece.words, elements=elements, parts=piece.parts,
                             castings=piece.castings, builders=piece.builder_remarks)
    rep['weight'] = weights(rep['grams'], stones_grams(piece.stones, piece.order.stone), rep.get('bought_g', 0.0))
    if enamel := enamel_grams(piece.fills):                  # never cast, never in cast_g or total_g
        rep['weight'] |= {'enamel_g_estimate': enamel}
    return rep


def standard(piece: Piece, out_dir, photo=None, elements=None, corrections: tuple = ()) -> dict:
    """elements: the reading's (checklist.sign_off). corrections: the reading's (_signed)."""
    return _signed(piece, Path(out_dir) / 'standard', photo, elements, corrections,
                   cut=not _same_gold(piece.assembly, piece.metal))        # 2.5 min on a large linked piece


def hidden_side(kind: str) -> tuple | None:
    """The back of a piece built face up, said and not guessed from which side is flatter. None: lighten finds it."""
    return (0.0, 0.0, -1.0) if kind in FACE_UP else None


def wall_over_scoop(metal, lighter, category: str | None = None) -> float:
    """The thinnest wall behind the surface the scoop made: from points of the lighter mesh that are not on the mesh as
    built, the shortest way to a face of it that is seen (the cutter's own split; the finger side is concealed). A cut
    that breaks through reads 0. TODO: until the sign-off's own wall measure sees an open scoop; then the two agree."""
    points = trimesh.sample.sample_surface(lighter, SCOOP_POINTS, seed=0)[0]
    new = points[trimesh.proximity.closest_point(metal, points)[1] > 1e-3]
    concealed, _ = lighten.classify_faces(metal, lighten.detect_frame(metal, category, hidden_side(category)))
    seen = metal.submesh([np.flatnonzero(~concealed)], append=True)
    return float(trimesh.proximity.closest_point(seen, new)[1].min())


def _lightest(piece: Piece, field: lighten.Field) -> tuple:
    """(metal, how) or (None, why nothing comes out) of one lightening."""
    o, category = piece.order, shown_loss.category(piece.order)
    def scoop():
        return lighten.printer_guard(piece.metal, lighten.versions(piece.metal, karat=o.karat, field_=field))['lightest']

    best = scoop()
    turned = (best.checks.get('rejected_printer') or {}).get('regressions') or []
    # refused outright, or the guard put the shallower 'recommended' scoop in its place
    if any(w.startswith('printer turn') for w in turned) or '(printer bar)' in best.checks.get('note', ''):
        with patch.dict(lighten.RULES, SMOOTH_CAVITY):
            best = max(scoop(), best, key=lambda r: r.saved_frac)    # it too must pass, or the first answer stands
    if best.strategy == 'none' or best.saved_frac * piece.metal.volume < LEAST_SAVED_MM3:
        refused = best.checks.get('refused') or []
        if (refused and all(w.endswith('takes out 0.0 %') for w in refused)      # not a refusal: there is no room
                and not best.checks.get('rejected_castability') and not turned):
            f = lighten.floors(o.karat, 'lightest')
            return None, (f'nothing can come out: no metal here is deeper than the {f["wall"]:g} mm that stays under '
                          f'the outer faces, the {f["rail"]:g} mm at the sides and a '
                          f'{lighten.RULES["min_depth_lightest"]:g} mm channel behind them')
        rejected = list(best.checks.get('refused') or [])
        rejected += [f"{r['strategy']} fails castability" for r in best.checks.get('rejected_castability') or []
                     if isinstance(r, dict) and 'strategy' in r]
        why = best.checks.get('note') or (f'{100 * best.saved_frac:.1f} % could come out: no concealed mass is thicker '
                                          f'than the {o.karat} wall floor')
        return None, '; '.join([why, *rejected])
    metal = lighten.to_trimesh(best.manifold)
    floor = lighten.floors(o.karat, 'lightest')['wall']
    if (wall := wall_over_scoop(piece.metal, metal, category)) < floor:
        return None, f'{wall:.2f} mm of wall over the scoop, under the {floor} mm floor of {o.karat}'
    return metal, {'strategy': best.strategy, 'saved_pct': round(100 * best.saved_frac, 1), **best.params}


def lighter_metal(piece: Piece) -> tuple:
    """(metal, how) or (None, why no lighter version is safe). Metal that a view would see go is kept, round by round."""
    field, kept = lighten.prepare(piece.metal, shown_loss.category(piece.order), back=hidden_side(piece.order.kind)), []
    for _ in range(KEEP_ROUNDS):
        metal, how = _lightest(piece, field)
        if metal is None:
            return None, how if not kept else f'{how}, once the metal that would be seen to go is kept ({kept[-1]["seen"]})'
        seen = shown_loss.find(piece, replace(piece, metal=metal))
        if not seen:
            return metal, how | {'kept_visible': [k['views'] for k in kept]}
        kept.append({'views': [loss.report() for loss in seen], 'seen': shown_loss.words(seen)})
        lighten.keep_visible(field, np.concatenate([loss.points for loss in seen]))
    return None, f'after {KEEP_ROUNDS} rounds of keeping what shows, taken metal is still seen to be gone ({kept[-1]["seen"]})'


def _clear(folder: Path) -> None:
    if folder.exists():
        shutil.rmtree(folder)


def _as_standard(standard_rep: dict, out_dir: Path) -> dict:
    """The light version where nothing can be taken out: the signed standard's own files, saying so."""
    shutil.copytree(out_dir / 'standard', out_dir / 'lightweight')
    files = {k: str(out_dir / 'lightweight' / Path(f).relative_to(out_dir / 'standard'))
             for k, f in standard_rep['files'].items()}
    return standard_rep | {'files': files, 'lightening': {'strategy': NOTHING, 'saved_g': 0.0, 'saved_pct': 0.0,
                                                         'says': NOTHING_LIGHTER}}


def stones_changed(standard, lighter) -> str | None:
    """What differs between the stones of the two versions, or None. Lighter means less gold behind the same design: a
    pave laid again on a thinner wall comes out with other stones, and is then another piece."""
    if len(standard) != len(lighter):
        return f'the lighter version has {len(lighter)} stones, the standard {len(standard)}'
    left = list(lighter)
    for stone in standard:
        near = min(left, key=lambda s: np.linalg.norm(np.subtract(s.position, stone.position)))
        moved = float(np.linalg.norm(np.subtract(near.position, stone.position)))
        if moved > SAME_PLACE_MM or near.name != stone.name:
            at = [round(float(v), 2) for v in stone.position]
            return f'the {stone.name} at {at} has no twin in the lighter version (nearest: {near.name}, {moved:.2f} mm away)'
        left.remove(near)
    return None


def lightweight(piece: Piece, standard_rep: dict, out_dir, lighter: Piece | None = None,
                photo=None, elements=None, corrections: tuple = ()) -> tuple[dict | None, str | None]:
    """(report, None) or (None, reason). A `lighter` with other stones raises: that is the builder's mistake to mend, not a
    reason why the piece has no lighter version. What an earlier run left in out_dir/lightweight goes first: a refused
    version must not lie there as if it were delivered."""
    folder = Path(out_dir) / 'lightweight'
    _clear(folder)
    if not standard_rep['castable']:
        return None, 'the standard version does not pass the sign-off; it is fixed before gold comes out'
    if lighter is None:
        metal, how = lighter_metal(piece)
        if metal is None:
            return None, how
        lighter = lighter_piece(piece, metal)
        if how['strategy'] == 'open_back':      # gold out from inside: the bore is no plain face for the ripple check
            lighter = replace(lighter, order=replace(piece.order, opened_back=True))
    else:
        if changed := stones_changed(piece.stones, lighter.stones):
            raise ValueError(f'versions.lightweight: {changed}. Lay the stones once and reuse the layout')
        saved = 1 - lighter.metal.volume / piece.metal.volume
        # the builder handed the piece back unchanged: believed only where the checker's own hollowing finds nothing too
        if abs(saved * piece.metal.volume) < 1e-3 and lighter_metal(piece)[0] is None:
            return _as_standard(standard_rep, Path(out_dir)), None
        if saved * piece.metal.volume < LEAST_SAVED_MM3:
            return None, f"the builder's lighter piece saves {100 * saved:.1f} % of the gold"
        if seen := shown_loss.find(piece, lighter):
            return None, ("the builder's lighter piece shows that metal is gone: keep the full wall where these views see it "
                          f'({shown_loss.words(seen)})')
        how = {'strategy': 'built lighter', 'saved_pct': round(100 * saved, 1)}
    whole = piece.metal.volume
    standard_bought = split.bought_parts(piece.order, piece.metal, piece.findings)[0]
    del piece                               # two weights of 4 million facets do not fit beside one sign-off (16 GB)
    gc.collect()
    # a builder's own lighter piece has its bodies already: cut again with its own metal a link of glbr0031 fell into 13
    # crumbs of four times the facets, and the sign-off was killed at 14 GB
    rep = _signed(lighter, folder, photo, elements, corrections, cut=not _same_gold(lighter.assembly, lighter.metal))
    if not rep['castable']:
        _clear(folder)  # files that fail the sign-off are not left looking deliverable
        return None, f"the lighter metal ({how['strategy']}) fails the sign-off: {'; '.join(rep['failing'])}"
    saved = 1 - lighter.metal.volume / whole
    grams, share = saving(rep['grams'], rep.get('bought_g', 0.0), saved, standard_bought)
    says = f'the light version saves {grams:.2f} g of gold ({100 * share:.1f} %)' + (': very little' if share < MIN_SAVING else '')
    # one share, of the finished piece's grams, in the number and in the words beside it
    return rep | {'lightening': how | {'saved_pct': round(100 * float(share), 1), 'saved_g': round(float(grams), 2), 'says': says}}, None


# Plain flat-section bands measured through `lightweight` with its whole sign-off (handover/night/light.md): every size in
# these ranges got a light version (8 mm wide is left out: two sizes there failed the sign-off). 18k only; a "yes" is a promise (no refunds), so nothing outside them is given one
BAND_YES = {'inner_mm': (14.0, 22.0), 'width_mm': (3.0, 6.0), 'thickness_mm': (1.2, 2.4)}


@dataclass(frozen=True)
class LightOption:
    answer: str      # 'yes' | 'no' | 'design'
    reason: str      # plain words for the order form


def light_option(karat: str, inner_mm: float | None = None, width_mm: float | None = None,
                 thickness_mm: float | None = None, plain_flat_band: bool = False) -> LightOption:
    """Before payment, from the order alone: can this piece be sold as light weight?

    'yes'    a plain band of flat section and no stones, in the measured sizes (BAND_YES): a light version comes out.
    'no'     a plain band too narrow or too thin for any channel at this karat's floors.
    'design' anything else: only the built design tells (`two_versions`: versions.json, lightweight_reason). The intake
             must not offer light weight on this answer.
    """
    if not plain_flat_band:
        return LightOption('design', 'whether gold can come out without showing depends on the design')
    if None in (inner_mm, width_mm, thickness_mm):
        raise ValueError('light_option: a plain band needs inner_mm, width_mm and thickness_mm')
    floor = lighten.floors(karat, 'lightest')
    if width_mm <= 2 * floor['rail']:
        return LightOption('no', f"the band is {width_mm:g} mm wide: a {floor['rail']:g} mm wall stays at each side and "
                                 'nothing is left between them to take out')
    least = floor['wall'] + lighten.RULES['min_depth_lightest']
    if thickness_mm < least:
        return LightOption('no', f"the band is {thickness_mm:g} mm thick: {floor['wall']:g} mm stays under the outer face "
                                 f"and the channel behind it needs {lighten.RULES['min_depth_lightest']:g} mm")
    given = {'inner_mm': inner_mm, 'width_mm': width_mm, 'thickness_mm': thickness_mm}
    if karat == '18k' and all(low <= given[k] <= high for k, (low, high) in BAND_YES.items()):
        return LightOption('yes', 'a channel inside the band takes gold out; it does not show when worn')
    return LightOption('design', 'this size or karat has not been measured: the built band tells')


def two_versions(piece: Piece, out_dir, lighter: Piece | None = None, photo=None, corrections: tuple = ()) -> dict:
    """photo: the one piece.camera was fitted on; both versions are searched for holes it does not show (break_through)."""
    out_dir = Path(out_dir)
    std = standard(piece, out_dir, photo, corrections=corrections)
    light, reason = lightweight(piece, std, out_dir, lighter, photo, corrections=corrections)
    rep = {'karat': piece.order.karat, 'colour': piece.order.colour, 'stone': piece.order.stone,
           'standard': std, 'lightweight': light, 'lightweight_reason': reason,
           'lightweight_views': shown_loss.judged(piece), 'estimate_sources': SOURCES}
    (out_dir / 'versions.json').write_text(json.dumps(rep, indent=1, default=str), encoding='utf-8')
    return rep
