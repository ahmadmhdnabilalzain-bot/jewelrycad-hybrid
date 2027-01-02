# Owl met238030: where it stands (2 January 2027)

**Stands.** Signed in both weights in commit 0f2c4b2e (the sign-off in 1afb18d1, piece code 2f37429d): 23.115 g and 20.953 g, nothing failing. The lead saw the
close-ups beside the photo: "read as the same piece". All figures: NOTES.md. Tests on the signed state, bad 0: image_sources, undefined_names, sign_record, gem_fit (43).
`making.yaml` is written and agrees with both signed records by `bench.making.problems` of branch claude/night-how-made (03a808cf); that branch is not merged here, so
its own test file has not been run on it. The hinge's and the catch's sizes in it are the code's stand-ins: measure bought ones.

**Open** (the lead, 2 January: the stone is right; the white band is colour only, its new values go in with the next sign-off)
1. Judges: a fresh one, and judge-2 for the points they raised. Both still to come.
2. Tests: see "Tests" at the foot of handover/night/piece-5.md.
3. The stone against its ring, left eye, measured with circles laid on both pictures (`judge/close_ear_eye.jpg`, lower half; +-0.07 mm):

| mm | photo | ours |
|---|---|---|
| outer plain ring, outside | 14.4 | 14.35 |
| stone, as far as it is seen | 7.93 | 7.49 |
| stone to ring | 0.551 | 0.522 |
| dark middle | 5.57 | 5.13 |
| inner white band, width | 0.49 | 0.88 |

   The stone itself is right (8.0 mm); our shells lie about 0.25 mm further over it all round than the photo's. Two separate mends:
   - **White band: colour only.** `render/library.py`, "banded_agate", `rings`: dark middle to 0.695 (now 0.655 is white), white to 0.815 (now 0.835), brown line 0.825 to 0.885
     (now 0.848 to 0.880). The metal stays as it is; whether the sign-off's record must be made again was not looked at. Renew the pictures.
   - **More stone to be seen: gold.** `frill()` in build.py: LIP, SHELL_BACK, SHELL_OUT, CUPS, and the plain low edge under the shells. The edge must stay inside the stone's outline all
     round (at least 2 % of its width, `bench.lean`) and the shells' walls at 0.40 for wax, so only a part of the 0.25 can be won. Then sign again (50 min).
4. Loose feathers, lower right: about 0.5 mm further out than the photo at one place, near photo pixel (2659, 1895).
5. Not tried on metal: the bend of the two lips (24 % stretch, by formula).

**Commands** (tools in handover/night/piece-5-tools, paths in them point to a scratch folder S: change it; photo from photo.yaml's url into S/photos)
- build both weights to a file: `.venv/bin/python -P owl2/full.py standard` and `light`, 100 s each
- quick checks: `owl2/five.py`, `owl2/set.py`, `owl2/walls.py`, `owl2/near.py`, `owl2/bowl.py`, `owl2/loss.py`, 1 to 5 min each
- sign: `.venv/bin/python -P tools/sign_record.py sign met238030=DP-12990-011.jpg`, 50 min, alone, in the background
- papers after signing: `owl2/papers2.py ear|beak|feathers|sheet`, `owl2/papersl.py`, `owl2/pics.py`, `owl2/backpic2.py cast|set|join`, one at a time

**Traps**
- One heavy run at a time: 16 GB; two at once were killed for lack of memory.
- The remarks may not say "parts": the sign-off reads it as a piece cast in parts and refuses.
- The wax wall reads 0.405 and 0.412 against 0.40. Any thinner shell, lip or rope closes the wax route, and no other route is open.
- Filling the nooks of the ropes with gold only moves the slits elsewhere; the lead said to stop that.
- NOTES says 0.54 for the bowl's thinnest place (signed files), the sheet 0.53 / 0.52 (the build before).
