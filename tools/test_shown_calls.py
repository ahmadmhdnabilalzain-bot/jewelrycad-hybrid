"""The calls the agent's pages show, and the calls in the code, against the engine's signatures (read by ast).

    python tools/test_shown_calls.py

A page: every call that names a function of engine/ must find it, know each keyword, and give each argument that has no
default. A fragment (it has `..`, or is a bare name in running text, `claw_head(n_claws=6)`) is only held to the first two.
A .py file: a call to an engine function must give its required keyword-only arguments.
"""
import ast
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ALIASES = {'H': 'heads', 'K': 'kernel', 'O': 'ornaments'}
PAGE_OWN = {'build'}          # a piece's build.py gives its own build(photo, light=False)


def tracked(*patterns: str) -> list[str]:
    out = subprocess.run(['git', 'ls-files', '-z', *patterns], cwd=ROOT, check=True, capture_output=True, text=True)
    return [f for f in out.stdout.split('\0') if f and (ROOT / f).is_file()]


class Engine:
    def __init__(self, sources: dict[str, str]):
        self.functions, self.names, self.methods = {}, {}, set()
        for path, source in sources.items():
            key = tuple(path[:-3].split('/'))
            key = key[:-1] if key[-1] == '__init__' else key
            self.names[key] = set()
            for node in ast.parse(source).body:
                if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
                    self.names[key].add(node.name)
                elif isinstance(node, (ast.Assign, ast.AnnAssign)):
                    self.names[key] |= {n.id for n in ast.walk(node) if isinstance(n, ast.Name)}
                elif isinstance(node, (ast.Import, ast.ImportFrom)):
                    self.names[key] |= {(a.asname or a.name).split('.')[0] for a in node.names}
                if isinstance(node, ast.ClassDef):
                    self.methods |= {n.name for n in node.body if isinstance(n, ast.FunctionDef)}
                if isinstance(node, ast.FunctionDef):
                    self.functions.setdefault((key, node.name), node.args)

    def modules(self, dotted: str) -> list[tuple]:
        parts = tuple(dotted.split('.'))
        return [k for k in self.names if k[-len(parts):] == parts]


def problems(call: ast.Call, args: ast.arguments, fragment: bool, keywords_only: bool) -> list[str]:
    """What is wrong with `call` against one signature. keywords_only: only the required keyword-only are asked for."""
    positional = [a.arg for a in args.posonlyargs + args.args]
    required = positional[:len(positional) - len(args.defaults)]
    named = [a.arg for a, d in zip(args.kwonlyargs, args.kw_defaults) if d is None]
    given = {k.arg for k in call.keywords if k.arg}
    splat = any(k.arg is None for k in call.keywords) or any(isinstance(a, ast.Starred) for a in call.args)
    out = []
    if not args.kwarg:
        unknown = given - set(positional) - {a.arg for a in args.kwonlyargs}
        out += [f'no argument `{n}`' for n in sorted(unknown)]
    if fragment or splat:
        return out
    missing = [n for n in named if n not in given]
    if not keywords_only:
        missing += [n for n in required[len(call.args):] if n not in given]
    return out + [f'`{n}` is not given' for n in missing]


def imports(tree: ast.AST, path: tuple = ()) -> tuple[dict, dict]:
    """alias -> dotted module, and name -> (module, name in it), as one file imports them."""
    modules, names = {}, {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules |= {a.asname or a.name: a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom):
            base = node.module or ''
            if node.level:
                base = '.'.join([*path[:-node.level], *([node.module] if node.module else [])])
            for a in node.names:
                modules[a.asname or a.name] = f'{base}.{a.name}'.strip('.')
                names[a.asname or a.name] = (base, a.name)
    return modules, names


def best(found: list[list[str]]) -> list[str]:
    """A name in several modules: the call is good if one of them takes it."""
    return min(found, key=len) if found else []


def indented(text: str):
    """(line from 0, code) of each block set off by a blank line and four spaces that reads as Python."""
    rows, block, start = [*text.split('\n'), 'end'], [], 0
    for i, row in enumerate(rows):
        if row.startswith('    ') and (block or i == 0 or not rows[i - 1].strip()):
            start = start if block else i
            block.append(row[4:])
        elif block and row.strip():
            code = '\n'.join(block)
            block = []
            try:
                ast.parse(code)
            except SyntaxError:
                continue
            yield start, code
        elif block:
            block.append('')


def snippets(page: str):
    """(line, code, in a code block) of every fenced block and every `inline` piece of a page."""
    pieces = re.split(r'^```[^\n]*\n', page, flags=re.M)
    line = 1
    for i, piece in enumerate(pieces):
        if i % 2:
            yield line, piece, True
        else:
            for start, block in indented(piece):
                yield line + start, block, True
            for m in re.finditer(r'`([^`\n]+)`', piece):
                yield line + piece[:m.start()].count('\n'), m.group(1), False
        line += piece.count('\n') + 1


def own_names(page: str) -> set[str]:
    """What the page's code blocks define or assign: its own variables, not the engine's modules and functions."""
    return {m for _, code, block in snippets(page) if block
            for m in re.findall(r'^\s*(?:def\s+)?([A-Za-z_]\w*)\s*(?:\(.*\)\s*(?:->[^:]*)?:|=(?!=))', code, re.M)}


def calls_in(code: str) -> list[tuple[int, ast.Call, str]]:
    """(line, call, its own text) of every call."""
    code = re.sub(r'=(?=\s*[,)])', '=None', code)        # `claw_head(saddle_r=)` names an argument
    try:
        return [(n.lineno, n, ast.get_source_segment(code, n)) for n in ast.walk(ast.parse(code)) if isinstance(n, ast.Call)]
    except SyntaxError:                                   # running text with calls in it: take each on its own
        found = []
        for m in re.finditer(r'[A-Za-z_][\w.]*\(', code):
            depth, end = 0, m.end() - 1
            while end < len(code):
                depth += {'(': 1, ')': -1}.get(code[end], 0)
                if not depth:
                    break
                end += 1
            try:
                node = ast.parse(code[m.start():end + 1], mode='eval').body
            except SyntaxError:
                continue
            found.append((code[:m.start()].count('\n') + 1, node, code[m.start():end + 1]))
        return found


def page_faults(engine: Engine, page: str) -> list[str]:
    modules, names = {}, {}
    for _, code, block in snippets(page):
        if block:
            for row in code.splitlines():
                if re.match(r'\s*(from \S+ )?import ', row):
                    m, n = imports(ast.parse(row.strip()))
                    modules |= m
                    names |= n
    mine, out = own_names(page) | PAGE_OWN, []
    for line, code, block in snippets(page):
        for row, call, text in calls_in(code):
            f = call.func
            dotted = isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name)
            fragment = '..' in text or not (block or dotted) or not block and re.search(r'=\s*[,)]', code) is not None
            if (f.value.id if dotted else getattr(f, 'id', None)) in mine:
                continue
            if dotted:
                asked = modules.get(f.value.id, ALIASES.get(f.value.id, f.value.id))
                keys = engine.modules(asked)
                if not keys:                              # a method on something of the page's own
                    continue
                if not any(f.attr in engine.names[k] for k in keys):
                    if f.value.id in modules or f.attr not in engine.methods:      # else a method on an object
                        out.append(f'line {line + row - 1}: {asked} has no `{f.attr}`')
                    continue
                signatures = [engine.functions[k, f.attr] for k in keys if (k, f.attr) in engine.functions]
                name = f'{f.value.id}.{f.attr}'
            elif isinstance(f, ast.Name):
                module, own = names.get(f.id, (None, f.id))
                keys = engine.modules(module) if module else list(engine.names)
                signatures = [engine.functions[k, own] for k in keys if (k, own) in engine.functions]
                name = f.id
            else:
                continue
            faults = best([problems(call, s, fragment, False) for s in signatures])
            out += [f'line {line + row - 1}: {name}: {p}' for p in faults]
    return out


def code_faults(engine: Engine, path: str, source: str) -> list[str]:
    tree = ast.parse(source)
    here = tuple(path[:-3].split('/'))
    modules, names = imports(tree, here)
    out = []
    for call in (n for n in ast.walk(tree) if isinstance(n, ast.Call)):
        f, keys, own = call.func, [], None
        if isinstance(f, ast.Attribute) and ast.unparse(f.value) in modules:
            keys, own = engine.modules(modules[ast.unparse(f.value)]), f.attr
        elif isinstance(f, ast.Name) and f.id in names:
            keys, own = engine.modules(names[f.id][0]) if names[f.id][0] else [], names[f.id][1]
        elif isinstance(f, ast.Name):
            keys, own = [here], f.id
        signatures = [engine.functions[k, own] for k in keys if (k, own) in engine.functions]
        faults = best([[p for p in problems(call, s, False, True) if p.endswith('not given')] for s in signatures])
        out += [f'{path}:{call.lineno}: {own}: {p}' for p in faults]
    return out


def engine_of_the_repository() -> Engine:
    return Engine({f: (ROOT / f).read_text(encoding='utf-8') for f in tracked('engine/*.py')
                   if not Path(f).name.startswith('test_')})


PLANTED = {'engine/cad/heads.py': 'def claw_head(shape, L, W, n_claws=None, *, karat):\n    pass\n'}


def test_a_page_that_calls_without_the_karat_is_caught():
    engine = Engine(PLANTED)
    page = "```python\nfrom cad import heads as H\nasm.add(H.claw_head('round', 6.5, 6.5))\n```\n"
    assert page_faults(engine, page) == ['line 3: H.claw_head: `karat` is not given']
    set_off = "Like this:\n\n    from cad import heads as H\n    H.claw_head('round', 6, 6)\n\nThat is all.\n"
    assert page_faults(engine, set_off) == ['line 4: H.claw_head: `karat` is not given']
    assert page_faults(engine, page.replace('6.5))', '6.5, karat=18))')) == []
    assert page_faults(engine, 'Call `heads.claw_head(shape, L, W)`.') == ['line 1: heads.claw_head: `karat` is not given']


def test_a_fragment_is_held_only_to_the_names():
    engine = Engine(PLANTED)
    assert page_faults(engine, 'Six on its corners: `claw_head(n_claws=6)`; `claw_head(shape, L, ..)`.') == []
    assert page_faults(engine, 'Say `claw_head(prongs=6)`.') == ['line 1: claw_head: no argument `prongs`']
    assert page_faults(engine, 'Call `heads.claw_heads(shape)`.') == ['line 1: heads has no `claw_heads`']
    block = "```python\nrail = lambda y: y\nrail(0)\nheads.claw_head(1, 2, ..)\nheads.claw_head('round', 6, 6)\n```\n"
    assert page_faults(engine, block) == ['line 5: heads.claw_head: `karat` is not given']      # one `..` excuses one call


def test_code_that_leaves_out_a_required_keyword_is_caught():
    engine = Engine(PLANTED)
    source = "from cad import heads as H\nH.claw_head('round', 6, 6)\nH.claw_head('round', 6, 6, karat=18)\n"
    assert code_faults(engine, 'agent/pieces/x/build.py', source) == ['agent/pieces/x/build.py:2: claw_head: `karat` is not given']


def test_the_agents_pages_show_calls_that_run():
    engine = engine_of_the_repository()
    pages = tracked('agent/METHOD.md', 'agent/LIBRARY.md', 'agent/skills/*.md')
    assert len(pages) > 10
    found = [f'{p} {line}' for p in pages for line in page_faults(engine, (ROOT / p).read_text(encoding='utf-8'))]
    assert not found, 'calls on the pages that would not run:\n' + '\n'.join(found)


def test_no_caller_leaves_out_a_required_keyword():
    engine = engine_of_the_repository()
    found = [line for f in tracked('*.py') for line in code_faults(engine, f, (ROOT / f).read_text(encoding='utf-8'))]
    assert not found, 'calls that would not run:\n' + '\n'.join(found)


if __name__ == '__main__':
    failed = 0
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            try:
                test()
                print('ok', name)
            except AssertionError as error:
                failed = 1
                print('FAIL', name, error)
    raise SystemExit(failed)
