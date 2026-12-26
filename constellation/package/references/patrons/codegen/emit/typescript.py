"""TypeScript from the rows of one feature. No model, and nothing about any app.

job   node, out, spec, and if there are any: rows (rows frozen apart from the spec), picks {operation: [feature, operation] or null},
      takes [feature], when create(…) is given others than the contract names, without ['html'] to leave to the model what a
      screen draws, module when the host keeps this feature elsewhere below out than the spec's table says

Laid  index.ts    the feature, written whole each time. A path that is a file, such as web/fee.ts, is that file itself.
      screen.ts   when rows draw something: see html.py. For web/fee.ts it is web/fee_screen.ts.
      open.ts     only when a spot is left, and only once: one empty function for each spot. The model fills it. For
                  web/fee.ts it is web/fee_open.ts.

A spec with typed ports gives `create(…)`, which returns the feature's port: its arguments are the ports its contract
names, in that order, or what an Opening row says. Without typed ports the operations are plain functions of the module.
The rows are written in Python's own words, and mean what they mean there: `//` rounds down, `%` takes the sign of the
divisor, `len` counts characters, lists and records are equal when their parts are. Where JavaScript means something
else the code says it in JavaScript's words, with a helper of its own in the file when one word is not enough.
A whole number past 2**53 can not be held by JavaScript: it is refused with a RangeError, never rounded.
What can not be written is left open by name. It is never guessed."""
import ast
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, os.environ.get('LEGIS') or str(next((p for up in Path(__file__).resolve().parents[1:4] for p in (
    up / 'legis/skills/legis/scripts', up / 'legis/scripts') if p.exists()), '')))
import contracts_gen
import declarants
import holes
import versions
from emit import html
from lang.typescript import (HELPERS, OWN_ERRORS, PLAIN, Cannot, closes, Code, Feature, flat, lower, quoted,
                             spoken, Writer, written)


# --- one operation, line by line
def words(row):
    """The sentence a row stands for, as plain text."""
    return '. '.join(p.strip().rstrip('.') for p in re.sub(r'\s+', ' ', row.get('Source', '').replace('`', '')).split(' … '))


def targets(node):
    return {n.id for x in ast.walk(node) if isinstance(x, ast.Assign) for n in x.targets}


def full(node):
    """Whether an if … elif … ends with else."""
    while isinstance(node, ast.If):
        if not node.orelse:
            return False
        node = node.orelse[0]
    return True


class Operation:
    """The lines of one operation from its rows."""

    def __init__(self, feature, name, op, sources, strict):
        self.f, self.op, self.name, self.sources, self.strict = feature, op, name, sources, strict
        self.w = Writer(feature, dict(zip(op['params'], feature.takes[name])), strict)
        self.gives, self.tree = [], ast.parse(versions.source(name, op)).body[0].body
        self.rows = iter(r for r, *_ in versions.refusals(op))
        self.often = {}
        for x in ast.walk(ast.Module(self.tree, [])):
            if isinstance(x, ast.Assign):
                self.often[x.targets[0].id] = self.often.get(x.targets[0].id, 0) + 1

    def lines(self):
        body, out = self.tree, []
        if ast.unparse(body[-1]) == 'return result':
            body = body[:-1]
        last = body[-1] if body and targets(body[-1]) == {'result'} and sum(targets(s) == {'result'} for s in body) == 1 else None
        i = 0
        while i < len(body):
            s = body[i]
            if self.refuses(s):
                tests, row = [s.test], next(self.rows)
                while i + 1 < len(body) and self.refuses(body[i + 1]) and ast.unparse(body[i + 1].body[0]) == ast.unparse(s.body[0]) and \
                        self.op['holes'] and self.ahead(row):
                    i += 1
                    tests.append(body[i].test)
                out += self.refusal(tests, s.body[0], row)
            elif s is last:
                out += self.answer(s)
            else:
                out += self.line(s, body[i + 1:])
            i += 1
        if last is None and any(targets(s) == {'result'} for s in body):
            out.append(f"return {self.result(ast.Name('result'))};")
        elif last is None:
            raise Cannot('no row gives the answer')
        return out

    def refuses(self, s):
        return isinstance(s, ast.If) and not s.orelse and isinstance(s.body[0], (ast.Raise, ast.Return))

    def ahead(self, row):
        """The next refusal belongs to the same row: take it along."""
        found = next(self.rows, None)
        if found == row:
            return True
        self.rows = iter([*([found] if found else []), *self.rows])
        return False

    def refusal(self, tests, gives, row):
        w, why = self.w, words(self.sources.get(row, {}))
        test = w.chain(tests, '||', 1)
        before = set(w.there)
        for t in tests:                                              # inside, a single test holds
            w.there |= w.settled(t, True) if len(tests) == 1 else set()
            self.known(t, len(tests) == 1)
        if isinstance(gives, ast.Raise):
            name = gives.exc.id
            if name not in OWN_ERRORS and name not in self.f.errors:
                self.f.errors.append(name)
            line = f'throw new {name}({quoted(why)});'
        elif isinstance(gives.value, ast.Call) and isinstance(gives.value.func, ast.Name) and gives.value.func.id[0].isupper():
            code = w.record(gives.value, why, True)
            self.gives.append(code.type)
            line = f'return {code};'
        elif isinstance(gives.value, ast.Name) and self.is_refusal(tests, gives.value.id):
            line = f'return {self.f.name(gives.value.id)};'
        else:
            line = f'return {self.result(gives.value)};'
        w.there = before
        for t in tests:
            w.there |= w.settled(t, False)
            self.known(t, False)
        return [f'if ({test}) {line}']

    def is_refusal(self, tests, name):
        return len(tests) == 1 and isinstance(tests[0], ast.Compare) and ast.unparse(tests[0].left) == f'{name}.__class__.__name__'

    def known(self, test, holds):
        """After `if (isRefusal(x)) return`, x is what it was asked for."""
        if not holds and isinstance(test, ast.Compare) and isinstance(test.left, ast.Attribute) and test.left.attr == '__name__':
            self.w.refusing.discard(ast.unparse(test.left.value.value))

    def result(self, node):
        w = self.w
        whole = isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id[0].isupper()
        code = w.record(node, None, True) if whole else w.ex(node)
        declared = self.f.gives.get(self.name)
        if code.type[0] == 'refusable':
            code = Code(code.text, code.type[1], code.tight)
        elif isinstance(node, ast.Name) and node.id in w.refusing:
            pass
        else:
            code = w.table(code) if declared is None or w.f.base(declared)[0] != 'table' else code
        if declared is not None:
            return w.fits(code, declared, f'{self.name} answers').within(0)
        self.gives.append(code.type)
        return code.within(0)

    def answer(self, s):
        """The last lines: every branch gives its answer at once."""
        if isinstance(s, ast.Assign):
            return [f'return {self.result(s.value)};']
        out, before = [], set(self.w.there)
        while isinstance(s, ast.If):
            test = self.w.truth(s.test)
            held = set(self.w.there)
            self.w.there |= self.w.settled(s.test, True)
            out.append(f'if ({test}) return {self.result(s.body[0].value)};')
            self.w.there = held | self.w.settled(s.test, False)
            if not s.orelse:
                out.append("throw new Error('no row gives an answer here');")
                break
            s = s.orelse[0]
        else:
            out.append(f'return {self.result(s.value)};')
        self.w.there = before
        return out

    def line(self, s, after):
        w = self.w
        if isinstance(s, ast.Assign):
            name = s.targets[0].id
            if isinstance(s.value, ast.Name) and s.value.id == name:
                return []
            code = w.ex(s.value)
            more = []
            if code.type[0] == 'refusable':
                if name in self.f.kept:
                    raise Cannot(f'{ast.unparse(s.value)} may be refused, and no row says what is kept then')
                code = Code(code.text, code.type[1], code.tight)
                if any(isinstance(n, ast.Attribute) and n.attr == '__class__' and ast.unparse(n.value) == name for a in after for n in ast.walk(a)):
                    w.refusing.add(name)
                else:                                                # a refusal goes on to whoever asked
                    self.f.imports.add('isRefusal')
                    more = [f'if (isRefusal({self.f.name(name)})) return {self.f.name(name)};']
            else:
                code = w.table(code)
            return [self.put(name, code, bool(more) or name in w.refusing), *more]
        if isinstance(s, ast.If):
            out, all_, held = [], full(s), set(w.there)
            names = [n for n in sorted(targets(s)) if n not in self.f.kept]
            fresh = [n for n in names if n not in w.local]
            made = {n: '?' for n in names}
            word = 'if'
            while True:
                last = not isinstance(s, ast.If)
                test = None if last else w.truth(s.test)
                before = set(w.there)
                if not last:
                    w.there |= w.settled(s.test, True)
                inner = []
                for x in [s] if last else s.body:
                    if isinstance(x, ast.Assign) and x.targets[0].id in names:
                        code = w.table(w.ex(x.value))
                        if code.type[0] == 'refusable':
                            raise Cannot(f'{ast.unparse(x.value)} may be refused, and no row says what then')
                        made[x.targets[0].id] = self.f.meet(made[x.targets[0].id], ('words', *code.words) if code.words else code.type)
                        inner.append(f'{self.f.name(x.targets[0].id)} = {code};')
                    elif isinstance(x, ast.Break):
                        inner.append('break;')
                    else:
                        inner += self.line(x, [])
                out += [f"{word} {'{' if last else f'({test}) {{'}", *('  ' + x for x in inner)]
                w.there = before | (w.settled(s.test, False) if not last else set())
                if last or not s.orelse:
                    break
                many = s.orelse
                s, word = (many[0], '} else if') if isinstance(many[0], ast.If) else (many, '} else')
                if isinstance(s, list):
                    if len(s) > 1:
                        s = ast.If(ast.Constant(True), s, [])
                        inner = [x for y in s.body for x in (self.line(y, []) if not isinstance(y, ast.Break) else ['break;'])]
                        out += ['} else {', *('  ' + x for x in inner)]
                        break
                    s = s[0]
            out.append('}')
            w.there = held
            for k in targets(ast.Module(self.tree, [])) & {*self.f.kept}:
                w.there -= {x for x in w.there if k in re.findall(r'\w+', x)}
            for n in names:
                w.local[n] = made[n] if n in fresh else self.f.meet(made[n], w.local[n])
            w.loose |= set() if all_ else {*fresh}
            return [f'let {self.f.name(n)}: {self.f.say(w.local[n]) if self.strict else "?"}{" | undefined" * (n in w.loose)};' for n in fresh] + out
        if isinstance(s, ast.For):
            often = w.number(s.iter.args[0])
            moved = targets(s)
            w.there -= {x for x in w.there if moved & {*re.findall(r'\w+', x)}}
            inner = [x for y in s.body for x in self.line(y, [])]
            return [f'for (let turn = {often}; turn > 0; turn -= 1) {{', *('  ' + x for x in inner), '}']
        raise Cannot(f'no words for {ast.unparse(s)}')

    def whole(self, name, t):
        """The type of a part over every line that sets it: the lenient pass has seen them all."""
        return self.f.meet(self.f.parts.get((self.name, name), '?'), t)

    def put(self, name, code, asked=False):
        w = self.w
        w.there = {x for x in w.there if name not in re.findall(r'\w+', x)}
        if name in self.f.kept:
            self.f.kept[name] = self.f.meet(self.f.kept[name], ('words', *code.words) if code.words else code.type)
            if self.f.base(self.f.kept[name])[0] == 'opt' and code.type != 'none' and code.type[0] != 'opt':
                w.there.add(name)
            return f'kept.{name} = {code.within(0)};'
        new = name not in w.local
        t = ('words', *code.words) if code.words else code.type
        w.local[name] = t if new else self.f.meet(w.local[name], t)
        w.loose.discard(name)
        shape = ''
        if new and self.strict and (self.often[name] > 1 or any(x[0] in ('name', 'words') for x in flat(t))) and not asked:
            shape = ': ' + self.f.say(self.whole(name, t))
        return f"{('const ' if self.often[name] == 1 else 'let ') if new else ''}{self.f.name(name)}{shape} = {code.within(0)};"


# --- the feature
def seen(feature, value):
    """The type of a value a row writes out; a record teaches its fields."""
    if isinstance(value, declarants.Record):
        name = type(value).__name__
        if name not in feature.types:
            known = feature.made.setdefault(name, {})
            for k, v in value.__dict__.items():
                known[k] = feature.meet(known.get(k, '?'), seen(feature, v))
        return 'name', name
    if isinstance(value, dict):
        k = v = '?'
        for a, b in value.items():
            k, v = feature.meet(k, seen(feature, a)), feature.meet(v, seen(feature, b))
        return 'map', k, v
    if isinstance(value, (list, tuple)):
        t = '?'
        for v in value:
            t = feature.meet(t, seen(feature, v))
        return 'list', t
    return {bool: 'bool', int: 'int', float: 'int', str: 'str', type(None): 'none'}[type(value)]


def learn(feature):
    """Types no port states, from what the rows give and get."""
    book = feature.book
    for name, op in book['ops'].items():
        feature.takes[name] = [feature.known(t) for _, t in feature.ports[name][0]] if name in feature.ports else ['?'] * len(op['params'])
    for run in book['examples']:
        refused = run['want'][0] == 'refuses' or run['want'][0] in book['refuse']
        for n, (called, *given) in enumerate(run['run']):
            name = called.split('(')[-1].rstrip(')')
            if name in feature.takes and name not in feature.ports and not (refused and n == len(run['run']) - 1):
                feature.takes[name] = [feature.meet(a, seen(feature, v)) for a, v in zip(feature.takes[name], given)]
        if run['want'][0] in book['fields'] and run['want'][0] not in feature.types:
            known = feature.made.setdefault(run['want'][0], {})
            for k, v in run['want'][1]:
                known[k] = feature.meet(known.get(k, '?'), seen(feature, v))
    for name, (_, gives) in feature.ports.items():
        feature.gives[name] = feature.known(gives)
    codes = [h[1] for h in next(iter(book['ops'].values()))['holes']] if book['ops'] else []
    feature.starts = {k: ast.parse(c.format(*codes), mode='eval').body for k, c in book['state'].get(feature.node, {}).items()}
    feature.kept = dict.fromkeys(feature.starts, '?')
    opening = book['opening'] and book['ops'][book['opening']]
    feature.given, feature.opened = {}, []
    if opening:                                                      # `create(LaunchOptions(seed=seed), CardParser)`
        for a in ast.parse(opening['opens'], mode='eval').body.args:
            feature.opened += [a.func.id] if isinstance(a, ast.Call) else []     # given even where no row uses it
            for k in getattr(a, 'keywords', ()):
                if isinstance(k.value, ast.Name):
                    feature.given[k.value.id] = (a.func.id, k.arg)
    was = None
    while was != (feature.kept, feature.made):                       # what one operation keeps shows what the next one finds
        was = dict(feature.kept), {k: dict(v) for k, v in feature.made.items()}
        w = Writer(feature, {p: feature.fields(r)[f] for p, (r, f) in feature.given.items()}, False)
        for k, code in feature.starts.items():
            code = w.table(w.ex(code))
            feature.kept[k] = feature.meet(feature.kept[k], ('words', *code.words) if code.words else code.type)
        for name, op in book['ops'].items():
            if 'opens' not in op:
                try:
                    one = Operation(feature, name, op, {}, False)
                    one.lines()
                    feature.parts.update({(name, k): v for k, v in one.w.local.items()})
                except (Cannot, StopIteration):                      # said by name when it is written for good
                    pass
    feature.used, feature.imports, feature.errors = set(), set(), []


def signature(feature, args, types=None):
    """`id: Id, limit?: number` as the contract writes it."""
    last = max([i for i, (_, t) in enumerate(args) if not (t or '').endswith('?')], default=-1)
    out = []
    for i, (a, t) in enumerate(args):
        real = spoken(t) if t else types[i]
        if t and t.endswith('?') and i > last:
            out.append(f'{feature.name(a)}?: {feature.say(real[1])}')
        else:
            out.append(f'{feature.name(a)}: {feature.say(real)}')
    return ', '.join(out)


def fit(feature, t, x, made):
    """The test that x is a t, or '' when there is nothing to ask. made: the functions it needs."""
    if t[0] == 'name' and feature.types.get(t[1], ' ')[0] == 'alias':
        inner = fit(feature, spoken(feature.types[t[1]][1]), x, made)
        return f"{inner} && {x} !== ''" if feature.full and feature.known(t[1]) == 'str' else inner
    t = feature.base(t)
    if t[0] == 'opt':
        inner = fit(feature, t[1], x, made)
        return inner and f'({x} === undefined || {x} === null || {inner})'
    if t in PLAIN:
        return {'int': f'Number.isSafeInteger({x})', 'none': ''}.get(t, f"typeof {x} === '{PLAIN[t]}'")
    if t[0] == 'words':
        return f"[{', '.join(map(quoted, t[1:]))}].includes({x} as string)"
    if t[0] == 'any':
        return {'unknown': '', 'any': f"typeof {x} === 'object' && {x} !== null"}.get(t[1], f"typeof {x} === 'function'")
    if t[0] == 'list':
        inner = fit(feature, t[1], 'x', made)
        return f'Array.isArray({x})' + (f' && {x}.every((x: unknown) => {inner})' if inner else '')
    if t[0] == 'table':
        inner = fit(feature, t[2], 'x', made)
        return f"typeof {x} === 'object' && {x} !== null" + (f' && Object.values({x}).every((x: unknown) => {inner})' if inner else '')
    if t[1] not in made:
        made[t[1]] = ''
        raw = [(f, spoken(u)) for f, u in feature.types[t[1]][1]] if t[1] in feature.types else feature.made[t[1]].items()
        parts = [p for p in (fit(feature, u, f'record.{f}', made) for f, u in raw) if p]
        feature.imports.add('type ' + t[1])
        made[t[1]] = f"""function is{t[1]}Record(value: unknown): value is {t[1]} {{
  if (typeof value !== 'object' || value === null) return false;
  const record = value as Record<string, unknown>;
  return {(chr(10) + '    && ').join(parts) or 'record !== undefined'};
}}"""
    return f'is{t[1]}Record({x})'


def asked_for(feature, t):
    """A type in plain words: `t: a list of text is needed`."""
    if feature.full and t[0] == 'name' and feature.types.get(t[1], ' ')[0] == 'alias' and feature.known(t[1]) == 'str':
        return 'text that is not empty'
    t = feature.known(t) if isinstance(t, str) and t not in PLAIN else feature.base(t)
    if t[0] == 'words':
        return ' or '.join(t[1:])
    if t[0] == 'opt':
        return f'{asked_for(feature, t[1])} or nothing'
    if t[0] == 'list':
        return f'a list, each {asked_for(feature, t[1])},'
    if t[0] == 'table':
        return f'a table, each value {asked_for(feature, t[2])},'
    if t[0] == 'any':
        return {'unknown': 'anything', 'any': 'an element'}.get(t[1], 'a function')
    return {'str': 'text', 'int': 'a whole number', 'bool': 'true or false'}.get(t) or t[1]


def gate(feature, name, args, made):
    """Every argument against its type, the way the ports refuse. Where a row asks for the type itself, the row answers."""
    if not feature.refusal:
        return []
    code = feature.base(feature.fields('Refusal').get('code', '?'))
    if code != 'str' and not (code[0] == 'words' and 'invalid' in code) or {*feature.fields('Refusal')} != {'code', 'detail'}:
        return []
    asked = {re.match(r'type\((\w+)\)', h[1])[1] for h in feature.book['ops'].get(name, {'holes': ()})['holes'] if re.match(r'type\(\w+\)', h[1])}
    out = []
    for a, t in args:
        test = a not in asked and fit(feature, spoken(t), feature.name(a), made)
        if test:
            test = f'!{test}' if closes(re.sub(r'^[\w.]+', '', test) or 'x') or re.fullmatch(r'[\w.]+\(.*\)', test) and closes(test[test.index('('):]) or re.fullmatch(r'\[[^\]]*\]\.includes\([^()]*\)', test) else f'!({test})'
            test = re.sub(r"^!\(typeof (\S+) === ('\w+')\)$", r'typeof \1 !== \2', test)
            out.append(f"if ({test}) return {{ code: 'invalid', detail: {quoted(f'{a}: {asked_for(feature, spoken(t))} is needed')} }};")
    return out


def broken(line, most=120):
    """A long line as several: the condition above what it leads to, an object field by field."""
    if len(line) <= most:
        return [line]
    test = re.match(r'if \(', line)
    if test and line[-1] != '{':
        end = next(i for i in range(4, len(line) + 1) if closes(line[3:i]))
        return [line[:end] + ' {', *('  ' + x for x in broken(line[end + 1:])), '}']
    found = re.fullmatch(r'(return|kept\.\w+ =|const \w+ =|let \w+ =) \{ (.*) \};', line)
    if found:
        parts, depth, quote = [''], 0, ''
        for i, c in enumerate(found[2]):
            quote = ('' if quote == c and found[2][i - 1] != '\\' else quote) if quote else c if c in '\'`' else ''
            depth += 0 if quote else (c in '[({') - (c in '])}')
            if c == ',' and not depth and not quote:
                parts.append('')
            else:
                parts[-1] += c
        return [found[1] + ' {', *(f'  {x.strip()},' for x in parts), '};']
    return [line]


def indented(lines, by='  '):
    return [by + x if x else x for x in lines]


def emit(node, text, rows, picks, out, takes=None, screens=True, module=None):
    """-> ({path: text}, the open file's (path, text) or None, open spots)"""
    made = holes.settle(text, rows)
    stopped = [s['why'] for s in made['stops'] if s['feature'] == node]
    if stopped:
        raise ValueError(f'{node}: ' + '; '.join(map(str, stopped[0])))
    this = made['features'][node]
    if this.get('told'):
        raise ValueError(f"{node}: how it is created is told in words, so a builder writes it: {this['told']}")
    path = Path(module or this['path'])
    path = path.parent if path.name == 'index.ts' else path
    alone = path.suffix in ('.ts', '.tsx', '.js')
    index = path if alone else path / 'index.ts'
    drawing = path.with_name(path.stem + '_screen.ts') if alone else path / 'screen.ts'
    apart = path.with_name(path.stem + '_open.ts') if alone else path / 'open.ts'
    whole = holes.together(text, rows)
    try:
        types, ports = contracts_gen.parse(text)
    except ValueError:
        types, ports = {}, []
    ports = {n: {o: (a, g) for o, a, g in ops} for n, ops in ports}
    typed = this['port'] in ports
    near = {w: (lower(made['features'][w]['port']), made['features'][w]['port'], ports[made['features'][w]['port']])
            for w in dict.fromkeys([*(this['takes'] if takes is None else takes), *this['reads']]) if made['features'][w]['port'] in ports} if typed else {}
    ruled = any(o['by'] == 'row' for o in this['operations'])
    book = declarants.read(whole, node, tuple(holes.reads(text).get(node, {}))) if ruled else dict(
        ops={}, examples=[], refuse=set(), fields={}, state={}, given={}, opening=None)
    found = html.screens(whole, node) if screens else []
    if found and not typed:
        raise ValueError(f'{node}: a feature that draws needs typed ports and shared types')
    said = {}
    if not typed:                                                    # a plain table of ports still states the types
        said = {o['name']: ([tuple(a) for a in o['args']], o['gives']) for o in this['operations'] if all(t for _, t in o['args']) and o['gives']}
        named = lambda t: any(x[0] == 'name' for x in flat(spoken(t)))
        said = {n: (a, g) for n, (a, g) in said.items() if not any(named(t) for _, t in a) and not named(g)}
    f = Feature(node, book, types, ports[this['port']] if typed else said, near, typed)
    f.full = typed and not declarants.contract(text)[2]              # the spec says that identifiers are never empty
    if book['opening'] and not typed:
        raise ValueError(f'{node}: a feature that is opened needs typed ports and shared types')
    learn(f)
    if found:
        if 'port' in {h for h, *_ in near.values()}:
            raise ValueError(f'{node}: a port it is given can not be called port, the name of its own')
        f.taken |= {'port', 'drawn', 'screen', 'rules'}
    sources = {r['Row']: r for r in declarants.table(whole, 'Row', 'Kind', 'Declares')}

    kept, starts = {}, []
    w = Writer(f, {p: f.fields(r)[x] for p, (r, x) in f.given.items()}, True)
    for k, code in f.starts.items():
        try:
            kept[k] = f.say(f.kept[k])
        except Cannot as why:
            raise ValueError(f'{node}: {k}: {why}') from None
        value = w.table(w.ex(code))
        starts.append(f'{k}: {value.within(0)}')
    spots = {s['spot']: dict(s, file=str(apart)) for s in made['spots'] if s['spot'].split('/')[0] == node}
    bodies, checks, stubs = [], {}, []
    for o in this['operations']:
        name, args = o['name'], [tuple(a) for a in o['args']]
        if name == book['opening']:
            continue
        inside = typed and name in ports[this['port']]               # a row may state a rule that is no operation of the port
        spot, draws = f'{node}/{name}', next((r[0]['Row'] for n, r in found if n == name), '')
        to = o.get('to') if o['by'] == 'passes' else picks.get(name) if o['by'] == 'pick' else None
        if to and o['by'] == 'pick' and list(to) not in o['choices']:
            raise ValueError(f'{spot}: {to} is none of the choices')
        lines, note = None, ''
        if draws:
            if o['by'] == 'row':
                raise ValueError(f'{draws}: {name} has rows of its own already')
            lines, note = [f"return drawn.{name}({', '.join(f.name(a) for a, _ in args)});"], draws
            spots.pop(spot, None)
        elif o['by'] == 'row':
            keep = set(f.used), set(f.imports), list(f.errors)
            try:
                one = Operation(f, name, book['ops'][name], sources, True)
                lines = one.lines()
                rows_of = [r for r in o['rows'] if r and any(h[2] == r for h in book['ops'][name]['holes']) and sources[r]['Operation'].startswith(f'`{name}(')]
                note = ', '.join(rows_of)
                gives = f.say(spoken(o['gives'])) if name in f.gives else union(f, one.gives)
                head = signature(f, args if inside else [(a, None) for a, _ in args], f.takes[name])
            except Cannot as why:
                f.used, f.imports, f.errors = keep
                spots[spot] = dict(spot=spot, asks='rule', gives=o['gives'], file=str(apart), why=str(why))
                lines = None
        elif to and to[0] in near:
            handle, _, theirs = near[to[0]]
            lines, note = [f"return {handle}.{to[1]}({', '.join(f.name(a) for a, _ in args)});"], f'{to[0]} {to[1]}'
            spots.pop(spot, None)
        if lines is None or o['by'] != 'row':
            try:
                known = args if all(t for _, t in args) else [(a, None) for a, _ in args]
                head, gives = signature(f, known, f.takes.get(name) or ['?'] * len(args)), f.say(spoken(o['gives'])) if o['gives'] else 'unknown'
            except Cannot:                                           # nothing states them: the model does
                head, gives = ', '.join(f'{f.name(a)}: any' for a, _ in args), 'any'
        gives = {'undefined': 'void'}.get(gives, gives) if o['gives'] in ('void', 'None') else gives
        if f.refusal and inside and gives not in ('Refusal', 'unknown'):
            f.imports.add('type Refusal')
            gives += ' | Refusal'
        if lines is None:
            lines = [f"return open.{f.name(name)}({', '.join(['here', *(f.name(a) for a, _ in args)])});"]
            stubs.append((spots[spot], f"export function {f.name(name)}({', '.join(['here: Here', *([head] if head else [])])}): {gives} {{"))
        bodies.append((name, head, gives, note, [x for line in (gate(f, name, args, checks) if inside else []) + lines for x in broken(line)]))
    around = [s for k, s in spots.items() if k.startswith(f'{node}/words/')]
    for s in spots.values():
        if s['spot'] == f'{node}/keeps' and not stubs and not around:
            s['done'] = True
    spots = {k: s for k, s in spots.items() if not s.pop('done', False)}
    is_open = bool(stubs or around)

    # -- the text
    folder = Path(out)
    up = next((os.path.relpath(p / 'contracts/index.ts', index.parent) for p in index.parents if (folder / p / 'contracts/index.ts').exists()),
              'contracts/index.ts' if alone or index.parent == Path('.') else '../contracts/index.ts')
    up = up if up[0] == '.' else './' + up
    used = {'type ' + p for _, p, _ in near.values()} | ({'type ' + this['port']} if typed else set())
    f.imports |= used | {f'type {r}' for r in f.opened}
    order = lambda names: ', '.join(sorted(names, key=lambda n: n.removeprefix('type ').lower()))
    top = [f'// Written by Codegen from the rows of {node}. Change the rows, not this file.']
    if f.typed:
        top.append(f"import {{ {order(f.imports)} }} from '{up}';")
    if found:
        top.append(f"import * as screen from './{drawing.name}';")
    if is_open:
        top.append(f"import * as open from './{apart.name}';")
    top.append('')
    for name in f.errors:
        top += [f'export class {name} extends Error {{', f"  name = '{name}';", '}', '']
    for name, fields in f.made.items():
        top += [f'export interface {name} {{', *(f'  {k}: {f.say(t)};' for k, t in fields.items()), '}', '']
    if is_open and not kept:
        top += ['export interface Kept {}', '']
    elif kept:
        top += [f"{'export ' * is_open}interface Kept {{", *(f"  {k}: {t};" for k, t in kept.items()), '}', '']
    if is_open:
        top += ['/** What a function of the open file can reach. */', 'export interface Here {', '  kept: Kept;', '  own: open.Own;',
                *(f'  {h}: {p};' for h, p, _ in near.values()), '}', '']
    if around and not typed:
        top += ['export interface Operations {', *(f'  {n}({h}): {g};' for n, h, g, *_ in bodies), '}', '']
    for name in [h for h in HELPERS if h in f.used]:
        top += [HELPERS[name], '']
    for text_ in checks.values():
        top += [text_, '']
    state = []
    if kept or is_open:
        state += [f"const kept: Kept = {{{(' ' + ', '.join(starts) + ' ') if starts else ''}}};"] if len(', '.join(starts)) < 100 else [
            'const kept: Kept = {', *(f'  {s},' for s in starts), '};']
    if is_open:
        state.append(f"const here: Here = {{ {', '.join(['kept', 'own: open.own()', *(h for h, *_ in near.values())])} }};")
    methods, rules = [], []
    for name, head, gives, note, lines in bodies:
        (rules if typed and name not in ports[this['port']] else methods).extend([f'// {note}'] * bool(note) + [f'{name}({head}): {gives} {{', *indented(lines), '},'])
    port = this['port'] if typed else 'Operations'
    if typed:
        first = [f'{f.name(lower(r))}: {r}' for r in dict.fromkeys(f.opened)]
        inner = [f'const {f.name(p)} = {f.name(lower(r))}.{x};' for p, (r, x) in f.given.items()] + state
        handles = [f'{h}: {p}' for h, p, _ in near.values()]
        start = f'const port: {port} =' if found else 'return'
        inner += ['const rules = {', *indented(rules), '};'] * bool(rules)
        given = ', '.join([*(h for h, *_ in near.values()), 'port', *['rules'] * bool(rules)])
        last = ['const drawn = {', *(f'  {n}: screen.{n}({{ {given} }}),' for n, _ in found), '};', 'return port;'] if found else []
        top += [f"export function create({', '.join([*first, *handles])}): {port} {{", *indented(inner),
                *indented([f"{start} {'open.around(' * bool(around)}{{", *indented(methods), f"}}{', here)' * bool(around)};", *last]), '}']
    elif around:
        top += [*state, 'const operations: Operations = open.around({', *indented(methods), '}, here);', '',
                *(f'export const {n} = operations.{n};' if f.name(n) == n else f'const {n}_ = operations.{n};\nexport {{ {n}_ as {n} }};' for n, *_ in bodies)]
    else:
        top += [*state, *[''] * bool(state)]
        for name, head, gives, note, lines in bodies:
            real = f.name(name)
            top += [f'// {note}'] * bool(note) + [f"{'export ' * (real == name)}function {real}({head}): {gives} {{", *indented(lines), '}']
            top += [f'export {{ {real} as {name} }};'] * (real != name) + ['']
        while not top[-1]:
            top.pop()
    files = {str(index): '\n'.join(top) + '\n'}
    if found:
        files[str(drawing)] = html.write(node, found, this['port'], ports[this['port']], types, [(h, p) for h, p, _ in near.values()], up,
                                         [f'{n}({h}): {g};' for n, h, g, *_ in bodies if n not in ports[this['port']]])

    if not is_open:
        return files, None, []
    names = sorted({x for x in f.imports if x != 'isRefusal' and any(re.search(rf'\b{x[5:]}\b', head) for _, head in stubs) or around and x == f'type {port}'})
    low = [f"// The spots of {node} that no row fills. Fill every function here; {index.name} calls them and is not yours to change.",
           f"import type {{ Here{', Operations' * bool(around and not typed)} }} from './{index.name}';"]
    if names and typed:
        low.append(f"import type {{ {', '.join(n[5:] for n in names)} }} from '{up}';")
    low += ['', '/** What this feature keeps between calls and no row says. */', 'export interface Own {}', '',
            'export function own(): Own {', '  return {};', '}']
    for s, head in stubs:
        why = s.get('why') or ('one of ' + ', '.join(' '.join(c) for c in s['choices']) + ', or your own' if s.get('choices') else '')
        low += ['', f"/** {s['spot']}{': ' * bool(why)}{why} */", head, f"  throw new Error('open: {s['spot']}');", '}']
    if around:
        low += ['', '/** Wrap the operations a sentence is about; the others stay as they are.', *(f" *  - {s['words']}" for s in around), ' */',
                f'export function around(port: {port}, here: Here): {port} {{', '  return port;', '}']
    return files, (str(apart), '\n'.join(low) + '\n'), list(spots.values())


def union(f, types):
    """What an operation gives, over all its answers."""
    out = '?'
    try:
        for t in types:
            out = f.meet(out, t)
        return f.say(out)
    except Cannot:
        return ' | '.join(dict.fromkeys(f.say(t) for t in types))


def answers(job):
    files, apart, spots = emit(job['node'], Path(job['spec']).read_text(), Path(job['rows']).read_text() if job.get('rows') else '',
                               job.get('picks') or {}, job['out'], job.get('takes'),
                               'html' not in (job.get('without') or []), job.get('module'))
    if apart and not (Path(job['out']) / apart[0]).exists():         # the model's file: laid once, and never among `files`
        target = Path(job['out']) / apart[0]
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(apart[1])
    return dict(answers={'rows': files}, shows=lambda name: True, does=lambda name: name, open=spots)
