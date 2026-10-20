"""Writes analysis/pairs/rg<N>.json + rg<N>.md for the rose-gold family.
Numbers come from m_<N>.json (measure.py), tube_top.py, teardrop_180.py, wire_gauge.py,
check_photo_scale.py and the verified parts of analysis/B_rosegold_rings/notes.md."""
import json, pathlib
OUT = pathlib.Path(__file__).resolve().parents[1]

ID, OD = 17.30, 19.30
VIEW4 = ("viwe4 = top-front studio render: camera looks down onto the head, about 20 deg out of the ring plane "
         "(band ellipse minor/major ~0.35); head faces the camera; perspective, so head features in front of the "
         "ring mid-plane read up to ~1.12x larger than the OD-based scale")
VIEW2 = ("viwe2 = 3/4 perspective render: ring standing, shank seen as a tall ellipse, head at the top seen from the "
         "front-left and above; the far side of the head is foreshortened")
LIGHT = ("CAD render (not a photograph) of this same model with stones added: rose-gold metal, high-key studio "
         "reflections, transparent background (alpha) with a soft ground shadow")

STD_SHANK = {"photo": "thin plain shank, flat top, even width", "stl": "standard stock half-shank mesh, mirrored "
             "(x>=0 / x<=0), open at x=0 (280 sliver end-cap shells); flat-flat section, 0.10-0.15 edge rounds",
             "dims_mm": {"ID": ID, "OD": OD, "t": 1.00, "w_bottom": 1.433, "w_under_head": "0.84-0.94"}, "count": 2}
TUBE = {"dims_mm": {"OD": 2.00, "bore": 1.20, "height": 2.153, "z": [8.603, 10.756], "top_above_OD": 1.10,
                    "lip": "full round, fillet ~0.12-0.15 each side, flat land r 0.75-0.85"}}

P = {}
P["rg154"] = dict(stl="1 (154).stl", photo_file="1-154-@R-viwe4.png", view=VIEW4,
 visible="split shank (upper pave band + lower plain band), 3 open rhombus leaves, 1 centre stone with 3 prongs, 11 pave stones with bead grain",
 occluded="back of the shank; 2 of 13 pave seats sit under the leaves; underside of the leaves; how band B joins band A",
 anchors=["band A width (1.20) is the most reliable: it sits in the same plane as the OD row",
          "pave stone ~0.9 (pitch 0.95) = 0.75 x band A width", "OD row = 19.30 (bbox X)"],
 props={"band_A_w/ID": 0.069, "band_B_max_w/ID": 0.174, "pave_stone/bandA_w": 0.75, "centre_stone/ID": 0.101,
        "leaf_span_X/ID": 0.43, "leaf_rhombus 4.1x4.8 / ID": "0.24 x 0.28", "head_top_above_finger/ID": 0.188},
 photo_check="leaf span 8.27 vs 7.40 and centre stone 1.94 vs 1.75: both read 1.11-1.12x (the head is in front of the OD plane)",
 feats=[
  {"photo": "upper band with a row of small stones", "stl": "band A: closed full ring sweep 1.20 w x 1.00 t (29,460 faces); 13 through-holes Ø0.40 on the centre line at 0.93-0.97 pitch", "dims_mm": {"w": 1.20, "t": 1.00, "hole": 0.40, "pitch": 0.95}, "count": 1},
  {"photo": "grain beads around each pave stone", "stl": "separate closed vertical pins in 2 rails ±0.27-0.29 off the stone line, 2 per gap (4 shared per stone), overlap the band, not unioned", "dims_mm": {"d": 0.45, "h": 0.84}, "count": 28},
  {"photo": "lower plain band sweeping up to the motif", "stl": "band B: open shell on -X side only, 1.6 -> 3.0 wide, 1.00 t, merges with band A at the bottom", "dims_mm": {"w": "1.6-3.0", "t": 1.00}, "count": 1},
  {"photo": "3 rhombus leaves with rhombus windows", "stl": "3 identical closed extrusions (4.1 x 4.8, 1.93 tall), rotated copies at 0/90/180 deg around the centre, centres 2.96 from it", "dims_mm": {"ext": [4.1, 4.8, 1.93], "offset": 2.96}, "count": 3},
  {"photo": "centre round stone, 3 prongs", "stl": "seat cup OD 1.86 (bore Ø1.25, 1.6 tall, open mesh) + 3 prongs Ø0.645 x 2.63 at r 1.08, 120 deg", "dims_mm": {"stone": "~1.75", "cup_OD": 1.86, "prong_d": 0.645, "prong_h": 2.63}, "count": 1}],
 hidden=["13 pave seats (photo shows 11): rule = fill the whole band arc, even under overlays",
         "seat through-holes Ø0.40 = 0.44 x stone",
         "beads are pins 0.84 tall, sunk ~0.4 into a 1.0 band",
         "band B is only a half ring (open shell); joint to band A is a plain overlap at the bottom",
         "1051 zero-area sliver shells; prongs and cup are open meshes"],
 diffs=["stones not modelled (12 visible in photo)", "2 pave seats hidden under leaves still exist",
        "photo's polish/edge highlights come from 0.10 edge rounds, not extra geometry"],
 recipe=["Circle ID 17.30; sweep 1.20 x 1.00 rectangle (0.1 rounds) -> band A",
         "Sweep a second profile 1.6->3.0 w along a half-circle path on -X -> band B, overlap at bottom",
         "Draw a rhombus with an offset inner rhombus, extrude 1.93 -> leaf; polar-copy 3 (skip the 4th quadrant)",
         "Centre: revolve the seat cup (OD = stone + 0.1) and add 3 cylinder prongs at r = 0.62 x stone",
         "Array 13 hole cutters Ø0.40 along band A at pitch 0.95; boolean-subtract",
         "Array 28 bead pins Ø0.45 x 0.84 in two rails ±0.28 off the line; union",
         "Union all (designer did not; engine must)"],
 rules=["pave band: stone ≈ 0.75 x band width, pitch = stone + 0.05, hole 0.44 x stone, beads 0.5 x stone at ±0.31 x stone",
        "repeated motif = one modelled leaf + polar copies, centres at 0.17 x ID from the head centre"],
 conf="High for shank/pave numbers (measured, rms 0.000); medium for stone sizes (inferred from cups/holes, photo agrees within 11 %)")

P["rg158"] = dict(stl="1 (158).stl", photo_file="1-158-@R-viwe4.png", view=VIEW4,
 visible="flat band on both sides; a round-wire heart-like loop with a pointed V; a pave ribbon with 6 graduated stones that dives under the band",
 occluded="where the ribbon tucks under the band; back of the shank; the bead count under the stones",
 anchors=["band width 1.61 (bottom) is the anchor", "graduated stones 0.9-1.3"],
 props={"band_w/ID": 0.093, "loop_wire/band_w": 0.49, "loop_span_X/ID": 0.53, "ribbon_stone_max/band_w": 0.8, "head_top_above_finger/ID": 0.131},
 photo_check="front view; no separate px check (no circular feature in the head plane)",
 feats=[
  {"photo": "flat band", "stl": "two closed half-shanks, asymmetric (+X 9.9 x 7.85 incl. a ribbon, -X 9.65 x 5.09), 1.61 w x 1.00 t, rising to 1.37-2.0 t where the ribbons merge", "dims_mm": {"w": 1.61, "t": 1.00}, "count": 2},
  {"photo": "thin round-wire loop with V point", "stl": "closed swept round/ribbon wire, equivalent d 0.79", "dims_mm": {"ext": [9.22, 8.24, 2.76], "d_eq": 0.79}, "count": 1},
  {"photo": "pave ribbon, 6 graduated stones", "stl": "closed swept ribbon (d_eq 0.71) with seat holes Ø0.44-0.65; 12 beads", "dims_mm": {"ext": [6.59, 3.69, 3.32], "hole": "0.44-0.65", "bead": "Ø0.50 x 0.86"}, "count": 1}],
 hidden=["all 16 shells are closed (the only fully closed file in the family)",
         "12 beads = 2 x 5 inner gaps + 2 end beads",
         "holes 0.44-0.65 scale with the graduated stones (~0.5 x D)"],
 diffs=["no stones", "ribbon and band overlap as separate shells (no union)"],
 recipe=["Sweep 1.61 x 1.00 band on ID 17.30 as two halves",
         "Sweep the round loop wire (Ø~0.8) along a 3D heart/V path that rides above the top of the band",
         "Sweep a ribbon along an S path that passes over and under the band",
         "Array graduated seat holes along the ribbon (Ø = 0.5 x stone), cut; add 2 beads per gap",
         "Union"],
 rules=["graduated pave: hole and pitch scale with each stone; beads constant Ø0.50",
        "decorative wire over a plain band: 0.5 x band width"],
 conf="Medium: the ribbon and loop are freeform sweeps; the paths can only be approximated from one view")

P["rg168"] = dict(stl="1 (168).stl", photo_file="1-168-@R-viwe4.png", view=VIEW4,
 visible="twisted crossover shank opening into an almond 'eye'; round halo cluster (1 centre + 10 halo stones) with small claws on the rim",
 occluded="the underside of the halo plate (holes); how the two shanks cross behind the eye",
 anchors=["halo plate OD 4.07 is centred on the ring mid-plane and reads 1.00x", "band width 1.60"],
 props={"halo_OD/ID": 0.235, "halo_OD/band_w": 2.54, "centre_stone/halo_OD": 0.49, "halo_stone/halo_OD": 0.23, "shoulder_t/bottom_t": 1.45, "head_top_above_finger/ID": 0.138},
 photo_check="halo plate 4.05 vs 4.07 (1.00); halo stone 1.06 vs hole-inferred 0.95; centre stone visible 1.62 vs seat hole 1.82",
 feats=[
  {"photo": "twisted crossover band", "stl": "two identical closed shank shells (8,766 faces), one the 180-deg copy of the other, crossing; 1.60 w x 1.01 t at the bottom -> 1.47 t at the shoulders; 30 mm³ overlap", "dims_mm": {"w": 1.60, "t": "1.01-1.47", "shoulder_X": 19.72}, "count": 2},
  {"photo": "round halo cluster", "stl": "closed disc 4.07 x 0.95 (23,268 faces) with centre hole Ø1.82 and 10 holes Ø0.432 on r 1.50 (36 deg)", "dims_mm": {"OD": 4.07, "t": 0.95, "centre_hole": 1.82, "halo_hole": 0.432, "halo_r": 1.50}, "count": 1},
  {"photo": "small claws between halo stones", "stl": "10 bead/claw pins on r 1.87 between halo seats", "dims_mm": {"d": "0.45-0.64", "h": 0.647}, "count": 10}],
 hidden=["seat holes (centre 0.91 x stone, halo 0.45 x stone)", "the plate is 0.95 thick and sits on the crossing shanks at z 9.59-10.54 (no separate gallery)",
         "beads 0.45-0.67 mm look like debris to a naive filter"],
 diffs=["no stones; the centre stone appears as a large hole only", "claws in the photo are the 10 beads"],
 recipe=["Sweep the 1.60 x 1.01 band along a path that leaves the ring plane by ±0.8 at the head (twist), thickening to 1.47",
         "Rotate-copy the shank 180 deg about Z so the two cross and form the eye",
         "Cylinder disc Ø4.07 x 0.95 at the head centre; cut Ø1.82 centre hole; polar-array 10 Ø0.43 holes on r 1.50",
         "Polar-array 10 bead pins on r 1.87, offset 18 deg from the holes", "Union"],
 rules=["halo plate OD = centre stone + 2 x halo stone + 0.2", "halo ring radius = (centre + halo stone)/2 + 0.05",
        "one sweep + 180-deg copy makes any crossover/twist shank"],
 conf="High for plate/holes; medium for the stone sizes")

P["rg173"] = dict(stl="1 (173).stl", photo_file="1-173-@R-viwe4.png", view=VIEW4,
 visible="thin shank whose ends bypass; one end carries a round 7-stone cluster plate, the other a single bezel stone just in front",
 occluded="underside of the plate (holes, 3 layers); the link between bezel and plate",
 anchors=["bezel tube OD 2.00 (stock part) is the best anchor in the head",
          "OD row 19.30"],
 props={"plate_OD/ID": 0.263, "plate_OD/tube_OD": 2.28, "cluster_stone/plate_OD": 0.22, "plate_offset_along_axis/ID": 0.21, "head_top_above_finger/ID": 0.184},
 photo_check="plate 5.11 vs 4.55 and tube 2.18 vs 2.00: 1.09-1.12x (the plate is 3.6 mm toward the camera)",
 feats=[
  STD_SHANK | {"count": 1},
  {"photo": "shank end rising to the cluster", "stl": "closed +X half-shank variant (9.66 x 3.90) bending 3.6 toward +Y to carry the plate", "dims_mm": {"w": "1.43 -> ~1.0", "t": 1.00}, "count": 1},
  {"photo": "round cluster with rim", "stl": "3 stacked open shells: rim OD 4.55 / ID 3.55 plus seat plate; 7 seat holes Ø0.56-0.575, c-c 1.07", "dims_mm": {"OD": 4.55, "rim_ID": 3.55, "hole": 0.57, "pitch": 1.07, "z": [8.4, 11.0]}, "count": 1},
  {"photo": "prong tips between stones", "stl": "12 closed pins: 6 inner Ø0.53-0.55, 6 outer Ø0.58-0.6", "dims_mm": {"h": 1.06}, "count": 12},
  {"photo": "single bezel stone", "stl": "stock tube Ø2.0 / 1.2 bore, no seat cut, centre (0,0) flush with the finger hole", **TUBE, "count": 1},
  {"photo": "short neck between bezel and plate", "stl": "closed lens-shaped bridge 0.86 x 1.79 x 0.80", "dims_mm": {"ext": [0.86, 1.79, 0.80]}, "count": 1}],
 hidden=["bezel tube runs from the finger hole (z 8.60) through the shank; its bore is a light/clean-out hole",
         "no stone seat cut in the tube: bore 1.20 < stone ~1.4, the setter cuts it",
         "the -X half is the shared stock half-shank; the +X half is a custom variant"],
 diffs=["no stones", "seat in the bezel not cut", "plate made of 3 open shells (needs repair)"],
 recipe=["Place stock half-shank on -X; sweep a custom +X half that bends +3.6 along the axis to the plate",
         "Insert stock tube Ø2.0/1.2 at the top centre, bottom flush with ID",
         "Revolve the rimmed plate (OD 4.55, rim 0.5); hex-array 7 holes Ø0.57 at 1.07",
         "Place 12 prong pins on the hex gaps", "Bridge tube to plate with a small lofted lens", "Union"],
 rules=["7-stone hex cluster: pitch = stone + 0.07; plate OD = 3 x pitch + 1.3; holes 0.55 x stone",
        "bypass shank: one stock half + one custom half carrying the motif off-axis"],
 conf="High for the tube/shank (identical mesh across 4 files); medium for the plate (open shells)")

P["rg180"] = dict(stl="1 (180).stl", photo_file="1-180-@R-viwe4.png", view=VIEW4,
 visible="tapered shank widening to the shoulders with a teardrop cut each side; 7-stone flower with 12 ball prongs",
 occluded="gallery under the flower; depth of the teardrops (look like through-holes)",
 anchors=["stones 1.5-1.6 across a 2.9 shoulder", "shoulder X extent 19.70 (wider than OD)"],
 props={"stone/shoulder_w": 0.52, "flower_span/ID": 0.30, "shoulder_w/bottom_w": 2.27, "shoulder_t/bottom_t": 1.58, "teardrop_len/ID": 0.15, "head_top_above_finger/ID": 0.20},
 photo_check="centre stone 1.59 vs 1.60 (1.00), petal 1.59 vs 1.49 (1.07), prong ball 0.51 vs 0.585 (0.88)",
 feats=[
  {"photo": "tapered shank", "stl": "two overlapping open skins per side (inner liner 0.33 t, outer 0.78 t, 0.1 overlap); 1.28 w x 1.01 t bottom -> 2.9 w x 1.6 t at 165 deg", "dims_mm": {"w": "1.28 -> 2.90", "t": "1.01 -> 1.60"}, "count": 2},
  {"photo": "teardrop opening on each shoulder", "stl": "BLIND pocket in the outer skin, 150-165 deg, about 2.6 long x ≤1.2 wide, 0.5 deep; floor at r 9.69 (1.04 metal left)", "dims_mm": {"len": 2.6, "w": 1.2, "depth": 0.5, "floor": 1.04}, "count": 2},
  {"photo": "7-stone flower", "stl": "7 revolved seat cups: 6 OD 1.485 + centre OD 1.60; bore Ø0.62; cone to Ø1.10 over 0.19; height 1.22", "dims_mm": {"cup_OD": [1.485, 1.60], "bore": 0.62}, "count": 7},
  {"photo": "12 ball prongs", "stl": "cylinders Ø0.585 x 2.08: 6 shared inner on r 0.88, 6 outer on r 2.34; top 0.85 above the cup rim", "dims_mm": {"d": 0.585, "h": 2.08}, "count": 12}],
 hidden=["8-piece gallery under the cups (1.35 x 1.48 x 1.13 blocks)", "cups and prongs sink 0.21 into the shank top",
         "teardrops are pockets, not holes: the 1.0 shank floor is kept", "cup through-bores 0.41 x stone"],
 diffs=["no stones", "teardrops look open in the render but are blind"],
 recipe=["Sweep a 1.01 x 1.28 section on ID 17.30, scaling to 1.6 x 2.9 at ±15 deg from the top",
         "Cut a teardrop pocket 0.5 deep into each shoulder (project the outline radially, offset inward 0.5)",
         "Revolve one cup; place the centre cup and polar-array 6 cups at pitch = stone",
         "Place 6 inner prongs at the triple points and 6 outer at r 2.34; sink all 0.21 into the shank",
         "Add the gallery blocks under the cups", "Union"],
 rules=["flower cluster: centre-to-petal = stone (1.5); outer prong r = 1.56 x stone", "shoulder cutouts = blind pockets, depth = shoulder t - 1.0",
        "flared shank: width x2.3, thickness x1.6 from bottom to the head"],
 conf="High (prong/cup dimensions repeat exactly); pocket depth from ray casts at 0.5 deg / 0.05 mm")

P["rg188"] = dict(stl="1 (188).stl", photo_file="1-188-@R-viwe2.png", view=VIEW2,
 visible="thin shank; a crescent/swirl ledge wrapping a 7-stone cluster with tall scalloped cup walls and prong tips",
 occluded="the far half of the cluster; the inside of the swirl; how the shanks join under the head",
 anchors=["cup diameter = stone diameter (1.47) seen side-on as scallops", "shank ellipse major axis ≈ OD 19.3"],
 props={"cluster_span/ID": 0.26, "stone/band_w": 1.02, "swirl_height/ID": 0.18, "head_top_above_finger/ID": 0.188},
 photo_check="3/4 view; no direct px check (perspective); scallop count 3-4 visible matches 6+1 cups",
 feats=[
  {"photo": "thin shank", "stl": "two open half-shanks, asymmetric, 1.44 w x 1.02 t bottom -> 1.68 t at the shoulders", "dims_mm": {"w": 1.44, "t": "1.02-1.68"}, "count": 2},
  {"photo": "crescent swirl ledge", "stl": "closed swept ribbon 5.67 x 7.87 x 3.09, d_eq 1.26", "dims_mm": {"ext": [5.67, 7.87, 3.09]}, "count": 1},
  {"photo": "7 stones", "stl": "7 revolved cups: 6 OD 1.466 (bore 0.606, cone to 1.09) + centre OD 1.68 (bore 0.82, cone to 1.30); heights 1.36 / 0.96", "dims_mm": {"cup_OD": [1.466, 1.68]}, "count": 7},
  {"photo": "prong tips", "stl": "6 cylinders Ø0.62 x 2.31, 0.97 above the rims, shared between cups", "dims_mm": {"d": 0.62, "h": 2.31}, "count": 6}],
 hidden=["cup bases sink 0.06 into the shank", "through-bores 0.41-0.49 x stone", "132 sliver shells"],
 diffs=["no stones"],
 recipe=["Sweep the 1.44 x 1.02 shank, thickening to 1.68 under the head", "Sweep a crescent ribbon around the head",
         "Revolve cups; hex-place 6 around the centre; sink 0.06", "Place 6 shared prongs", "Union"],
 rules=["tall cups (1.36) give the scalloped side wall seen in 3/4 views", "centre stone 1.15 x petal stone"],
 conf="Medium: the swirl path is freeform and half hidden in this view")

P["rg190"] = dict(stl="1 (190).stl", photo_file="1-190-@R-viwe2.png", view=VIEW2,
 visible="thin plain shank; two interlaced round-wire loops standing 4 mm above the shank; one small bezel stone at the top of the shank; a tiny ball near it",
 occluded="the back loop; where the loops join the shank",
 anchors=["bezel tube Ø2.00 (stock) and the stone ~0.75 x tube", "shank width 0.94 under the head"],
 props={"tube_OD/shank_w_head": 2.13, "stone/tube_OD": 0.78, "loop_height_above_OD/ID": 0.24, "loop_wire/shank_t": 1.07, "head_top_above_finger/ID": 0.297},
 photo_check="stone/tube = 140/180 px = 0.78 -> stone ≈ 1.5 in a Ø2.0 tube",
 feats=[STD_SHANK,
  {"photo": "bezel stone at the top of the shank", "stl": "stock tube, no seat cut", **TUBE, "count": 1},
  {"photo": "two interlaced loops + ball end", "stl": "one closed swept round-wire solid, d_eq 1.07", "dims_mm": {"ext": [8.34, 6.77, 6.25], "d_eq": 1.07}, "count": 1}],
 hidden=["tube bottom flush with the finger hole; bore 1.2 open both ends", "shank bar (0.88-0.94) crosses the tube bore",
         "the stone seat was left for the setter (bore 1.2 < stone 1.5)"],
 diffs=["no stone", "no seat in the tube (earlier notes said 'no seats': the tube IS the setting)"],
 recipe=["Place the stock half-shank pair", "Insert stock tube Ø2.0/1.2 at the top centre", "Sweep Ø1.07 wire along a 3D double-loop path, end in a ball", "Union"],
 rules=["single small stone on a thin shank = stock Ø2.0 tube, 1.1 above OD", "statement wire ≈ shank thickness (1.0-1.1)"],
 conf="High for the tube/shank; medium for the loop path")

P["rg193"] = dict(stl="1 (193).stl", photo_file="1-193-@R-viwe2.png", view=VIEW2,
 visible="thin shank; a fan/ginkgo-leaf frame with an open honeycomb lattice and a 7-stone hex cluster; a short post under the leaf",
 occluded="the underside of the gallery; the post's full length",
 anchors=["cluster stones 1.6 (cup OD); post Ø2.00 visible under the leaf", "shank ellipse major axis ≈ OD 19.3"],
 props={"leaf_span_axis/ID": 0.67, "leaf_span_X/ID": 0.56, "cluster_stone/ID": 0.092, "frame_wire/shank_w_head": 0.65, "head_top_above_finger/ID": 0.275},
 photo_check="3/4 view; leaf spans about 0.6 of the shank ellipse width, consistent with 9.6-11.7 vs 19.3",
 feats=[STD_SHANK,
  {"photo": "post under the leaf", "stl": "stock tube shortened to 1.774 (top 10.385), hidden under the head", "dims_mm": {"OD": 2.0, "bore": 1.2, "h": 1.774}, "count": 1},
  {"photo": "leaf frame", "stl": "closed swept outline wire, d_eq 0.57", "dims_mm": {"ext": [9.63, 11.67, 2.39], "d_eq": 0.57}, "count": 1},
  {"photo": "honeycomb lattice", "stl": "closed hex-cell gallery about 1.0 thick, d_eq 0.64, plus 2 side links 2.11 x 3.21", "dims_mm": {"ext": [7.71, 9.17, 2.9]}, "count": 1},
  {"photo": "7-stone cluster", "stl": "7 cups OD 1.57-1.61, bores 0.49-0.52", "dims_mm": {"cup_OD": 1.6, "bore": 0.5}, "count": 7},
  {"photo": "prongs", "stl": "18 waisted pins Ø0.55-0.57 (0.72 at the ends), 1.90-1.94 tall", "dims_mm": {"d": 0.56, "h": 1.92}, "count": 18}],
 hidden=["the stock tube is reused as a hidden post (cut to 1.774)", "lattice is the gallery under the cluster"],
 diffs=["no stones"],
 recipe=["Stock half-shank pair + stock tube cut to 1.774", "Sweep the leaf outline wire Ø0.57 along a fan path curved to the finger",
         "Build the hex lattice as swept wires inside the outline", "Revolve cups; hex-array 7; place 18 prongs", "Union"],
 rules=["the head can be wider along the ring axis than the band (11.7 vs 1.43)", "lattice wire 0.57-0.64 ≈ 0.4 x stone"],
 conf="Medium-high")

P["rg230"] = dict(stl="1 (230).stl", photo_file="1-230-@R-viwe2.png", view=VIEW2,
 visible="thin shank; flat filigree of 5 scroll curls with ball ends lying on top of the shank; one small bezel stone at the centre",
 occluded="the scrolls behind the bezel; the contact points with the shank",
 anchors=["bezel tube Ø2.00; stone ≈ 0.61 x tube", "scroll wire ≈ 0.67"],
 props={"scroll_span_X/ID": 0.52, "scroll_wire/shank_w_head": 0.71, "stone/tube_OD": 0.61, "head_top_above_finger/ID": 0.122},
 photo_check="stone/tube = 140/230 px = 0.61 -> stone ≈ 1.2",
 feats=[STD_SHANK,
  {"photo": "bezel stone", "stl": "stock tube, no seat cut; also the highest point of the ring", **TUBE, "count": 1},
  {"photo": "5 scroll curls with ball ends", "stl": "5 closed swept round wires d_eq 0.66-0.67, 1.2-1.5 tall, one drops 2.95 onto the shank side", "dims_mm": {"d": 0.67}, "count": 5}],
 hidden=["tube bottom flush with the finger hole", "scrolls only touch the shank and tube (overlap, no union)"],
 diffs=["no stone", "no seat cut in the tube"],
 recipe=["Stock half-shank pair + stock tube", "Sweep Ø0.67 wire along 5 spiral paths, add Ø~0.9 ball ends", "Lay them on the shank top so they overlap ≥0.1", "Union"],
 rules=["filigree scrolls: wire 0.67, ball ends, overlap onto the shank"],
 conf="High for the tube/shank; medium for the scroll paths")

for pid, d in P.items():
    j = {"pair_id": pid, "stl": d["stl"], "photo_file": d["photo_file"],
         "photo": {"viewpoint": d["view"], "lighting": LIGHT, "visible": d["visible"], "occluded_or_ambiguous": d["occluded"]},
         "scale_anchoring": {"anchors": d["anchors"], "proportions": d["props"], "photo_check": d["photo_check"],
                             "mm_recovery": f"ring size -> ID (here {ID}, US 7); OD = ID + 2 x 1.00; scale the photo by OD (or band width), then correct head features by 0.89-1.0 for perspective"},
         "visible_features": d["feats"], "hidden_construction": d["hidden"], "photo_vs_stl_differences": d["diffs"],
         "recipe": d["recipe"], "generalisable_rules": d["rules"], "confidence": d["conf"]}
    (OUT / f"{pid}.json").write_text(json.dumps(j, indent=1, ensure_ascii=False), encoding="utf-8")
    md = [f"# {pid}: {d['stl']} <- {d['photo_file']}", "",
          f"**Photo.** {d['view']}. {LIGHT}. Visible: {d['visible']}. Hidden: {d['occluded']}.", "",
          "**Scale.** " + "; ".join(d["anchors"]) + ". Proportions: " + ", ".join(f"{k} = {v}" for k, v in d["props"].items()) + f". Photo check: {d['photo_check']}.", "",
          "**Visible features**", ""] + [f"- {f['photo']} → {f['stl']} (×{f['count']}) {json.dumps(f.get('dims_mm', {}), ensure_ascii=False)}" for f in d["feats"]] + [
          "", "**Hidden construction**", ""] + [f"- {h}" for h in d["hidden"]] + [
          "", "**Photo vs STL**", ""] + [f"- {x}" for x in d["diffs"]] + [
          "", "**Recipe**", ""] + [f"{i}. {s}" for i, s in enumerate(d["recipe"], 1)] + [
          "", "**Rules**", ""] + [f"- {r}" for r in d["rules"]] + ["", f"**Confidence.** {d['conf']}", ""]
    (OUT / f"{pid}.md").write_text("\n".join(md), encoding="utf-8")
print("wrote", len(P), "pairs to", OUT)
