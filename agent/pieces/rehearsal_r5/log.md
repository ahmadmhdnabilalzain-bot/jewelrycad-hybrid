# Log: rehearsal_r5

| minute | step | what |
|---|---|---|
| 0 | start | read agent/README, METHOD, CHECKLIST, JUDGE, skills/units, measuring, museum_views, lessons |
| 2 | read (METHOD 1) | hinged hollow bangle: crown arc, two arms, six lotus collars, two hinges with flower-head pins, four-strand chains a side, box clasp with three red cabochons; stones also seen as red domes on the outer edge |
| 3 | photo cut out | `bench.cutout --coloured`, clean first time |
| 3 | camera (METHOD 2) | flat piece: `camera.facing`, 27.2 px/mm from the stated 80 mm height (71.6 wide against 70 stated) |
| 3 | split | a second agent builds chains and clasp; body in `body.py` |
| 4 | tool trap | pictures need Blender; `render/setup.sh` run at first look (METHOD says so, costs a stop) |
| 4 | built (METHOD 5), body | exact manifold lofts, beads and leaf wires, 5 s a build. No page or tool for a lofted section along a traced centre line: wrote it in `body.py` |
| 8 | first quick_check | 3 refusals in 91 s: detail (turn, edge) and one thin place |
| 10-12 | wrong first choice | detail bar: hulls of balls and ball segment counts read as coarse; long flat section edges could not follow a collar's lobes. Cure: sections resampled evenly, wires and leaf blades as swept skins, 0.066 mm facets. No page says how to model a wire on a skin so that it passes; found by reading `detail_metrics` |
| 12 | trap | a leaf blade over the skin shuts in a tiny pocket; `body.filled` drops them |
| 15 | built, all bodies | `assembly_failures` takes 95 s with the chains; its links had to be declared crown->arm, a pin alone lets an arm slide |
| 18 | compared (METHOD 5) | outline overlap 0.80; photo beside build reads as the same piece; chains thinner and clasp flatter than the photo |
| 19 | second chain/clasp pass | sent back to the second agent; both weights signing off side by side |
| 25 | trap | a kernel out-of-memory kill: two sign-offs (6.6 GB each) and an agent's script side by side on 15 GB. Sign one at a time here |
| 29-34 | wrong first choice | sign-off found flow (solid swelling collars), overlapping arm stones and coarse leaf blades; each found only at the end of a 12 minute run |
| 40 | compared, three readers (round 1) | 0 of 3 pass: collars WRONG (smooth cups, wire outlines), row of stones on the arch EXTRA (it is a grain line in the photo) |
| 42 | round 2 | two tiers of thick leaves, grain line instead of stones, thicker chains, raised clasp frame |
| 48 | signed off (METHOD 6), standard, round 1 files | castable, 70.164 g, nothing failing; flow note names 1 severe mass of 34 |
| 51-58 | trap | thicker chains overlapped; `assembly_failures` says so only after 95 s. Fitted strand depths in a scratch script |
| 55 | wrong tool output | stone plan read "natural ruby": a red stone must be `ruby_cz`, not `ruby`, or the order's zirconia is lost. METHOD shows only `Stone(material='emerald')` |
| 63 | compared, three readers (round 2) | 0 of 3 pass on one main element: collars WRONG (faceted lumps: two tiers of leaves cut into each other). Minors: ball flowers, square tongue. Top stones and band now SAME |
| 63 | quick_check | only thin metal refused (one resin detail 0.02 mm in the arc); 110 s |
| 67-71 | wrong first choice | detail bar again on the new petals: edge p95 0.12-0.16; more stations made it worse. The cure was spacing across the petal (dense where it drops). Found with a scratch script, one element at a time |
| 78 | compared, three readers (round 3) | 0 of 3: one main WRONG left, the collars ("smooth tulip buds", photo has layered narrow leaves with veins); joint flowers WRONG (minor) for two |
| 80 | decision | round 3 is the first full result: sign both weights, then fix at the root, then build once more (22_rehearsal) |
| 100-102 | trap | the container restarted and killed the light sign-off part way; a sign-off keeps no checkpoint, so it starts again |
| 113-133 | root fix + round 4 | `bench.wrapped_leaf` (tool + test), METHOD rows (`ruby_cz`, wrapped leaves), brief_map; collars rebuilt with it. Step 1b (ask for the brief) was never run: it points to the petals page. `test_bench_brief` already fails on the base (ring_halo 30107 characters) |
| 138-142 | compared, three readers (round 4) | 0 of 3: collars WRONG for all three; chains WRONG for one |
| 145 | signed off, round 4 standard | castable, 71.57 g |
| 157 | signed off, round 4 light | castable, 60.427 g. Stopped here: the one rebuild after the root fix is done |
| 157 | cost, the three largest | sign-off runs (8.5 to 13 min each, seven run, one lost and one killed by memory); four invented collar constructions, each judged only by readers; the print-detail bar on hand-built surfaces (wires, leaves, petals), found by trial |
