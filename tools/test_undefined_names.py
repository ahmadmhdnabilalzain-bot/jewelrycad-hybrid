"""No .py file reads a name that nothing gives it: a NameError that waits for the one branch that reaches it.

    python tools/test_undefined_names.py

Standard library only. It reads what Python's own compiler sees (symtable), so it needs no linter and runs nothing.
"""
import ast
import builtins
import subprocess
import symtable
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GIVEN = set(dir(builtins)) | {'__file__', '__name__', '__doc__', '__spec__', '__package__', '__path__', '__loader__',
                              '__builtins__', '__annotations__', '__module__', '__qualname__', '__class__', '__dict__'}


def starred(path: Path, seen: frozenset = frozenset()) -> set[str]:
    """The names `from module import *` brings into the file at `path`, read from the module beside it (or one up)."""
    names = set()
    for node in ast.walk(ast.parse(path.read_text(encoding='utf-8'))):
        if isinstance(node, ast.ImportFrom) and any(a.name == '*' for a in node.names):
            beside = [d / f'{node.module}.py' for d in (path.parent, path.parent.parent)]
            found = next((p for p in beside if p.is_file()), None)
            assert found, f'{path}: `from {node.module} import *` hides what the file has: name what it takes'
            if found not in seen:
                top = symtable.symtable(found.read_text(encoding='utf-8'), str(found), 'exec')
                names |= {s.get_name() for s in top.get_symbols() if s.is_assigned() or s.is_imported() or s.is_namespace()}
                names |= starred(found, seen | {found})
    return names


class _OwnScopes(ast.NodeTransformer):
    """Every comprehension as a generator: since 3.12 symtable folds a list's variables into the scope around it."""

    def visit_ListComp(self, node):
        self.generic_visit(node)
        return ast.GeneratorExp(node.elt, node.generators)

    visit_SetComp = visit_ListComp

    def visit_DictComp(self, node):
        self.generic_visit(node)
        return ast.GeneratorExp(ast.Tuple([node.key, node.value], ast.Load()), node.generators)


def _bound(s) -> bool:
    return s.is_parameter() or s.is_assigned() or s.is_imported() or s.is_namespace()


def undefined(source: str, name: str = '<source>', also: set = frozenset()) -> list[str]:
    """The names read somewhere in `source` that neither the module, `also` nor Python itself gives."""
    top = symtable.symtable(ast.unparse(_OwnScopes().visit(ast.parse(source, name))), name, 'exec')
    tables, todo = [], [top]
    while todo:
        tables.append(todo.pop())
        todo += tables[-1].get_children()
    given = {s.get_name() for s in top.get_symbols() if s.is_assigned() or s.is_imported() or s.is_namespace()}
    given |= {s.get_name() for t in tables for s in t.get_symbols() if s.is_declared_global() and s.is_assigned()}
    # symtable takes a function *named* `top` for the module and calls its own names global: what is bound here is not
    read = {(s.get_name(), t.get_name()) for t in tables for s in t.get_symbols()
            if s.is_referenced() and (t is top or s.is_global() and not _bound(s))}
    return sorted(f'{n} (read in {where})' for n, where in read if n not in given | GIVEN | also)


def test_the_sweep_catches_a_name_a_function_was_never_given():
    # the fault that got in: a helper's caller passed on `karat`, which it did not take itself
    planted = 'def run_end(stones, karat):\n    return stones\n\ndef head(d, e):\n    return run_end(d, karat=karat)\n'
    assert undefined(planted) == ['karat (read in head)']
    assert undefined(planted.replace('def head(d, e):', 'def head(d, e, karat):')) == []


def test_it_leaves_alone_what_python_gives():
    fine = ('import os\nX = 1\n\ndef f(a):\n    global Y\n    Y = X\n    return [a + b for b in range(len(a))], os, __file__\n\n'
            'def g():\n    return Y, f, g\n\nclass C:\n    z = X\n\n    def m(self):\n        return C, super()\n')
    assert undefined(fine) == []
    assert undefined('def f():\n    def top(y):\n        return y\n    return top\n') == []
    assert undefined('a = [n for n in range(3)]\nprint(n)\n') == ['n (read in top)']      # the list keeps its own


def test_every_python_file_reads_only_names_it_has():
    files = subprocess.run(['git', 'ls-files', '-z', '*.py'], cwd=ROOT, check=True, capture_output=True,
                           text=True).stdout.split('\0')
    found = []
    for f in filter(None, files):
        if (ROOT / f).is_file():
            source = (ROOT / f).read_text(encoding='utf-8')
            also = starred(ROOT / f) if 'import *' in source else set()
            found += [f'{f}: {line}' for line in undefined(source, f, also)]
    assert not found, 'read but never given:\n' + '\n'.join(found)


def twice(source: str, name: str = '<source>') -> list[str]:
    """Functions and classes that one body defines twice: the second silently replaces the first."""
    tree = ast.parse(source, name)
    found = []
    for body in [tree] + [n for n in ast.walk(tree) if isinstance(n, ast.ClassDef)]:
        seen = set()
        for n in body.body:
            if isinstance(n, (ast.FunctionDef, ast.ClassDef)) and not n.decorator_list:
                if n.name in seen:
                    found.append(f'{n.name} (again in line {n.lineno})')
                seen.add(n.name)
    return found


def test_no_python_file_defines_a_name_twice():
    # the fault that got in: a merge brought final_check a second `_lips`, and git saw no conflict
    assert twice('def _lips(a, b):\n    return a\n\ndef _lips(a):\n    return a\n') == ['_lips (again in line 4)']
    files = subprocess.run(['git', 'ls-files', '-z', '*.py'], cwd=ROOT, check=True, capture_output=True,
                           text=True).stdout.split('\0')
    found = [f'{f}: {line}' for f in filter(None, files) if (ROOT / f).is_file()
             for line in twice((ROOT / f).read_text(encoding='utf-8'), f)]
    assert not found, 'defined twice:\n' + '\n'.join(found)


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
