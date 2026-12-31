"""bench.chain_mend: links that run into each other in the picture, made as the same chain with longer links. Asked and
answered before it is built; read off the delivered metal, never off what a script says. Run: python bench/test_chain_mend.py
"""
import sys
from pathlib import Path

import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import manifold3d as m3d  # noqa: E402

from bench import chain_mend  # noqa: E402
from joints.base import union  # noqa: E402

# as read off the picture: centreline length and width of a link, mm; at pitch 6.07 its 7.4 links stand in each other
SHOWN = {'kind': 'cable', 'links': 9, 'wire_mm': 1.5, 'length_mm': 7.4, 'width_mm': 4.5, 'pitch_mm': 6.07}
MADE = 7.9
YES = {'agreed': [{'element': 'chain', 'length_mm': MADE}]}


def link(length: float, width: float, wire: float) -> m3d.Manifold:
    end, side = (length - width) / 2, width / 2
    path = [(sx * end + side * np.cos(a), side * np.sin(a)) for sx, turn in ((1, -90), (-1, 90))
            for a in np.radians(np.linspace(turn, turn + 180, 17))]
    ball = m3d.Manifold.sphere(wire / 2, 16)
    balls = [ball.translate([x, y, 0]) for x, y in path]
    return union(m3d.Manifold.batch_hull([p, q]) for p, q in zip(balls, balls[1:] + balls[:1]))


def chain(links=9, length=MADE, width=4.5, wire=1.5, pitch=6.07, turns=(45.0, -45.0)) -> trimesh.Trimesh:
    one = link(length, width, wire)
    all_ = m3d.Manifold.compose([one.rotate([turns[i % 2], 0, 0]).translate([i * pitch, 0, 0]) for i in range(links)])
    mesh = all_.to_mesh()
    return trimesh.Trimesh(np.asarray(mesh.vert_properties)[:, :3], np.asarray(mesh.tri_verts), process=True)


def row(**change) -> dict:
    return {**SHOWN, **change}


def said(metal, order=YES, shown=SHOWN) -> list[str]:
    return chain_mend.failures('chain', shown, metal, order)


def refused(found: list, word: str):
    assert found and any(word in f for f in found), (word, found)


def the_right_chain_with_the_customers_yes_passes():
    assert chain_mend.needed_mm(SHOWN) == 7.87
    assert said(chain()) == [], said(chain())


def planted_wrong_chains_are_refused():
    refused(said(chain(turns=(20.0, 20.0), pitch=10.0), shown=row(pitch_mm=10.0, length_mm=11.0)), 'cable')  # lies flat
    refused(said(chain(length=12.0, width=3.0, pitch=8.0)), 'long')                  # paperclip links
    refused(said(chain(links=7)), '7 links')
    refused(said(chain(links=11)), '11 links')
    refused(said(chain(wire=1.2)), 'wire')
    refused(said(chain(length=MADE * 1.2)), 'long')
    refused(said(chain(pitch=5.6)), 'pitch')
    refused(said(chain(length=7.4)), 'links')                                        # as pictured: fused into one


def no_yes_no_change():
    refused(said(chain(), order={}), 'not agreed')
    refused(said(chain(), order={'agreed': [{'element': 'other', 'length_mm': MADE}]}), 'not agreed')
    refused(said(chain(), order={'agreed': [{'element': 'chain', 'length_mm': 8.4}]}), 'long')


def only_a_chain_that_cannot_be_made_is_changed():
    assert chain_mend.fault(SHOWN) is None
    assert 'already' in chain_mend.fault(row(length_mm=7.9))                         # links right: nothing to mend
    assert 'tenth' in chain_mend.fault(row(pitch_mm=7.5))                            # 9.3 needed for 7.4: too far
    assert 'cable' in chain_mend.fault(row(kind='rope'))
    assert chain_mend.fault({'kind': 'cable'})


def the_sentence_names_the_change_and_that_the_look_stays():
    line = chain_mend.question(SHOWN)
    assert '0.5 mm longer' in line and 'run into each other' in line and 'looks the same' in line, line


def main():
    the_right_chain_with_the_customers_yes_passes()
    planted_wrong_chains_are_refused()
    no_yes_no_change()
    only_a_chain_that_cannot_be_made_is_changed()
    the_sentence_names_the_change_and_that_the_look_stays()
    print('test_chain_mend: OK')


if __name__ == '__main__':
    main()
