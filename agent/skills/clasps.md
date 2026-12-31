# Clasps, earring backs and whole bracelets

Call these; do not model a clasp or a back by hand. A joint is built shut, in its own frame: ±Y is the pull, +Z the front
(`joints/base.py`). Move it with `.placed(3x4 matrix)`, then `host = joint.fuse(host, 'a')` for each side: it raises when
the half does not touch its host. Bought bodies are in `joint.bought`; say them in the remarks.

Every closure of a piece worn closed is declared (`model.Piece.closures=[model.Closure(..)]`, `bench/closure.py`): what holds it shut and how it opens. The sign-off measures the bite on the last mesh and refuses none, less than 0.1 mm (polishing), more than the spring gives, a pin that cannot be put in, and two sides that are one solid.

## Joints

```python
import joints as J

box = J.box_clasp(width=6.0, karat=18, safety=True)    # cast box and V-spring tongue, bought safety lever
J.verify(box)                                          # raises what is wrong
assert J.safety_failures(box) == []
fold = J.fold_clasp(width=9.0, karat=18)               # watch-band cover on a bought pin
ring = J.jump_ring(karat=18)                           # two cast eyes and the ring between them
ends = J.clasp_loops('lobster 10.25', karat=18)        # cast end loops for a bought lobster or spring ring
lever = J.lever_back(karat=18, size='medium')          # side a is cast on top of the drop, the lever is bought
omega = J.omega_back(karat=18, size='medium')          # seat cast on the back face (z = 0), post and clip bought
```

The fold clasp's cover swing is not checked by `J.verify`; look at it in `joint.release`.

## Catches and other worn parts

Each is proven only in the sizes shown and refuses others with what to change. A C size: ask the caster.

```python
import joints as J
from joints import catches, worn
from bench import pearls

t = catches.toggle(ring_id=9.0)            # ring inside 6 to 14; the bar is 1.8 x that unless given
assert catches.failures(t) == []           # clasps here are checked by catches.failures, not J.verify
h = catches.hook_clasp(wire=1.6)           # wire 1.2 to 2.2; refused if a tug would open it (as cast: 2.2 only)
# necklace only: a bracelet takes a toggle or a bought clasp; on='bracelet', in_photo=True only if the photo shows a hook
s = catches.s_clasp(wire=1.6)              # one end squeezed shut at the bench, the other a hook
assert catches.failures(h) == [] and catches.failures(s) == []
m = catches.magnetic_clasp('D41-N52')      # or 'D32'; ONLY if the photo shows one or the customer asks
assert catches.failures(m) == []

clip = worn.clip_back(lobe=2.5)            # ear not pierced, lobe 1.5 to 3.5; z = 0 is the earring's back; spring bought
J.verify(clip)
loop = worn.slide_loop(4.0, 1.5)           # slide pendant: the chain's width (1 to 8) and thickness (0.8 to 4)
assert worn.slide_failures(loop) == []
bead = worn.charm_bead(od=10.0, bore=4.5)  # .solid; bore 4.0 to 5.5, hole along Y; decorate outside od
stop = worn.stopper_bead(chain_d=3.0)      # the same bead with a bought silicone ring that grips
assert worn.insert_failures(stop) == []
guard = worn.ring_guard(bore=17.35, sizes_down=1.0, band_width=2.5)   # .solid, add to the ring; 0.75 to 3 sizes
p = pearls.drilled_pearl(8.0, at=(0, 0, 0))     # half-drilled pearl: casting += pearls.cup(p) and p.peg
```

A clip back and a gimmel turn on a pin of drawn wire in a drilled hole, never on a cast gap.

Every bought part keeps out of the gold, and the sign-off measures it by solids (`finish.bought_problems`): a chain or
jump ring needs an open eye to pass through, a post a hole or a flat face to stand on, a pearl its cup and peg with room for
the adhesive (`pearls.cup`, `p.seat()`). Never make a pearl fit by `pearl - gold`: its skin on the gold is refused too.

The toggle, fibula, gimmel, buckle ring, brooch pin and collar are not compared with a real piece: say so on the sheet.

Put every clasp's `notes` on the sheet: how the hook is made hard, and a magnet's warnings.

A tie bar and cufflinks are in `cad/dress.py`. A brooch pin with its catch is `bench.pin_catch`.

```python
from bench import pin_catch
from cad import bracelets as K
from joints import worn

collar = K.build(K.Design('bangle_hinged', K.Order(length_mm=380.0)))   # a rigid collar: inside perimeter; about 65 g
bow = worn.fibula_bow(45.0)                     # 38 to 45 long; the brooch's pin under it
catch = pin_catch.closure(bow, at=(0, 0, 0))
assert worn.fibula_failures(catch, catch.fit(bow)) == []
g = worn.gimmel(bore=17.35)                     # two hoops on one bought rivet
assert worn.hinge_failures(g) == []
ring = worn.buckle_ring(bore=17.35, width=6.0)  # .solid, one casting
```

## A whole bracelet

One call from the counted stones; no `DesignSpec` is needed. Kinds: `cad/bracelets/model.py` `KINDS`. A tennis or line
bracelet casts a box clasp when `findings` has `clasp.box` (and its safety catch with `safety_catch`); the other kinds
close with a lobster, and you say so in the remarks.

```python
from cad import bracelets as K

stones = (K.Gem('station', 'round', 3.0, 3.0, 40, 'prong', 'line'),)
tennis = K.build(K.Design('tennis', K.Order(length_mm=178.0), stones, findings=frozenset({'clasp.box', 'safety_catch'})))
chain = K.build(K.Design('curb', K.Order(length_mm=190.0)))
bangle = K.build(K.Design('bangle_slip_on', K.Order(inner_mm=62.0)))
# for bench.piece.Piece: metal = tennis.metal(); assembly = tennis (its parts, hardware and links are what sign_off holds)
```
