"""Planted pairs for `flat_wells.py`: PYTHONPATH=engine uv run --no-sync python handover/night/flat_wells_plants.py"""
import final_check as F
import flat_wells as W


def found(mesh) -> list:
    return W.flat_wells(F._surface(mesh))


if __name__ == '__main__':
    for a, b, deep, over in ((4, 2.41, 6.7, True), (4, 2.4, 4.7, False), (3, 1, 2.6, True), (3, 1, 1.9, False),
                             (2, 0.6, 1.6, True), (2, 0.6, 1.1, False)):
        got = found(W.planted(a, b, deep))
        assert bool(got) is over, (a, b, deep, got)
        if over:
            assert abs(got[0][1] - min(a, b)) < 0.02 and abs(got[0][2] - deep) < 0.15, (a, b, deep, got[0])
        print('ok', a, b, deep)
    assert not found(W.ledge()), 'a through slot is no blind well'
    print('ok through slot with a ledge')
