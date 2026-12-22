# rehearsal_r3: clock starts 20:27 UTC (photo on the bench); minute = minutes since then

| Minute | Step / stop | What I needed, what I did instead |
|---|---|---|
| 0 | start | read agent/README, METHOD, CHECKLIST, KNOWLEDGE, JUDGE, skills |
| 3 | read (METHOD 1) done | pair of hoops: domes in rows, two dome collars, granulated bulb, end disc with wire and beaded rim |
| 4 | guess: wearing | original has no post (museum back and gap unseen). Decided: bought friction post on the back face near the top |
| 5 | guess: depth | only height x width given; section depth solved from the two views |
| 6 | wrote code a tool should do | `views.fit_views` needs named fixed places; dome rows round a hoop have none. Wrote own least-squares fit of hoop + both cameras in scratch |
| 8 | camera (METHOD 2) done | both earrings as two views of one shape, mean miss 3 px |
| 8 | built (METHOD 5), first full look | hoop, domes, granules, disc: reads as the piece |
| 9 | wrong first choice | a back post showed in the photo view as EXTRA. Changed to a hinged post across a gap hidden behind the disc; hinge and pin modelled in scratch code: the bench has no hinged-hoop closure for a sculpted tube (`cad/earring_hoop` is for flat bands) |
| 9 | photo not cut out | no tool cuts a plain dark background; thresholded on colour strength in scratch |
| 10 | trap | `forms.mesh` refuses a coarse step over 0.098 mm: a sizing build cannot be quick |
| 15 | first sign-off: one FAIL | detail "turn p95 16 deg > 5": manifold spheres of the disc's beads at 20 segments. No page says how many segments a ball or capsule needs; measured with `detail_metrics` by hand |
| 23 | FIRST FULL RESULT: standard and light both castable | pair 17.86 g / 11.20 g (18k, volume x density) |
| 25 | packed for the judges (round 1), three fresh readers | |
