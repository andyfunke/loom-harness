"""Python from rows. No model.

job  spec   the spec          rows   the rows frozen for this feature, or null
     node   the feature       picks  {operation: [feature, operation] or null}, what the builder named
     takes  the features create(...) is given, when they are not the ones the feature's contract names first
     module where the host keeps this feature, below `out`; without it, the path in the spec's table

Every operation a row declares, passes on or has a pick for is written here, in one file the model never touches.
The rest are the open spots: they stand empty in a second file, the only one the model writes. It is laid once and
never again. Where the spec has typed ports, or a row says how the feature is opened, the feature is a class behind
`create(...)`, and every argument is held to its type. Elsewhere it is a module of functions."""
import ast
import json
import os
import re
import sys
from pathlib import Path

_legis = os.environ.get('LEGIS') or next(str(p / s) for p in Path(__file__).resolve().parents[2:5] for s in (
    'legis/scripts', 'legis/skills/legis/scripts') if (p / s).is_dir())
sys.path.append(_legis)
import declarants
import holes
import versions
from contracts_gen import pyname

CHECKS = '''"""Holds what comes in and what goes out to the types of the spec. Written by codegen: do not edit."""
import dataclasses
from enum import Enum
from typing import Any

import contracts

EMPTY = {empty}                             # whether the spec lets an identifier be empty
TYPES = {types}


class Bad(ValueError):
    """A value that is not of its type."""


def fit(value: Any, kind: str, at: str) -> Any:
    """The value as this type of the contract: a text that names a member of an enumeration becomes that member."""
    if kind.endswith('?'):
        return None if value is None else fit(value, kind[:-1], at)
    if kind.endswith('[]'):
        if not isinstance(value, (list, tuple)):
            raise Bad(f'{{at}}: a list is needed')
        new = [fit(v, kind[:-2], f'{{at}}[{{i}}]') for i, v in enumerate(value)]
        return value if all(a is b for a, b in zip(new, value)) else type(value)(new)
    if kind.startswith('Map<'):
        if not isinstance(value, dict):
            raise Bad(f'{{at}}: a map is needed')
        return value
    plain = {{'string': str, 'int': int, 'bool': bool, 'bytes': bytes}}.get(kind)
    if plain:
        if not isinstance(value, plain) or plain is int and isinstance(value, bool):
            raise Bad(f'{{at}}: {{kind}} is needed')
        return value
    if kind == 'Handler' and not callable(value):
        raise Bad(f'{{at}}: a callback is needed')
    if kind not in TYPES:
        return value
    what, body = TYPES[kind]
    if what == 'alias':
        if body == 'string' and value == '' and not EMPTY:
            raise Bad(f'{{at}}: a {{kind}} is never empty')
        return fit(value, body, at)
    cls = getattr(contracts, kind)
    if what == 'enum':
        try:
            return cls(value)
        except ValueError:
            raise Bad(f'{{at}}: not a {{kind}}') from None
    if not isinstance(value, cls):
        raise Bad(f'{{at}}: {{kind}} is needed')
    new = {{field: fit(getattr(value, field), each, f'{{at}}.{{field}}') for field, each in body}}
    return value if all(v is getattr(value, k) for k, v in new.items()) else cls(**new)


def given(value: Any, kind: str, at: str) -> Any:
    """What an operation answers: its declared result, or a refusal."""
    refusal = getattr(contracts, 'Refusal', None)
    if refusal and isinstance(value, refusal):
        return fit(value, 'Refusal', at) if 'Refusal' in TYPES else value
    return None if kind == 'void' else fit(value, kind, f'{{at}} answers')
'''


class Unwritten(Exception):
    """Why no row settles this operation after all."""


def types_of(kinds, types):
    """The types these ones are made of, themselves included."""
    todo, found = [*kinds], {}
    while todo:
        for name in re.findall(r'\w+', todo.pop() or ''):
            if name in types and name not in found:
                what, body = found[name] = types[name]
                todo += [t for _, t in body] if what == 'record' else [body] if what == 'alias' else []
    return found


class Inside(ast.NodeTransformer):
    """The code of the rows, as it stands inside the feature."""

    def __init__(self, params, kept, calls, types, words, where):
        self.own, self.kept, self.calls, self.types, self.words, self.where = {*params}, kept, calls, types, words, where
        self.records = set()

    def visit_Name(self, node):
        if node.id in self.kept and node.id not in self.own:
            return ast.Attribute(ast.parse(self.where, mode='eval').body, node.id, node.ctx)
        return node

    def visit_Lambda(self, node):
        return self.inner(node, {a.arg for a in node.args.args})

    def comprehension(self, node):
        return self.inner(node, {n.id for g in node.generators for n in ast.walk(g.target) if isinstance(n, ast.Name)})
    visit_ListComp = visit_GeneratorExp = visit_DictComp = comprehension

    def inner(self, node, names):
        was, self.own = self.own, self.own | names
        node = self.generic_visit(node)
        self.own = was
        return node

    def visit_Attribute(self, node):
        node = self.generic_visit(node)
        node.attr = pyname(node.attr) if node.attr not in ('__class__', '__name__') else node.attr
        return node

    def word(self, node, kind):
        """The word 'gone' as the member of its enum, where the spec gives the place that type."""
        what, body = self.types.get((kind or '').rstrip('?'), ('', []))
        if what == 'enum' and isinstance(node, ast.Constant) and node.value in body:
            self.records.add(kind.rstrip('?'))
            return ast.Attribute(ast.Name(kind.rstrip('?')), pyname(node.value))
        return node

    def visit_Call(self, node):
        node = self.generic_visit(node)
        name = node.func.id if isinstance(node.func, ast.Name) else ''
        if name in self.calls:
            if self.calls[name] is None:
                raise Unwritten(f'nothing it is given has the operation {name}')
            node.func = ast.parse(self.calls[name], mode='eval').body
        elif name[:1].isupper():
            self.records.add(name)
            what, body = self.types.get(name, ('', []))
            said = {k.arg for k in node.keywords}
            if what == 'record' and said - {f for f, _ in body}:
                raise Unwritten(f'{name} has no {", ".join(sorted(said - {f for f, _ in body}))}')
            for field, kind in body if what == 'record' else ():
                if field not in said:
                    if name != 'Refusal' or kind.rstrip('?') != 'string':
                        raise Unwritten(f'the rows leave out {field} of {name}')
                    node.keywords.append(ast.keyword(field, ast.Constant(self.words)))
            for k in node.keywords:
                k.value = self.word(k.value, dict(body).get(k.arg) if what == 'record' else None)
                k.arg = pyname(k.arg)
        return node


def body_of(name, op, kept, calls, types, words, where, gives=None):
    """(the lines of one operation, the records it makes)."""
    tree = ast.parse(versions.source(name, op)).body[0]
    row = {}
    for line in op['lines']:                                         # which row a refusal comes from
        for i in re.findall(r'{(\d+)}', line):
            hole = op['holes'][int(i)]
            if hole[0] == 'RE':
                row.setdefault(hole[1], words.get(hole[2], hole[2]))
    out, made = [], set()
    for step in tree.body:
        if isinstance(step, ast.Assign) and isinstance(step.value, ast.Name) and step.targets[0].id == step.value.id:
            continue                                                 # what stays as it was
        said = next((row[ast.unparse(n)] for n in ast.walk(step) if isinstance(n, (ast.Return, ast.Raise)) and ast.unparse(n) in row), '')
        inside = Inside(op['params'], kept, calls, types, said, where)
        out.append(inside.visit(step))
        made |= inside.records
    if len(out) > 1 and isinstance(out[-1], ast.Return) and ast.unparse(out[-1]) == 'return result' and isinstance(
            out[-2], ast.Assign) and ast.unparse(out[-2].targets[0]) == 'result':
        out[-2:] = [ast.Return(out[-2].value)]
    inside = Inside(op['params'], kept, calls, types, '', where)
    for step in out:
        for n in ast.walk(step):
            if isinstance(n, ast.Return) and n.value:
                n.value = inside.word(n.value, gives)
    made |= inside.records
    return [line for step in out for line in ast.unparse(ast.fix_missing_locations(step)).split('\n')], made


def heads(args, types):
    """`a: str, b: Optional[int] = None`, as contracts_gen.py writes the port."""
    from contracts_gen import py
    out, late = [], True
    for name, kind in reversed(args):
        late = late and bool(kind) and kind.endswith('?')
        out.append(pyname(name) + (': ' + py(kind) if kind and types else '') + (' = None' if late else ''))
    return out[::-1]


def finished(lines, contracts):
    """The file, with exactly the names it uses brought in."""
    used = {n.id for n in ast.walk(ast.parse('\n'.join(lines))) if isinstance(n, ast.Name)}
    own = {n.name for n in ast.parse('\n'.join(lines)).body if isinstance(n, ast.ClassDef)}
    typing, ours = sorted(used & {'Any', 'Callable', 'Optional'}), sorted(n for n in used & contracts if n not in own)
    out = []
    for line in lines:
        if line == 'TYPING':
            out += [f"from typing import {', '.join(typing)}"] if typing else []
        elif line == 'CONTRACTS':
            out += [''] * (out[-1] != '') + [f"from contracts import {', '.join(ours)}"] if ours else []
        else:
            out.append(line)
    text = re.sub(r'\n{4,}', '\n\n\n', '\n'.join(out))
    ast.parse(text)
    return text


def answers(job):
    text = Path(job['spec']).read_text()
    rows = Path(job['rows']).read_text() if job.get('rows') else ''
    made, name, picks = holes.settle(text, rows), job['node'], job.get('picks') or {}
    stop = [s for s in made['stops'] if s['feature'] == name]
    if stop:
        raise ValueError('; '.join(stop[0]['why']))
    feature, types = made['features'][name], made['types']
    if feature.get('told'):
        raise ValueError(f"{name}: how it is created is told in words, so a builder writes it: {feature['told']}")
    feature['takes'] = job.get('takes') or feature['takes']
    path = Path(job.get('module') or feature['path'])
    alone = path.suffix == '.py' and path.name != '__init__.py'
    main = path if path.suffix == '.py' else path / '__init__.py'
    beside, checks = (path.with_name(path.stem + '_open.py'), path.with_name(path.stem + '_checks.py')) if alone else (
        main.parent / '_open.py', main.parent / '_checks.py')
    whole = holes.together(text, rows)
    book = declarants.read(whole, name, tuple(feature['reads'])) if any(
        o['by'] == 'row' for o in feature['operations']) else dict(ops={}, state={}, given={}, fields={}, opening=None)
    words = {r['Row']: r['Source'].replace(' … ', ' ') for r in declarants.table(whole, 'Row', 'Kind', 'Source')}
    kept, opens = book['state'].get(name, {}), feature['opens']
    classy = bool(types or opens)
    ports = {f: made['features'][f]['port'] for f in made['features']}
    handles = [a.id for a in ast.parse(opens, mode='eval').body.args if isinstance(a, ast.Name)] if opens else feature['takes'] if classy else []
    tidy = lambda s: pyname(re.sub(r'\W', '_', re.sub(r'(?<=[a-z])(?=[A-Z])', '_', s)).lower())
    own = {h: 'self._' + tidy(h) for h in handles}
    offered = {}                                                     # operation of an earlier feature -> how it is called here
    for f, one in made['features'].items():
        handle = own.get(f) or own.get(ports[f])
        for o in one['operations']:
            if handle:
                offered[o['name']] = f"{handle}.{o['name']}"
            elif not classy and f in [*feature['takes'], *feature['reads']]:
                offered[o['name']] = o['name']
    if len(handles) == 1:                                            # a port the spec's table does not show
        for g in book['given']:
            offered.setdefault(g, f'{own[handles[0]]}.{g}')
    calls = {g: offered.get(g) for g in book['given']}
    # the spec has a word for a wrong argument when its refusal has a code named invalid
    refuses = dict(map(tuple, types.get('Refusal', ['', []])[1])) == dict(code='RefusalCode', detail='string') and 'invalid' in types['RefusalCode'][1]

    methods, open_, need, imports, used = [], [], set(), set(), set()
    for o in feature['operations']:
        op, by, why = book['ops'].get(o['name']), o['by'], ''
        args, lines = [pyname(a) for a, _ in o['args']], None
        if by == 'row':
            try:
                lines, records = body_of(o['name'], op, kept if classy else {}, calls, types, words, 'self._kept', o['gives'])
                need |= records
            except Unwritten as error:
                why = str(error)
        to = o.get('to') if by == 'passes' else picks.get(o['name']) if by == 'pick' else None
        if to:
            if by == 'pick' and to not in o['choices']:
                raise ValueError(f"{o['name']}: {'/'.join(to)} is none of its choices")
            handle = own.get(to[0]) or own.get(ports[to[0]])
            if handle or not classy:
                lines = [f"return {handle + '.' if handle else ''}{to[1]}({', '.join(args)})"]
                imports |= set() if handle else {(to[0], to[1])}
            else:
                why = f'{to[0]} is not handed to create(...)'
        used |= {(f, g) for g in calls for f in feature['takes'] + feature['reads'] if not classy and lines and any(
            re.search(rf'\b{g}\(', x) for x in lines) and g in {x['name'] for x in made['features'][f]['operations']}}
        spot = lines is None
        if spot:
            lines = [f"return self._open.{o['name']}({', '.join(args)})" if classy else f"return _open.{o['name']}({', '.join(args)})"]
            open_.append(dict(spot=f"{name}/{o['name']}", asks='pick' if by == 'pick' and o['name'] not in picks else 'rule',
                              gives=o['gives'], file=str(beside), **({'choices': o['choices']} if by == 'pick' else {}), **({'why': why} if why else {})))
        guard = []
        if refuses:
            typed = {p for p in args if op and not spot and any(h[0] == 'TY' and f'type({p})' in h[1] for h in op['holes'])}
            for a, kind in o['args']:                                # a row that refuses a wrong kind itself comes first
                if kind and pyname(a) not in typed:
                    guard.append(f'    {pyname(a)} = fit({pyname(a)}, {kind!r}, {a!r})')
            guard = ['try:', *guard, 'except Bad as bad:', "    return Refusal(code=RefusalCode.invalid, detail=str(bad))"] if guard else []
        if refuses and o['gives']:
            tree = ast.parse('def f():\n' + '\n'.join('    ' + x for x in lines))
            for n in ast.walk(tree):
                if isinstance(n, ast.Return) and n.value is not None and not ast.unparse(n.value).startswith('Refusal('):
                    n.value = ast.Call(ast.Name('given'), [n.value, ast.Constant(o['gives']), ast.Constant(o['name'])], [])
            lines = [x[4:] for x in ast.unparse(tree).split('\n')[1:]]
        methods.append((o, spot, guard + lines))

    words_ = [s for s in made['spots'] if s['spot'].startswith(f'{name}/words/')]
    files, some = {}, bool(open_ or words_)
    from contracts_gen import py
    kinds = [t for o in feature['operations'] for t in [*(k for _, k in o['args']), o['gives']] if t]
    if refuses:
        files[str(checks)] = CHECKS.format(empty=declarants.contract(text)[2], types=_table({n: ('record', [[pyname(a), k] for a, k in b]) if w == 'record' else (w, b)
                                                         for n, (w, b) in types_of([*kinds, 'Refusal'], types).items()}))
    contracts = {*types, *(p for p in ports.values() if types and p), *need, *(['LaunchOptions'] if classy else [])}
    pack = lambda p: '.' + p.stem if not alone else p.stem
    note = f'"""{feature["port"] or name} of {name}. Written by codegen from the rows: do not edit.' + (
        f' What no row settles stands in {beside.name}.' if some else '') + '"""'
    if classy:
        ask = [ports[h] or h if h in ports else h for h in handles]
        options = 'LaunchOptions' if 'LaunchOptions' in types or opens and 'LaunchOptions(' in opens else None
        takes = [('options', options)] * bool(options) + [(tidy(h), t) for h, t in zip(handles, ask)]
        orr = lambda g: '' if not types or g is None else ' -> ' + py(g) + (' | Refusal' if 'Refusal' in types and g.rstrip('?') != 'Refusal' else '')
        head = ', '.join([f'{n}: {t}' if types or t == options else n for n, t in takes])
        start, begin = [], book['ops'].get(book['opening']) if opens else None
        if begin:
            call = ast.parse(opens, mode='eval').body
            holder = {k.value.id: f'options.{k.arg}' for a in call.args for k in getattr(a, 'keywords', ()) if isinstance(k.value, ast.Name)}
            for thing, hole in kept.items():
                code = next((line.split(' = ', 1)[1] for line in begin['lines'] if line.startswith(thing + ' = ')), 'None').format(*[h[1] for h in begin['holes']])
                start.append((thing, 'None' if code == thing else re.sub(r'[A-Za-z_]\w*', lambda m: holder.get(m[0], m[0]), code)))
        else:
            hs = [h[1] for h in next(iter(book['ops'].values()))['holes']] if kept else []
            start = [(k, code.format(*hs)) for k, code in kept.items()]
        body = [note, 'from __future__ import annotations', ''] + ['from types import SimpleNamespace'] * bool(kept or some)
        body += ['TYPING', 'CONTRACTS']
        body += [f"from {pack(checks)} import Bad, fit, given" if any(o['args'] for o, _, _ in methods) else f'from {pack(checks)} import given'] if refuses else []
        body += [f'from {pack(beside)} import Open'] if some else []
        cls = (feature['port'] or ''.join(w.title() for w in re.split(r'\W', name))) + 'Feature'
        body += ['', '', f'class {cls}:', f"    def __init__(self, {head}):" if head else '    def __init__(self):']
        inner = [f'self._options = options'] * bool(options) + [f'self._{n} = {n}' for n, _ in takes if n != 'options']
        if kept or some:
            inner += [f"self._kept = SimpleNamespace({', '.join(f'{k}={v}' for k, v in start)})"]
        inner += [f"self._open = Open({', '.join(['self._kept', *(n for n, _ in takes)])})"] if some else []
        body += ['        ' + x for x in inner or ['pass']]
        for o, _, lines in methods:
            body += ['', f"    def {o['name']}({', '.join(['self', *heads(o['args'], types)])}){orr(o['gives'])}:"] + ['        ' + x for x in lines]
        if some:
            body += ['', '    def dispose(self) -> None:', "        close = getattr(self._open, 'dispose', None)", '        if close:', '            close()']
        body += ['', '', f'def create({head}) -> {feature["port"] if types and feature["port"] else cls}:', *([
            f"    made = {cls}({', '.join(n for n, _ in takes)})", '    return made._open.around(made)'] if words_ else [
            f"    return {cls}({', '.join(n for n, _ in takes)})"]), '']
        shell = ['"""What no row of this feature settles. This is the one file to write in."""', 'from __future__ import annotations', '',
                 'TYPING', 'CONTRACTS', '', '',
                 'class Open:', f"    def __init__(self, kept: Any, {head}):" if head else '    def __init__(self, kept: Any):',
                 '        self.kept = kept' + (f"                     # {', '.join(kept)}: shared with the rows' operations" if kept else ''),
                 *(f'        self.{n} = {n}' for n, _ in takes)]
        for o, spot, _ in methods:
            if spot:
                shell += ['', f"    def {o['name']}({', '.join(['self', *heads(o['args'], types)])}){orr(o['gives'])}:", f"        raise NotImplementedError('{name}/{o['name']}')"]
    else:
        body, module = [note], versions.module(dict(book, given={}, name=None, fields={}), name) if book['ops'] else ''
        files_of = {f: Path(made['features'][f]['path']).stem for f in made['features']}
        body += [''] + ['import sys', ''] * some + ['CONTRACTS'] * bool(need) + [
            f'from {files_of[f]} import {g}' for f, g in sorted(used | imports)] + [f'import {beside.stem}'] * some
        body += [''] * (len(body) > 2) + [x for x in module.split('\n') if re.match(r'\w+ = ', x)]
        if some:
            body += ['', f'_open = {beside.stem}.Open(sys.modules[__name__])']
        for o, spot, lines in methods:
            sets = [] if spot else [k for k in kept if any(re.match(rf'\s*{k} = ', x) for x in lines)]
            text_ = [f"    global {', '.join(sets)}"] if sets else []
            body += ['', '', f"def {o['name']}({', '.join(heads(o['args'], types))}):", *text_, *('    ' + x for x in lines)]
        body += ['', '', f"globals().update(_open.around({{{', '.join(f'{n!r}: {n}' for n in (o['name'] for o, _, _ in methods))}}}))"] if words_ else []
        body += ['']
        shell = ['"""What no row of this feature settles. This is the one file to write in."""', '', '', 'class Open:', '    def __init__(self, kept):',
                 '        self.kept = kept' + (f"                     # {', '.join(kept)}: shared with the rows' operations" if kept else '')]
        for o, spot, _ in methods:
            if spot:
                shell += ['', f"    def {o['name']}({', '.join(['self', *heads(o['args'], types)])}):", f"        raise NotImplementedError('{name}/{o['name']}')"]
    if words_:                                                       # a sentence of no single operation wraps them all
        shell += ['', '    def around(self, port):' if classy else '    def around(self, operations):',
                  '        # The operations as the caller gets them. Wrap here what a sentence says of several of them.',
                  '        return ' + ('port' if classy else 'operations')]
    files[str(main)] = finished(body, contracts)
    laid = Path(job['out']) / beside
    if some and not laid.exists():                                   # the model's file: laid once, and never the engine's again
        laid.parent.mkdir(parents=True, exist_ok=True)
        laid.write_text(finished([*shell, ''], contracts), encoding='utf8')
    if some and any(s['spot'] == f'{name}/keeps' for s in made['spots']):
        open_.insert(0, dict(spot=f'{name}/keeps', asks='keeps', gives=None, file=str(beside)))
    open_ += [dict(s, file=str(beside)) for s in words_]
    return dict(answers={'from the rows': files}, shows=lambda name: True, does=lambda name: name, open=open_)


def _table(types):
    return '{' + ''.join(f'\n    {n!r}: {json.dumps([w, b])},' for n, (w, b) in types.items()) + '\n}'
