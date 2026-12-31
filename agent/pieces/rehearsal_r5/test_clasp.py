"""The box clasp shut: does it hold, open, go together and stay springy? From engine/: PYTHONPATH=.:../agent/pieces/rehearsal_r5."""
from __future__ import annotations

from dataclasses import replace

import clasp
import seats
import trimesh
from bench import checklist, closures
from cad.bracelets import model


def ask(parts, closure) -> tuple[list, list]:
    metal = trimesh.util.concatenate([seats.manifold_to_trimesh(m) for _, m in parts])
    order = checklist.Order('bracelet', '18k', 'yellow', bodies=2, bangle=True, design='rehearsal_r5')
    return closures.check(metal, order, model.Piece('bangle_hinged', parts, 55.0, 55.0, closures=[closure]))


def test_the_clasp_holds_and_opens():
    failing, notes = ask(*clasp.shut())
    print('\n'.join(notes))
    assert not failing, failing


def test_it_goes_together():
    """The tongue pushes the leaf down as it slides in: bent, nothing else stands in its way over the whole travel."""
    parts, closure = clasp.shut()
    pressed, tongue = closure.pressed[0][1], dict(parts)['clasp_tongue']
    for k in range(61):
        assert (pressed.translate((0, .1 * k, 0)) ^ tongue).volume() < 1e-3, k


def test_a_cast_soft_spring_or_no_step_is_refused():
    parts, closure = clasp.shut()
    assert ask(parts, replace(closure, spring=replace(closure.spring, state='cast', steps=())))[0]
    flat = clasp._union([clasp._ruby_box(), clasp._leaf(False) - clasp._box((0, 3), (-3, 0), (clasp.SPRING_Z[1], 0))])
    assert ask([('clasp_box', flat), parts[1]], closure)[0]


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
