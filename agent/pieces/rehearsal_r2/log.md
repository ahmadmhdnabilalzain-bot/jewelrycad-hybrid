# rehearsal_r2 log (clock: minute 0 = 20:04:48 UTC, photo on the bench)

- min 0: photo downloaded (first curl gave an empty file: the link is a 302, `curl -L` needed), sha256 matches.
- min 1: read (METHOD step 1): hanging parrot pendant. Elements: top cartouche with round bail, blue enamel collar,
  leaf ornament, three eyes; two belcher chains (side eye -> ring on each wing); two figure-eight links with a small
  oval pearl; parrot: body = one big baroque pearl in a gold mount, neck collar of enamelled feathers, head = a pearl
  with two enamel eyes and the beak; two legs, four-toed feet (two toes seen per foot); perch = blue-striped enamel
  tube with an open cut end; striped enamel tail behind; pear pearl drop on a ring under the perch.
- min 1: no cut stone anywhere on the photo, so no zirconia is set (the order asks zirconia only where cut stones show).
- min 6: needed pictures; Blender missing after `uv sync` (RULES names only that): ran render/setup.sh.
- min 4: the job splits by part; no page says how to split a hand build across sessions/agents: wrote frame.py (one frame, `Parts`).
- min 7: enamel cells: thresholds by hue guessed; first ones cut almost nothing (photo leaves are 0.4 mm). `bench.photo_cells`
  has a mask for black enamel only (`stripe_mask`), none for coloured enamel: wrote one in feathers.py.
- min 8: a domed slab over a traced outline (pearl, mount, collar): `bench.prism` rounds edges only; wrote `Pillow` in body.py.
- min 8: a pearl (baroque, drilled, on its peg): no tool; wrote it from `bench.forms`.
- min 9: hanging group done by a second agent. Repo gaps it named: flat plate with holes and rounded edge, tapered wire
  through 3D points, figure-eight link, drilled pearl, a drape whose end link hooks a ring without cutting it.
- min 9: guessed all depths of the cartouche, chain wire 0.32 / width 1.7, jump ring sizes (not readable from one view).
- min 12: `exact_cells` stops at two webs on the collar's side and only names points: spared two 0.9 mm balls there by hand.
- min 13: trial build without the perch: 4 closed bodies, 168 fills, 55 s. The perch agent is still at work.
- min 14: all parts in; perch agent named: stripe cells on a rod, flat fan slab, oblique tube end, turned pearl: by hand.
- min 1: step "camera": square on, scale from the ordered 73 mm (bench.flat_camera.camera_from_length).
- min 14: step "built": all four part modules in one build.
