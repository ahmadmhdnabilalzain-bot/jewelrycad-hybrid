# Rose-gold fashion ring family: photo → STL playbook

Pairs: rg154, rg158, rg168, rg173, rg180, rg188, rg190, rg193, rg230 (one designer). The per-pair decodes are in `rg<N>.json` and `rg<N>.md`. Scripts are in `scripts_rosegold/` (`measure.py`, `tube_top.py`, `teardrop_180.py`, `wire_gauge.py`, `photo_mask.py`, `crop.py`, `check_photo_scale.py`, `build_pairs.py`).

## 0. What the "photos" are

They are **studio renders of the delivered CAD with stones added**, not photographs. They come in two cameras:
- **viwe4**: top-front view, about 20° out of the ring plane. Used for 154, 158, 168, 173 and 180.
- **viwe2**: 3/4 standing view. Used for 188, 190, 193 and 230.

Each render is auto-framed: the ring fills about 73% of the 2600 px frame whatever its size. **The pixel scale therefore carries no size information.** Scale must come from the ring size.

## 1. Constant across the family (the engine hard-codes these)

| Item | Value | Evidence |
|---|---|---|
| Model size | **ID 17.30 (US 7)** for all 9. The ring size you get replaces this | circle fit, rms ≤ 0.011 |
| Shank thickness | **1.00** at the bottom, all 9 → OD = ID + 2.0 = 19.30 | measured |
| Shank section | Flat inside and outside, 0.10–0.15 edge rounds, no comfort fit | sections |
| Stock half-shank (4/9 files: 173, 190, 193, 230) | Same mesh in each. Width 1.433 at the bottom, reverse taper to 0.84–0.94 under the head; mirrored halves split at x = 0 | 7078 faces in 190/193/230; a closed copy with 7218 faces in 173 |
| Stock tube (4/9) | **OD 2.00, bore 1.20, height 2.153**, bottom flush with the ID, top 1.10 above the OD, round lip. Used as a bezel (173, 190, 230) or cut to 1.774 as a hidden post (193). **No stone seat is cut.** | `tube_top.py` |
| Stones | Never modelled. Seats are holes, cups and prongs only | 9/9 |
| Unions | Never done. Beads, prongs, cups, heads and shanks are overlapping separate shells | 9/9 |
| Metal | 80–137 mm³ ≈ 1.0–1.8 g 14k rose | volumes |

## 2. What varies with the photo, and how to read it

| Photo cue | STL decision | Rule (numbers) |
|---|---|---|
| Thin plain shank, even width | Stock half-shank | w 1.43 → 0.9 |
| Shank widens toward the head | Custom sweep with section scaling | w ×1.2–2.3, t ×1.45–1.6 (168: t 1.01→1.47; 180: 1.28×1.01 → 2.9×1.6) |
| Two bands / crossover / bypass | One sweep plus a 180° copy (168), or stock half plus a custom half bent off-axis (173: +3.6 along the axis) | — |
| Single small stone in a collar | Stock tube Ø2.0 | stone 0.6–0.78 × tube (1.2–1.5) |
| Cluster of 7 | Hex pattern | pitch = stone (+0.05–0.07); cups OD = stone; bores 0.41–0.5 × D; cone to 0.74 D over 0.19 |
| Prong balls | Cylinders | Ø ≈ 0.38 D, tips 0.6–1.0 above the cup rim, shared between neighbours; cluster outer prongs at r ≈ 1.56 D |
| Row of tiny stones | Pavé | stone ≈ 0.75 × band width; pitch D + 0.05; hole 0.44 D; bead pins Ø0.45–0.50 × 0.65–0.86, 2 per gap at ±0.28 |
| Halo | Disc 0.95 thick | OD = centre + 2 × halo stone + 0.2; halo holes on r = (centre + halo)/2 + 0.05; one bead per gap |
| Wire curls or loops | Round-wire sweep | lace/scroll 0.57–0.67; ribbon 0.71–0.79; statement loop 1.07 (≈ shank t) |
| Teardrop/eye cutout on a shoulder | **Blind pocket**, not a hole | depth = shoulder t − 1.0 (180: 0.5 deep, 1.04 floor) |
| Repeated motif (leaves, petals) | Model one, then polar-copy | 154: 3 leaves 2.96 from the centre |

Head envelope: top **2.1–5.1 above the finger** (0.12–0.30 × ID); head footprint ≤ 9.6 × 11.7.

## 3. Scale recovery from one photo

1. Ring size gives the ID, and OD = ID + 2.0. In viwe4 the widest silhouette row equals the max X extent: the OD, or 19.7–19.9 when the shoulders flare (168, 180, 188).
2. Divide head features by that px/mm. Then correct for perspective: features in front of the ring mid-plane read **1.07–1.12× too large** (154 leaves 1.12, 173 plate 1.12, tube 1.09). Features on the mid-plane read 1.00 (168 halo). Small details (prong balls, stone girdles hidden by prongs) read 0.88–0.9×. **Expect ±12%, then snap to the stock sizes** (tube 2.0, stones 0.9/1.0/1.5/1.6/1.75).
3. In viwe2 views, use the stock tube (Ø2.0) or the cup scallops (OD = stone) as the in-plane ruler, not the ellipse.

## 4. Family recipe

1. Ring size → ID. Pick the stock half-shank, or sweep a custom 1.0 t section along the ring circle (scale the section toward the head when the photo shows flare).
2. Classify the head from the photo: tube / cluster / halo / pavé band / wire motif. Generate it from the stone Ø using the rules in §2. Sink settings 0.06–0.21 into the shank top, or use the tube as the joint.
3. Cut seats: through-bores, cones and pavé holes. **Add the tube seat that the designer leaves to the setter**: cone to stone Ø, 0.15 below the lip.
4. Boolean-union everything (manifold3d), weld seams, drop slivers, and keep beads of 0.45–0.67 mm.
5. Do not emit stones. Do not add sprues (none in the family).

## 5. Corrections to earlier notes

- `B_rosegold_rings/notes.md` says 190 and 230 have "no seats". In fact the **Ø2.0 tube is the setting**: the renders show one bezel stone in it. Only the seat cut is missing.
- The 180 teardrops are 0.5 mm blind pockets, not openings.

## Confidence

- **High:** sizing, shank, tube, cups and prongs (measured; stock meshes repeat exactly).
- **Medium:** stone sizes (inferred from holes and cups; the photos agree within ±12%).
- **Low–medium:** freeform sweep paths (158 loop, 188 swirl, 193 leaf, 230 scrolls), since one view cannot pin down a 3D path.
