# Skill: a rough 3D form to one castable body

Tool: `bench.general`. A rough form (GLB, STL, OBJ) and where it stands on the photo go in; one smooth closed gold body
in the photo's frame and size comes out, with how far it lies from the form. The raw form is never delivered: this
rebuilds its surface (walls, finger band, exact bore, subdivision surface).

```python
from bench import clay, general
sketch = clay.load('form.glb')                              # its own units, open edges and all
view = clay.look_from(sketch, (0, 0, 1)); clay.picture(sketch.rough, view).save('view.png')   # read pixels off it
at = clay.pick(sketch.rough, view, clay_px)                 # 4 or more places on the form ...
pose = clay.fit(sketch, cam, at, photo_px, bore_mm, clay.find_hole(sketch, axis))             # ... and on the photo
metal, report = general.general(sketch, pose, bore_mm)      # kind='pendant', 'bracelet' ... without a finger
report['p99_from_sketch_mm'], report['sketch_missed_p99_mm']   # the body's distance from the form, and back
```

`general(..., draft=True)` takes about half the time: look at it and read its distances, then build without it.
A draft is not checked for blemishes and is never delivered or signed off.

A hole, wire or claw that comes out closed or swollen: name it, `general(..., hold=[((x, y, z), radius)])` (mm, piece
frame). Nothing is thickened inside that sphere; the sign-off still judges what is there.

A plain shank: give `shank=(width, thickness)` in mm, read on the photo; where it tapers, samples
`shank=((0, w, t), (30, w, t), (60, w, t), (90, w, t))`, degrees from the bottom. The lower half of the hoop is then the
catalogue's exact band, not the form's surface, with inner corners at its two ends blended (about 2 mm, bore kept round); look at where it meets the head.

A plain polished band, however it was built: declare it on the order, `Order(..., plain_arc_deg=120)` (degrees each side
of the bottom; 180 all round), and the sign-off refuses a ripple over 0.03 mm on it. Hammered, fluted or relief: leave it
out; the report then says ripple was not measured.
Give `plain_section=((0, t), (90, t), (180, t))` too, the thickness meant at degrees from the bottom: a wave longer than
a third of the arc is form, and only this shows it.
A lighter version that takes its gold out from the finger's side: the same order with `opened_back=True`; its bore is then
not judged as plain, its outside still is.

Where the form holds no band round the finger, one is added and `report['remarks']` says so: look at the photo (open
by design: photo wins, say so), and pass those lines to `sign_off(..., remarks=...)` so the sheet says it.

## Use it for
Chunky sculpted solids: a heavy figure or beast head ring, a domed or faceted mass, sections of 1 mm and more.

## Do not use it for
- Wire, filigree, chains, lattices, prongs: trace them (`bench.wires`) or build them exactly. Thin work softens here.
- A round wire shank: the finger band is brought to 1.0 mm and its outside comes out flatter.
- A hollow head over a finger hole far wider than the order: the band it needs is metal the form never had.
- Stones: seats, holes and moving parts are exact CAD, cut after.
- A form you have not compared with the photo: the tool keeps the form's shape, right or wrong.

## When it refuses
`walls of 0.35 mm would add ... most around (x, y, z)`: the form is a sheet or wire there; give it a body first
(`bench.blender.thicken`) or build that part another way. `not the sketch's shape: ... mm2 at (x, y, z)`: look there;
no gate is loosened. A ring takes up to 6 minutes and 6 GB: run one at a time.
