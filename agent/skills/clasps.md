# Clasps, earring backs and whole bracelets

Call these; do not model a clasp or a back by hand. A joint is built shut, in its own frame: ±Y is the pull, +Z the front
(`joints/base.py`). Move it with `.placed(3x4 matrix)`, then `host = joint.fuse(host, 'a')` for each side: it raises when
the half does not touch its host. Bought bodies are in `joint.bought`; say them in the remarks.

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
