"""How a casting hangs on a cord round the bar in its neck, by the engine's own measure (engine/bench/crossbar.py).   hang.py <file.stl> [drawing.png]"""
import sys, trimesh
from cast import BAR, crossbar
if __name__ == '__main__':
    m = trimesh.load(sys.argv[1]); bar = crossbar.Crossbar(*BAR); found = crossbar.measure(m, bar); print(found, *crossbar.sheet(found, bar), *(crossbar.problems(found, bar) or ['nothing failing']), sep='\n')
    if len(sys.argv) > 2: crossbar.drawing(m, bar, found, sys.argv[2])
