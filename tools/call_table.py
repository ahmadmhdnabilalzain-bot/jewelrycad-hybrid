"""Which code of engine/ and tools/ the real entry points reach, traced by function and class.

    python tools/call_table.py [--out analysis/retired_path]

Entry points: the app (engine.yml runs contract.py; field-report.yml), the agent (jeweller, bench, the pieces and every
module its pages name: all of these count whole, they are its library) and the other workflows. Tests and analysis/ are
no callers. The trace reads source only: a name built at run time (getattr with a computed string) is not seen, and a
method is reached with its class, so "uncalled" is a list to check, never a licence to delete.
"""
from __future__ import annotations

import argparse
import ast
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CODE = ('engine', 'tools', 'agent', 'render', 'analysis')     # a module's name: its path under one of the first two
FLAT = ('engine', 'tools')                                    # these folders are on sys.path
LOADERS = ('_module', 'module', '_need', 'import_module')     # functions of this repository that import by name


def _name(rel: Path) -> str:
    parts = rel.with_suffix('').parts
    if parts[0] in FLAT:
        parts = parts[1:]
    return '.'.join(parts[:-1] if parts[-1] == '__init__' else parts)


def _is_main(node) -> bool:
    return isinstance(node, ast.If) and '__name__' in ast.dump(node.test) and '__main__' in ast.dump(node.test)


def _assigned(node) -> dict[str, tuple[str, None]]:
    """J = _module('job'); G, J = _module('a'), _module('b'): the names this code binds to modules."""
    out = {}
    for sub in ast.walk(node):
        if isinstance(sub, ast.Assign):
            for target in sub.targets:
                tuples = isinstance(target, ast.Tuple) and isinstance(sub.value, ast.Tuple)
                for name, value in (zip(target.elts, sub.value.elts) if tuples else [(target, sub.value)]):
                    if isinstance(name, ast.Name) and _loaded(value):
                        out[name.id] = (_loaded(value), None)
    return out


def _family(node) -> bool:
    """import_module(f"{__name__}.{kind}"): one of this package's modules, picked while running."""
    return (isinstance(node, ast.Call) and getattr(node.func, 'id', getattr(node.func, 'attr', None)) in LOADERS
            and bool(node.args) and isinstance(node.args[0], ast.JoinedStr) and '__name__' in ast.dump(node.args[0]))


def _loaded(node) -> str | None:
    """The module a call such as _module('job') gives, else None."""
    if isinstance(node, ast.Call) and node.args and isinstance(node.args[0], ast.Constant):
        called = getattr(node.func, 'id', getattr(node.func, 'attr', None))
        if called in LOADERS and isinstance(node.args[0].value, str):
            return node.args[0].value
    return None


class Module:
    def __init__(self, root: Path, path: Path):
        self.rel = path.relative_to(root)
        self.name = _name(self.rel)
        self.tree = ast.parse(path.read_text(encoding='utf-8'))
        self.symbols: dict[str, list] = {'<top>': [], '<main>': []}
        for node in self.tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                self.symbols.setdefault(node.name, []).append(node)
            elif isinstance(node, (ast.Assign, ast.AnnAssign)):
                targets = node.targets if isinstance(node, ast.Assign) else [node.target]
                names = [t.id for t in targets if isinstance(t, ast.Name)]
                for name in names or ['<top>']:
                    self.symbols.setdefault(name, []).append(node)
            else:
                self.symbols['<main>' if _is_main(node) else '<top>'].append(node)


def modules(root: Path) -> dict[str, Module]:
    out = {}
    for folder in CODE:
        for path in sorted((root / folder).rglob('*.py')):
            if not path.name.startswith('test_') and '.venv' not in path.parts:
                module = Module(root, path)
                out.setdefault(module.name, module)
    return out


class Tracer:
    def __init__(self, mods: dict[str, Module]):
        self.mods = mods
        self.files = {}
        for m in mods.values():
            self.files.setdefault(m.rel.name, []).append(m.name)
        self.bound = {m.name: self._bindings(m) for m in mods.values()}
        self.seen: set[tuple[str, str]] = set()
        self.todo: list[tuple[str, str]] = []

    def _bindings(self, m: Module) -> dict[str, tuple[str, str | None]]:
        """local name -> (module, symbol or None for the module itself), from every import of the file."""
        out = {}
        package = m.name.split('.') if m.rel.name == '__init__.py' else m.name.split('.')[:-1]
        for node in ast.walk(m.tree):
            if isinstance(node, ast.Import):
                for a in node.names:
                    if a.asname:
                        out[a.asname] = (a.name, None)
                    else:
                        out[a.name.split('.')[0]] = (a.name.split('.')[0], None)
            elif isinstance(node, ast.ImportFrom):
                base = package[:len(package) - node.level + 1] if node.level else []
                base = '.'.join([*base, *([node.module] if node.module else [])])
                for a in node.names:
                    sub = f'{base}.{a.name}' if base else a.name
                    out[a.asname or a.name] = (sub, None) if sub in self.mods else (base, a.name)
        for node in m.tree.body:
            if isinstance(node, ast.Assign):
                out |= _assigned(node)
        return out

    def add(self, module: str, symbol: str) -> None:
        if module not in self.mods or (module, symbol) in self.seen or symbol not in self.mods[module].symbols:
            return
        self.seen.add((module, symbol))
        self.todo.append((module, symbol))
        parent = module.rpartition('.')[0]
        self.add(module, '<top>')
        if parent:
            self.add(parent, '<top>')

    def whole(self, module: str) -> None:
        if module in self.mods:
            for symbol in self.mods[module].symbols:
                self.add(module, symbol)

    def run(self, module: str) -> None:
        self.add(module, '<top>')
        self.add(module, '<main>')

    def _named(self, text: str, after_m: bool) -> None:
        """A string that names code: `-m a.b`, "a.b:function", a dotted module name, or a .py file."""
        module, colon, function = text.partition(':')
        if colon and module in self.mods:
            self.add(module, function)
        elif text in self.mods and after_m:
            self.run(text)
        elif text in self.mods and '.' in text:               # a row of a registry: which function, the trace cannot tell
            self.whole(text)
        elif text.endswith('.py'):
            for name in self.files.get(text.rpartition('/')[2], []):
                self.run(name)

    def _walk(self, module: str, node) -> None:
        bound, mine = self.bound[module] | _assigned(node), self.mods[module].symbols
        attribute_of, consumed = set(), set()
        for sub in ast.walk(node):                            # J = _module('job') binds a name: what it calls is traced there
            if isinstance(sub, ast.Assign):
                values = sub.value.elts if isinstance(sub.value, ast.Tuple) else [sub.value]
                for value in values:
                    if _loaded(value):
                        consumed |= {id(value), id(value.args[0])}
        for sub in ast.walk(node):
            if isinstance(sub, (ast.Import, ast.ImportFrom)):
                for a in sub.names:
                    target, symbol = bound.get(a.asname or a.name.split('.')[0], (a.name, None))
                    self.add(target, '<top>') if symbol is None else self.add(target, symbol)
            elif isinstance(sub, ast.Attribute):
                chain, base = [sub.attr], sub.value
                while isinstance(base, ast.Attribute):
                    chain.append(base.attr)
                    base = base.value
                named = isinstance(base, ast.Name) and base.id in bound and bound[base.id][1] is None
                if named or _loaded(base):
                    attribute_of.add(id(base))
                    consumed.add(id(base))
                    target = bound[base.id][0] if named else _loaded(base)
                    chain.reverse()
                    while chain and f'{target}.{chain[0]}' in self.mods:
                        target = f'{target}.{chain.pop(0)}'
                    if chain:
                        self.add(target, chain[0])
            elif isinstance(sub, (ast.List, ast.Tuple)):
                for flag, value in zip(sub.elts, sub.elts[1:]):
                    if getattr(flag, 'value', None) == '-m' and isinstance(getattr(value, 'value', None), str):
                        self._named(value.value, True)
            elif _family(sub):
                for name in [n for n in self.mods if n.startswith(f'{module}.')]:
                    self.whole(name)
            elif _loaded(sub) and id(sub) not in consumed:
                consumed.add(id(sub.args[0]))
                self.whole(_loaded(sub))                      # handed on as a value: any of it may be called
            elif isinstance(sub, ast.Constant) and isinstance(sub.value, str) and len(sub.value) < 80 and id(sub) not in consumed:
                self._named(sub.value, False)
        for sub in ast.walk(node):
            if isinstance(sub, ast.Name) and isinstance(sub.ctx, ast.Load) and id(sub) not in attribute_of:
                if sub.id in mine:
                    self.add(module, sub.id)
                elif sub.id in bound:
                    target, symbol = bound[sub.id]
                    self.whole(target) if symbol is None else self.add(target, symbol)

    def trace(self) -> set[tuple[str, str]]:
        while self.todo:
            module, symbol = self.todo.pop()
            for node in self.mods[module].symbols[symbol]:
                self._walk(module, node)
        return self.seen


def reach(root: Path, entries: dict[str, list[str]], whole: dict[str, list[str]] | None = None) -> dict[str, set]:
    """group -> {(module, symbol)} reached. entries: files that are run. whole: module names that count in full."""
    mods, out = modules(root), {}
    by_file = {str(m.rel): m.name for m in mods.values()}
    for group, files in entries.items():
        tracer = Tracer(mods)
        for file in files:
            tracer.run(by_file[file])
        for name in (whole or {}).get(group, []):
            tracer.whole(name)
        out[group] = tracer.trace()
    return out


def uncalled(root: Path, reached: list[set]) -> list[tuple[str, str, int]]:
    """(module, function or class, lines) of engine/ and tools/ that no group reaches."""
    out = []
    for m in modules(root).values():
        if m.rel.parts[0] in FLAT:
            for symbol, nodes in m.symbols.items():
                if isinstance(nodes[0] if nodes else None, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) \
                        and not any((m.name, symbol) in r for r in reached):
                    out.append((m.name, symbol, sum(n.end_lineno - n.lineno + 1 for n in nodes)))
    return sorted(out)


# ---- this repository ----

def entry_points(root: Path) -> tuple[dict, dict]:
    mods = modules(root)
    workflows = {p.name: p.read_text(encoding='utf-8') for p in (root / '.github/workflows').glob('*.yml')}
    named = set()
    for name, text in workflows.items():
        if name not in ('ci.yml', 'engine.yml', 'field-report.yml'):
            text += ''.join((root / s).read_text(encoding='utf-8')
                            for s in re.findall(r'bash (tools/\w+\.sh)', text) if (root / s).is_file())
            named |= set(re.findall(r'\b((?:engine|tools|analysis)/[\w/]+\.py)\b', text))
    pages = ''.join(p.read_text(encoding='utf-8') for p in (root / 'agent').rglob('*') if p.suffix in ('.md', '.yaml'))
    library = {n for n in re.findall(r'\b((?:bench|cad|joints)\.\w+|\w+(?=\.py\b))', pages) if n in mods}
    files = lambda keep: sorted(str(m.rel) for m in mods.values() if keep(m.rel.parts))
    entries = {'app': ['engine/contract.py', 'engine/field_report.py'],
               'agent': files(lambda p: p[0] == 'agent' or p[:2] in (('engine', 'jeweller'), ('engine', 'bench'))),
               'other workflows': sorted(f for f in named if any(str(m.rel) == f for m in mods.values()))}
    whole = {'agent': sorted(library | {m.name for m in mods.values() if m.rel.parts[:2] in (('engine', 'bench'),
                                                                                            ('engine', 'jeweller'))})}
    return entries, whole


def table(root: Path) -> tuple[str, str]:
    """(one row a module, the uncalled functions) as Markdown."""
    entries, whole = entry_points(root)
    got = reach(root, entries, whole)
    dead = uncalled(root, list(got.values()))
    rows = ['| module | lines | app | agent | other workflows | uncalled lines |', '|---|---|---|---|---|---|']
    for m in sorted(modules(root).values(), key=lambda m: str(m.rel)):
        if m.rel.parts[0] in FLAT:
            marks = ['yes' if any((m.name, s) in got[g] for s in m.symbols) else '' for g in got]
            lines = len((root / m.rel).read_text(encoding='utf-8').splitlines())
            lost = sum(n for name, _, n in dead if name == m.name)
            rows.append(f'| {m.rel} | {lines} | {" | ".join(marks)} | {lost or ""} |')
    head = ('<!-- written by tools/call_table.py: run it again, do not edit -->\n# Who calls what\n\n'
            'What the trace cannot see is said at the head of `tools/call_table.py`.\n\n')
    listed = [f'| {m.replace(".", "/")}.py | {name} | {n} |' for m, name, n in dead]
    return (head + '\n'.join(rows) + '\n',
            head + f'{len(dead)} functions and classes, {sum(n for *_, n in dead)} lines, that no entry point reaches.\n\n'
            '| module | name | lines |\n|---|---|---|\n' + '\n'.join(listed) + '\n')


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--out', default='analysis/retired_path')
    out = ROOT / ap.parse_args(argv).out
    out.mkdir(parents=True, exist_ok=True)
    calls, dead = table(ROOT)
    (out / 'calls.md').write_text(calls, encoding='utf-8')
    (out / 'uncalled.md').write_text(dead, encoding='utf-8')
    print(dead.split('\n\n')[2])


if __name__ == '__main__':
    main()
