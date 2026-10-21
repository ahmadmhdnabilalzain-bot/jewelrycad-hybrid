"""Self-check for sculpt.flow_report's sealed-cavity count (#136, CB01).

castability reports `sealed_cavities` as a list; the figure ladder compared it with 0 and every sculpted figure
whose print check listed a cavity crashed lighten (CB01 paved: "'>' not supported between 'list' and 'int'").
flow_report counts the cavities castability itself fails on (0.01 mm3 or more), and _worse rejects such a version.
Run: uv run python engine/test_sculpt_cavities.py"""
import trimesh

import seats
import sculpt as S


def main():
    outer = trimesh.creation.box((6, 6, 6))
    void = trimesh.creation.box((2, 2, 2))
    void.invert()   # a closed 2 mm void inside: trapped resin
    v = S.flow_report(seats.trimesh_to_manifold(trimesh.util.concatenate([outer, void])), 'pendant', '18k')
    assert v['sealed_cavities'] == 1, v['sealed_cavities']
    solid = S.flow_report(seats.trimesh_to_manifold(outer), 'pendant', '18k')
    assert solid['sealed_cavities'] == 0, solid['sealed_cavities']
    ok = {**solid, 'checks': {**solid['checks'], 'print': 'pass'}}
    assert S._worse(ok, {**ok, 'sealed_cavities': 1}, 'lightest') == 'sealed cavity'
    assert S._worse(ok, ok, 'lightest') is None
    print('sculpt cavities: 1 sealed void counted, the version rejected; a solid passes')


if __name__ == '__main__':
    main()
