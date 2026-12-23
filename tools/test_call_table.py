"""call_table.py on a tiny tree: what an entry point reaches, by function, and what nothing reaches.

    python tools/test_call_table.py
"""
import tempfile
from pathlib import Path

import call_table

TREE = {
    'engine/contract.py': 'import job\n\ndef main():\n    job.run()\n\nif __name__ == "__main__":\n    main()\n',
    'engine/job.py': ('import helpers as h\nfrom cad import ring\n\nTABLE = {"a": h.used}\n\ndef run():\n'
                      '    ring.Ring().build(); TABLE\n    subprocess.run([sys.executable, "-m", "worker"])\n\n'
                      'def old_build():\n    return h.only_old()\n'),
    'engine/helpers.py': 'def used():\n    pass\n\ndef only_old():\n    pass\n',
    'engine/cad/__init__.py': '',
    'engine/cad/ring.py': 'from . import parts\n\nclass Ring:\n    def build(self):\n        return parts.shank()\n',
    'engine/cad/parts.py': 'def shank():\n    pass\n\ndef spiral():\n    pass\n',
    'engine/worker.py': 'def go():\n    pass\n\ngo()\n',
    'engine/test_job.py': 'import job\njob.old_build()\n',
    'engine/byname.py': ('def _module(name):\n    return importlib.import_module(name)\n\ndef load():\n'
                         '    _module("late").first()\n    V = _module("aliased")\n    V.second()\n'
                         '    TABLE = [("cad.row", "third"), "cad.reg:fourth"]\n\nload()\n'),
    'engine/late.py': 'def first():\n    pass\n\ndef never():\n    pass\n',
    'engine/aliased.py': 'def second():\n    pass\n\ndef never():\n    pass\n',
    'engine/cad/row.py': 'def third():\n    pass\n',
    'engine/cad/reg.py': 'def fourth():\n    pass\n\ndef never():\n    pass\n',
    'engine/fam/__init__.py': 'KINDS = {"a": "one"}\n\ndef build(k):\n    return import_module(f"{__name__}.{KINDS[k]}").make()\n',
    'engine/fam/one.py': 'def make():\n    pass\n',
    'engine/scope.py': ('def one():\n    P = _module("local")\n    P.used()\n\ndef two(points):\n    P = points\n'
                        '    return P\n\none()\ntwo(1)\n'),
    'engine/local.py': 'def used():\n    pass\n\ndef never():\n    pass\n',
    'engine/family.py': 'import fam\nfam.build("a")\n',
    'engine/orphan.py': 'def lost():\n    pass\n',
}


def test_functions_are_reached_or_not_by_what_calls_them():
    with tempfile.TemporaryDirectory() as tmp:
        for name, text in TREE.items():
            path = Path(tmp) / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding='utf-8')
        reached = call_table.reach(Path(tmp), {'app': ['engine/contract.py']})['app']
        got = {f'{m}:{n}' for m, n in reached}
        assert {'job:run', 'helpers:used', 'cad.ring:Ring', 'cad.parts:shank', 'worker:go'} <= got, sorted(got)
        assert not got & {'job:old_build', 'helpers:only_old', 'cad.parts:spiral', 'orphan:lost'}, sorted(got)
        loaded = call_table.reach(Path(tmp), {'app': ['engine/byname.py']})['app']
        got = {f'{m}:{n}' for m, n in loaded}
        assert {'late:first', 'aliased:second', 'cad.row:third', 'cad.reg:fourth'} <= got, got
        assert not got & {'late:never', 'aliased:never', 'cad.reg:never'}, got
        got = {f'{m}:{n}' for m, n in call_table.reach(Path(tmp), {'app': ['engine/family.py']})['app']}
        assert 'fam.one:make' in got, sorted(got)
        got = {f'{m}:{n}' for m, n in call_table.reach(Path(tmp), {'app': ['engine/scope.py']})['app']}
        assert 'local:used' in got and 'local:never' not in got, sorted(got)
        dead = {f'{m}:{n}': lines for m, n, lines in call_table.uncalled(Path(tmp), [reached])}
        assert dead['job:old_build'] == 2 and 'orphan:lost' in dead and 'job:run' not in dead, dead


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('ok', name)
