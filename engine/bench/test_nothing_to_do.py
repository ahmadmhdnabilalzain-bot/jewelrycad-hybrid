"""Run: PYTHONPATH=engine python -P engine/bench/test_nothing_to_do.py (two long steps that had nothing to work on:
the standard version's linked bodies are not cut again with the whole metal, and the setter reads no piece without a
stone to set)."""
import sys
from pathlib import Path

import manifold3d as m3d
import trimesh

sys.path.insert(0, str(Path(__file__).parent.parent))
import export  # noqa: E402
import seats  # noqa: E402
from bench import setter, versions  # noqa: E402
from bench.piece import Piece  # noqa: E402
from cad.bracelets import model  # noqa: E402


def two_links() -> model.Piece:
    torus = lambda: m3d.Manifold.revolve(m3d.CrossSection.circle(0.8, 48).translate((3.0, 0)), 96)  # noqa: E731
    parts = [('a', torus()), ('b', torus().rotate((90, 0, 0)).translate((3.0, 0, 0)))]
    return model.Piece('chain', parts, [], [('a', 'b')], 180.0, 180.0, [])


def test_the_standard_keeps_the_bodies_it_was_made_with_and_they_are_the_same_answer():
    made = two_links()
    metal = seats.manifold_to_trimesh(made.metal())
    for (name, body), (_, cut) in zip(made.parts, versions._linked(made, metal).parts):
        assert abs(body.volume() - cut.volume()) < 1e-6 * body.volume(), name
    hole = m3d.Manifold.cylinder(4.0, 0.2, 0.2, 24, True).translate((-3.0, 0, 0))
    trimmed = seats.manifold_to_trimesh(made.metal() - hole)
    assert versions._same_gold(made, metal) and not versions._same_gold(made, trimmed)     # planted: cut after linking
    piece = Piece(metal, [], None, None, [], assembly=made)
    seen, kept = [], (versions.checklist.sign_off, versions._linked)

    def sign_off(metal, stones, order, out_dir, assembly=None, **_):
        seen.append(assembly)
        return {'grams': 1.0}

    def never(*_):
        raise AssertionError('the whole metal was intersected with every casting of the standard version')

    try:
        versions.checklist.sign_off, versions._linked = sign_off, never
        versions.stones_grams = lambda *_: 0.0
        versions.standard(Piece(metal, [], type('O', (), {'stone': 'cz'})(), None, [], assembly=made), 'unused')
    finally:
        versions.checklist.sign_off, versions._linked = kept
    assert seen == [made] and piece.assembly is made


def test_the_setter_reads_nothing_on_a_piece_with_no_stone_to_set():
    metal = trimesh.creation.icosphere(2, 3.0)
    cast = export.Stone('round', (2.0,), (0, 0, 3.0), extra={'cast_in_place': True})
    kept = setter.quality._metal_near
    try:
        setter.quality._metal_near = lambda *_: (_ for _ in ()).throw(AssertionError('the metal was sampled'))
        assert setter.room(metal, []) == [] and setter.room(metal, [cast]) == []
    finally:
        setter.quality._metal_near = kept


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
