"""What a row's formula says, in TypeScript's words. No model, and nothing about any app.

Feature   the types of one feature: what the contract names, what the rows show, how each is written
Writer    one formula, from the row's Python words to TypeScript, with its type. What it can't write raises Cannot.
HELPERS   small functions a file gets only when one of its formulas needs them"""
import ast
import json
import re

import versions

HELPERS = {
    'whole': '''/** Exact or not at all, and never minus zero. */
function whole(value: number): number {
  if (Math.abs(value) > Number.MAX_SAFE_INTEGER) throw new RangeError(`too large to count exactly: ${value}`);
  return value + 0;
}''',
    'need': '''/** What must be there by now. */
function need<T>(value: T): NonNullable<T> {
  if (value === undefined || value === null) throw new TypeError('nothing is there yet');
  return value;
}''',
    'at': '''/** One item, counted from the end when the number is below zero. */
function at<T>(items: readonly T[], place: number): T {
  const real = place < 0 ? items.length + place : place;
  if (!(real in items)) throw new RangeError(`no item ${place}`);
  return items[real]!;
}''',
    'under': '''/** What stands under a key that must be there. */
function under<K, V>(table: ReadonlyMap<K, V>, key: K): V {
  if (!table.has(key)) throw new RangeError(`nothing under ${String(key)}`);
  return table.get(key)!;
}''',
    'over': '''/** How many whole times b goes into a, rounded down. */
function over(a: number, b: number): number {
  if (b === 0) throw new RangeError('division by zero');
  return Math.floor(a / b) + 0;
}''',
    'rest': '''/** What is left of a then, with the sign of b. */
function rest(a: number, b: number): number {
  if (b === 0) throw new RangeError('division by zero');
  return a - b * Math.floor(a / b) + 0;
}''',
    'restBig': '''/** The same after a sum too large for a number. */
function restBig(a: bigint, by: number): number {
  const b = BigInt(by), left = a % b;
  return Number(left !== 0n && left < 0n !== b < 0n ? left + b : left);
}''',
    'overBig': '''/** Whole times b goes into a sum too large for a number, rounded down. */
function overBig(a: bigint, by: number): number {
  return whole(Number((a - BigInt(restBig(a, by))) / BigInt(by)));
}''',
    'compare': '''type Key = number | string | boolean | readonly Key[];
/** Text by its characters, lists part by part. */
function compare(a: Key, b: Key): number {
  if (typeof a === 'string' && typeof b === 'string') {
    return compare(Array.from(a, (c) => c.codePointAt(0)!), Array.from(b, (c) => c.codePointAt(0)!));
  }
  if (typeof a === 'object' && typeof b === 'object') {
    for (let i = 0; i < a.length && i < b.length; i += 1) {
      const parts = compare(a[i]!, b[i]!);
      if (parts !== 0) return parts;
    }
    return a.length - b.length;
  }
  return Number(a) - Number(b);
}''',
    'most': '''/** The first item that no other one beats. sign 1: the largest, -1: the smallest. */
function most<T>(items: readonly T[], sign: 1 | -1, by: (item: T) => Key): T {
  if (items.length === 0) throw new RangeError('no items');
  return items.reduce((best, item) => (sign * compare(by(item), by(best)) > 0 ? item : best));
}''',
    'same': '''/** Equal part by part. */
function same(a: unknown, b: unknown): boolean {
  if (a === b || (a ?? undefined) === (b ?? undefined)) return true;
  if (typeof a !== 'object' || typeof b !== 'object' || a === null || b === null) return false;
  if (Array.isArray(a) !== Array.isArray(b) || a instanceof Map !== b instanceof Map) return false;
  const parts = (x: object): Map<unknown, unknown> =>
    new Map([...(x instanceof Map ? x : Object.entries(x))].filter(([, v]) => v !== undefined));
  const [one, two] = [parts(a), parts(b)];
  return one.size === two.size && [...one].every(([k, v]) => two.has(k) && same(v, two.get(k)));
}''',
    'bare': '''/** Without these characters at both ends. */
function bare(text: string, off: string): string {
  const all = [...text], from = all.findIndex((c) => !off.includes(c));
  return from < 0 ? '' : all.slice(from, all.findLastIndex((c) => !off.includes(c)) + 1).join('');
}'''}
WITH = {'most': ('compare',), 'overBig': ('restBig', 'whole')}
WORDS = set('''break case catch class const continue debugger default delete do else enum export extends false finally for function if
import in instanceof new null return super switch this throw true try typeof var void while with yield let static await async
implements interface package private protected public arguments eval around undefined NaN Infinity kept own open here turn event
Math Number Array Map BigInt Object String Error TypeError RangeError Set Symbol Promise isRefusal create'''.split()) | {*HELPERS, 'Key'}
OWN_ERRORS = {'TypeError', 'RangeError', 'Error', 'SyntaxError', 'ReferenceError'}
PLAIN = {'str': 'string', 'int': 'number', 'bool': 'boolean', 'none': 'undefined'}


class Cannot(ValueError):
    """This row can not be written in TypeScript; the message says why."""


class Code:
    """TypeScript text, the type of its value, and how tightly it binds (9 = never needs brackets)."""

    def __init__(self, text, type, tight=9, words=()):
        self.text, self.type, self.tight, self.words = text, type, tight, words      # words: the only texts it can be

    def __str__(self):
        return self.text

    def within(self, tight):
        return self.text if self.tight >= tight else f'({self.text})'


def quoted(text):
    return "'" + json.dumps(text, ensure_ascii=False)[1:-1].replace('\\"', '"').replace("'", "\\'") + "'"


def lower(name):
    return name[0].lower() + name[1:]


# --- types: 'str' 'int' 'bool' 'none' '?' and ('list', T) ('map', K, V) ('table', K, V) ('tuple', T…) ('opt', T) ('name', N) ('any', text)
# 'map' is a Map in the code; 'table' is the Record<K, V> a contract speaks of. '?' is not known yet.

def spoken(text):
    """A type as the spec writes it."""
    text = text.strip().removesuffix(' or Refusal')
    for end, how in (('?', 'opt'), ('[]', 'list')):
        if text.endswith(end):
            return how, spoken(text[:-len(end)])
    pair = re.fullmatch(r'(?:Map<|dict\[)(.+?),\s*(.+)[>\]]', text)
    if pair:
        return 'table', spoken(pair[1]), spoken(pair[2])
    many = re.fullmatch(r'(?:tuple|list)\[(.+?)(?:, \.\.\.)?\]', text)
    if many:
        return 'list', spoken(many[1])
    return {'string': 'str', 'str': 'str', 'int': 'int', 'float': 'int', 'bool': 'bool', 'void': 'none', 'None': 'none', 'bytes': 'str',
            'Json': ('any', 'unknown'), 'Element': ('any', 'any'), 'Handler': ('any', '(...args: any[]) => any')}.get(text, ('name', text))


def written(t):
    """The same type in TypeScript."""
    if isinstance(t, str):
        if t == '?':
            raise Cannot('no row and no port shows what kind of value this is')
        return PLAIN[t]
    how, *of = t
    if how == 'words':
        return ' | '.join(map(quoted, of))
    if how in ('name', 'any'):
        return of[0]
    if how == 'list':
        inner = written(of[0])
        return (f'({inner})' if ' ' in inner else inner) + '[]'
    if how == 'tuple':
        return '[' + ', '.join(map(written, of)) + ']'
    if how == 'opt':
        return written(of[0]) + ' | undefined'
    return {'map': 'Map', 'table': 'Record'}[how] + f'<{written(of[0])}, {written(of[1])}>'


def tell(t):
    names = {'str': 'text', 'int': 'a number', 'bool': 'yes or no', 'none': 'nothing', '?': 'unknown', 'list': 'a list', 'map': 'a table',
             'table': 'a table', 'tuple': 'a list', 'opt': 'perhaps nothing'}
    return names.get(t) or names.get(t[0]) or ('text' if t[0] == 'words' else t[1])


def flat(t):
    return [t] if isinstance(t, str) or t[0] in ('name', 'any') else [y for x in t[1:] for y in flat(x)]


class Feature:
    """What is known about the feature while it is written: its types, its ports and the names it uses."""

    def __init__(self, node, book, types, ports, near, typed):
        self.node, self.book, self.types, self.typed = node, book, types, typed
        self.near = {w: (h, p, {o: ([(x, self.known(t)) for x, t in a], self.known(g)) for o, (a, g) in ops.items()})
                     for w, (h, p, ops) in near.items()}             # producer -> (handle, port, {operation: (args, answer)})
        self.ports = ports                                           # operation -> (args, answer), of this feature
        self.used, self.imports, self.errors, self.made = set(), set(), [], {}
        self.refusal = typed and 'Refusal' in types and types['Refusal'][0] == 'record'
        self.taken = WORDS | {h for h, *_ in near.values()}
        self.kept, self.takes, self.gives, self.parts = {}, {}, {}, {}

    def name(self, word):
        return word + '_' if word in self.taken else word

    def base(self, t):
        """A name of the spec as what stands behind it. Records stay names; an enum is ('words', …)."""
        t = self.known(t[1]) if t[0] == 'name' else t
        return ('words', *self.types[t[1]][1]) if t[0] == 'name' and self.types.get(t[1], ' ')[0] == 'enum' else t

    def meet(self, a, b):
        """The one type both values have. Cannot when there is none."""
        meet = self.meet
        if a == b or b == '?':
            return a
        if a == '?':
            return b
        if 'none' in (a, b):
            t = b if a == 'none' else a
            return t if t[0] == 'opt' else ('opt', t)
        if a[0] == 'opt' or b[0] == 'opt':
            return 'opt', meet(a[1] if a[0] == 'opt' else a, b[1] if b[0] == 'opt' else b)
        one, two = self.base(a), self.base(b)
        if 'words' in (one[0], two[0]) and {one[0], two[0]} <= {'words', 's'}:      # words of the rows among those of the spec
            for x, y, name in ((one, two, a), (two, one, b)):
                if name[0] == 'name' and y[0] == 'words' and {*y[1:]} <= {*x[1:]}:
                    return name
            return 'str' if 's' in (one[0], two[0]) or 'name' in (a[0], b[0]) else ('words', *dict.fromkeys(one[1:] + two[1:]))
        if 'tuple' in (a[0], b[0]) and {a[0], b[0]} <= {'tuple', 'list'}:
            one, two = (x[1:] if x[0] == 'tuple' else None for x in (a, b))
            if one and two and len(one) == len(two):
                return 'tuple', *map(meet, one, two)
            inner = '?'
            for t in (*(one or a[1:]), *(two or b[1:])):
                inner = meet(inner, t)
            return 'list', inner
        if a[0] == b[0] and a[0] in ('list', 'map', 'table'):
            return a[0], *map(meet, a[1:], b[1:])
        if {a[0], b[0]} == {'map', 'table'}:
            return 'map', *map(meet, a[1:], b[1:])
        raise Cannot(f'one value is {tell(a)} here and {tell(b)} there')

    def known(self, text):
        """A type of the spec with every name that is only another name for something plain replaced by it."""
        def plain(t):
            if t[0] == 'name' and t[1] in self.types and self.types[t[1]][0] == 'alias':
                return plain(spoken(self.types[t[1]][1]))
            return t if isinstance(t, str) or t[0] in ('name', 'any') else (t[0], *map(plain, t[1:]))
        return plain(spoken(text))

    def fields(self, name):
        if name in self.types:
            return {f: self.known(t) for f, t in self.types[name][1]}
        return self.made.get(name)

    def say(self, t):
        def go(t):
            if t[0] == 'name':
                if self.typed and t[1] in self.types:
                    self.imports.add('type ' + t[1])
                elif t[1] not in self.made:
                    raise Cannot(f'no table says what {t[1]} is')
            elif not isinstance(t, str) and t[0] not in ('any', 'words'):
                for x in t[1:]:
                    go(x)
        go(t)
        return written(t)

    def help(self, name):
        self.used |= {name, *WITH.get(name, ())}
        return name


class Writer:
    """One operation. Names it can see: the inputs and parts in `local`, the kept things, the operations it is given."""

    def __init__(self, feature, local, strict):
        self.f, self.local, self.strict, self.there = feature, dict(local), strict, set()
        self.refusing = set()                                        # parts that may still hold a refusal
        self.loose = set()                                           # parts that only some branch set

    # -- values
    def ex(self, node):
        found = getattr(self, 'ex_' + type(node).__name__, None)
        if not found:
            raise Cannot(f'no words for {ast.unparse(node)}')
        return found(node)

    def ex_Expression(self, node):
        return self.ex(node.body)

    def ex_Constant(self, node):
        v = node.value
        if v is None:
            return Code('undefined', 'none')
        if isinstance(v, bool):
            return Code('true' if v else 'false', 'bool')
        if isinstance(v, str):
            return Code(quoted(v), 'str', words=(v,))
        if isinstance(v, (int, float)):
            if isinstance(v, int) and abs(v) >= 2 ** 53:
                raise Cannot(f'{v} is larger than JavaScript counts exactly')
            return Code(repr(v), 'int')
        raise Cannot(f'no words for {v!r}')

    def ex_Name(self, node):
        n = node.id
        if n in self.loose:
            return Code(f"{self.f.help('need')}({self.f.name(n)})", self.local[n])
        if n in self.local:
            return Code(self.f.name(n), self.local[n])
        if n in self.f.kept:
            return Code(f'kept.{n}', self.f.kept[n])
        raise Cannot(f'{n} is not set yet')

    def ex_Attribute(self, node):
        if node.attr == '__class__':
            raise Cannot(f'no words for {ast.unparse(node)}')
        of = self.sure(node.value)
        t = self.f.base(of.type)
        if t == '?' and not self.strict:
            return Code('?', '?')
        fields = self.f.fields(t[1]) if t[0] == 'name' else None
        name = node.attr if fields is None or node.attr in fields else node.attr.removesuffix('_')
        if not fields or name not in fields:
            raise Cannot(f'{tell(of.type)} has no {node.attr}')
        return self.table(Code(f'{of.within(9)}.{name}', fields[name]))

    def table(self, code):
        """A Record of the contract, read as a Map."""
        t = self.f.base(code.type)
        if t[0] != 'table':
            return code
        key = self.f.base(t[1])
        entries = f'Object.entries({code})' + ('' if key != 'int' else '.map(([k, v]) => [Number(k), v] as const)')
        return Code(f'new Map<{self.f.say(t[1])}, {self.f.say(t[2])}>({entries})' if self.strict else '?', ('map', t[1], t[2]))

    def value(self, node):
        code = self.ex(node)
        if isinstance(node, ast.Name) and node.id in self.refusing:
            raise Cannot(f'{node.id} may be a refusal here')
        return self.table(code)

    def sure(self, node):
        """The value, and that it is there."""
        code = self.value(node)
        if code.type == 'none':
            if self.strict:
                raise Cannot(f'{ast.unparse(node)} is always nothing')
            return Code('?', '?')
        t = self.f.base(code.type)
        if t[0] != 'opt':
            return code
        if ast.unparse(node) in self.there:
            return Code(code.within(9) + '!', t[1])
        return Code(f"{self.f.help('need')}({code})", t[1])

    def kind(self, code):
        """What the value is made of: str, int, bool, list, map, tuple, name, any or ?"""
        t = self.f.base(code.type)
        return 'str' if t[0] == 'words' else t if isinstance(t, str) else t[0]

    def number(self, node):
        code = self.sure(node)
        if self.kind(code) not in ('int', '?'):
            raise Cannot(f'{ast.unparse(node)} is {tell(code.type)}, not a number')
        return code

    def ex_UnaryOp(self, node):
        if isinstance(node.op, ast.Not):
            return Code('!' + self.truth(node.operand).within(8), 'bool', 8)
        inner = node.operand
        if isinstance(inner, ast.Constant):
            return Code(f'-{inner.value}', 'int', 8)
        if isinstance(inner, ast.BinOp) and isinstance(inner.op, ast.FloorDiv) and isinstance(
                inner.left, ast.UnaryOp) and isinstance(inner.left.op, ast.USub):        # -(-a // b) rounds up
            a, b = self.number(inner.left.operand), self.number(inner.right)
            if isinstance(inner.right, ast.Constant) and inner.right.value:
                return Code(f"{self.f.help('whole')}(Math.ceil({a.within(6)} / {b.within(7)}))", 'int')
            return Code(f"0 - {self.f.help('over')}(0 - {a.within(6)}, {b})", 'int', 5)
        return Code(f'0 - {self.number(inner).within(6)}', 'int', 5)

    def never_below_zero(self, node):
        if isinstance(node, ast.BinOp):
            return not isinstance(node.op, ast.Sub) and self.never_below_zero(node.left) and self.never_below_zero(node.right)
        return isinstance(node, ast.Constant) and node.value >= 0 or isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == 'len'

    def big(self, node):
        """The same number as a BigInt."""
        if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Sub, ast.Mult)):
            sign, tight = {ast.Add: ('+', 5), ast.Sub: ('-', 5), ast.Mult: ('*', 6)}[type(node.op)]
            a, b = self.big(node.left), self.big(node.right)
            return Code(f'{a.within(tight)} {sign} {b.within(tight + 1)}', 'int', tight)
        if isinstance(node, ast.Constant) and type(node.value) is int:
            return Code(f'{node.value}n', 'int')
        return Code(f'BigInt({self.number(node)})', 'int')

    def ex_BinOp(self, node):
        op = type(node.op)
        many = lambda n: any(isinstance(x, ast.BinOp) and isinstance(x.op, ast.Mult) for x in ast.walk(n))
        if op in (ast.FloorDiv, ast.Mod):
            left = self.sure(node.left)
            if op is ast.Mod and self.kind(left) == 'str':
                raise Cannot(f'no words for {ast.unparse(node)}')
            left, right = self.number(node.left), self.number(node.right)
            word, plain = 'rest' if op is ast.Mod else 'over', isinstance(node.right, ast.Constant) and node.right.value > 0
            if many(node.left):                                      # the product may be too large before it is made small
                return Code(f"{self.f.help(word + 'Big')}({self.big(node.left)}, {right})", 'int')
            if plain and op is ast.FloorDiv:
                return Code(f'Math.floor({left.within(6)} / {right.within(7)})', 'int')
            if plain and self.never_below_zero(node.left):
                return Code(f'{left.within(6)} % {right}', 'int', 6)
            return Code(f'{self.f.help(word)}({left}, {right})', 'int')
        a, b = self.sure(node.left), self.sure(node.right)
        one, two = self.kind(a), self.kind(b)
        if op is ast.Add and {one, two} <= {'list', 'tuple', '?'} and {one, two} != {'?'}:
            t = self.f.meet(('list', '?'), self.f.meet(a.type if one != '?' else ('list', '?'), b.type if two != '?' else ('list', '?')))
            part = lambda c: c.text[1:-1] if c.text[0] == '[' and c.text[-1] == ']' and closes(c.text) else f'...{c.within(2)}'
            return Code('[' + ', '.join(x for x in (part(a), part(b)) if x) + ']', t)
        if op is ast.Add and {one, two} == {'str'}:
            return Code(f'{a.within(5)} + {b.within(6)}', 'str', 5)
        if op is ast.Mult and {one, two} == {'str', 'int'}:
            text, times = (a, b) if one == 'str' else (b, a)
            return Code(f'{text.within(9)}.repeat(Math.max(0, {times}))', 'str')
        if '?' in (one, two) and not self.strict:
            return Code('?', a.type if two == '?' else b.type)
        if {one, two} != {'int'} or op not in (ast.Add, ast.Sub, ast.Mult):
            raise Cannot(f'{ast.unparse(node)} puts {tell(a.type)} and {tell(b.type)} together')
        sign, tight = {ast.Add: ('+', 5), ast.Sub: ('-', 5), ast.Mult: ('*', 6)}[op]
        code = Code(f'{a.within(tight)} {sign} {b.within(tight + (sign != "+"))}', 'int', tight)
        return Code(f"{self.f.help('whole')}({code})", 'int')if op is ast.Mult else code

    def ex_BoolOp(self, node):
        sign, tight = ('||', 1) if isinstance(node.op, ast.Or) else ('&&', 2)
        many = [self.value(v) for v in node.values]
        kinds = [self.kind(Code('', self.f.base(m.type)[1] if self.f.base(m.type)[0] == 'opt' else m.type)) for m in many]
        if {*kinds} != {'bool'} and {*kinds} <= {'str', 'int', 'bool'}:       # `a or b` gives a or b itself, here as there
            t = '?'
            for m in many:
                last = m is many[-1] or sign == '&&'
                t = self.f.meet(t, m.type if last or m.type[0] != 'opt' else m.type[1])
            return Code(f' {sign} '.join(m.within(tight + 1) for m in many), t, tight)
        if {*kinds} != {'bool'} or any(m.type[0] == 'opt' for m in many):
            left, *rest = node.values
            right = rest[0] if len(rest) == 1 else ast.BoolOp(node.op, rest)
            return self.ex_IfExp(ast.IfExp(left, left, right) if tight == 1 else ast.IfExp(left, right, left))
        return self.chain(node.values, sign, tight)

    def chain(self, nodes, sign, tight):
        """Conditions one after the other: each knows what the ones before it settled."""
        before, out = set(self.there), []
        for n in nodes:
            out.append(self.truth(n))
            self.there |= self.settled(n, sign == '&&')
        self.there = before
        return out[0] if len(out) == 1 else Code(f' {sign} '.join(c.within(tight + 1) for c in out), 'bool', tight)

    def settled(self, test, holds):
        """What is surely there once the test holds, or once it does not."""
        if isinstance(test, ast.UnaryOp) and isinstance(test.op, ast.Not):
            return self.settled(test.operand, not holds)
        if isinstance(test, ast.BoolOp):
            if isinstance(test.op, ast.And) == holds:
                return set().union(*(self.settled(v, holds) for v in test.values))
            return set()
        if isinstance(test, ast.Compare) and len(test.ops) == 1 and isinstance(test.comparators[0], ast.Constant) and test.comparators[0].value is None:
            return {ast.unparse(test.left)} if isinstance(test.ops[0], (ast.IsNot, ast.NotEq)) == holds else set()
        return {ast.unparse(test)} if holds and isinstance(test, (ast.Name, ast.Attribute)) else set()

    def truth(self, node):
        """What Python takes the value for in a condition."""
        code = self.value(node)
        t, there = self.f.base(code.type), []
        if t[0] == 'opt':
            there, code = [f'{code.within(9)} != null'], Code(code.within(9) + '!', t[1])
        what = self.kind(code)
        if what == 'none':
            return Code('false', 'bool')
        test = {'bool': code, 'int': Code(f'{code.within(4)} !== 0', 'bool', 3), 'str': Code(f"{code.within(4)} !== ''", 'bool', 3),
                'list': Code(f'{code.within(9)}.length > 0', 'bool', 4), 'map': Code(f'{code.within(9)}.size > 0', 'bool', 4),
                'name': Code('true', 'bool'), '?': None if self.strict else code}.get(what)
        if test is None:
            raise Cannot(f'{ast.unparse(node)} is {tell(code.type)}, not yes or no')
        if not there:
            return test
        return Code(there[0], 'bool', 3) if what == 'name' else Code(f'{there[0]} && {test.within(3)}', 'bool', 2)

    def ex_IfExp(self, node):
        test, before = self.truth(node.test), set(self.there)
        self.there = before | self.settled(node.test, True)
        a = self.value(node.body)
        self.there = before | self.settled(node.test, False)
        b = self.value(node.orelse)
        self.there = before
        t = self.f.meet(a.type, b.type)
        if ast.unparse(node.body) == ast.unparse(node.test) and a.type[0] == 'opt':       # `x or 0`: x is there
            a, t = Code(a.within(9) + '!', a.type[1]), self.f.meet(a.type[1], b.type)
        return Code(f'{test.within(1)} ? {a.within(1)} : {b.within(0)}', t, 0, a.words and b.words and a.words + b.words)

    def ex_Compare(self, node):
        sides = [node.left, *node.comparators]
        if len(node.ops) > 1:
            return Code(' && '.join(self.one(a, op, b).within(3) for a, op, b in zip(sides, node.ops, sides[1:])), 'bool', 2)
        return self.one(node.left, node.ops[0], node.comparators[0])

    def one(self, left, op, right):
        no = isinstance(op, (ast.NotEq, ast.IsNot, ast.NotIn))
        if isinstance(left, ast.Attribute) and left.attr == '__name__':       # type(x) is Refusal
            what, word = left.value.value, ast.literal_eval(right)
            code = self.ex(what)
            if word != 'Refusal' or not self.f.refusal:
                raise Cannot(f'{ast.unparse(what)} can not be told apart from a {word}')
            self.f.imports.add('isRefusal')
            return Code('!' * no + f'isRefusal({code})', 'bool', 8 if no else 9)
        if isinstance(left, ast.Call) and isinstance(left.func, ast.Name) and left.func.id == 'type':
            return self.typed(left.args[0], [n.id for n in right.elts])
        if isinstance(op, (ast.In, ast.NotIn)):
            return self.among(left, right, no)
        for a, b in ((left, right), (right, left)):
            if isinstance(b, ast.Constant) and b.value is None:
                code = self.value(a)
                if self.strict and code.type[0] not in ('o', 'n', '?') and self.f.base(code.type)[0] not in ('opt', 'any', 'none', '?'):
                    return Code('true' if no else 'false', 'bool')
                return Code(f"{code.within(4)} {'!=' if no else '=='} null", 'bool', 3)
        if not isinstance(op, (ast.Eq, ast.NotEq, ast.Is, ast.IsNot)):
            a, b, sign = self.sure(left), self.sure(right), versions.ASKS[type(op)]
            kinds = {self.kind(a), self.kind(b)}
            if kinds <= {'int', '?'}:
                return Code(f'{a.within(5)} {sign} {b.within(5)}', 'bool', 4)
            if kinds == {'str'} or kinds <= {'list', 'tuple'}:
                return Code(f"{self.f.help('compare')}({a}, {b}) {sign} 0", 'bool', 4)
            raise Cannot(f'{tell(a.type)} and {tell(b.type)} have no order')
        a, b = self.value(left), self.value(right)
        for x, y in ((a, right), (b, left)):
            if isinstance(y, ast.Constant) and isinstance(y.value, bool) and self.kind(x) == 'bool':
                return Code(x.text, 'bool', x.tight) if y.value != no else Code('!' + x.within(8), 'bool', 8)
            if isinstance(y, (ast.Tuple, ast.List)) and not y.elts and self.kind(x) == 'list':
                return Code(f"{x.within(9)}.length {'!==' if no else '==='} 0", 'bool', 3)
        self.f.meet(a.type if self.kind(a) != 'str' else 'str', b.type if self.kind(b) != 'str' else 'str')
        for x, y in ((a, right), (b, left)):
            t = self.f.base(x.type)
            if t[0] == 'words' and isinstance(y, ast.Constant) and y.value not in t[1:]:
                if x.type[0] == 'words':                             # the rows' own words: never this one
                    return Code('true' if no else 'false', 'bool')
                raise Cannot(f'{y.value!r} is none of the words of {x.type[1]}')
        flat = lambda c: self.kind(c) in ('str', 'int', 'bool', '?')
        loose = lambda c: flat(c) or self.kind(c) == 'opt' and self.kind(Code('', self.f.base(c.type)[1])) in ('str', 'int', 'bool')
        if flat(a) and loose(b) or flat(b) and loose(a):
            return Code(f"{a.within(4)} {'!==' if no else '==='} {b.within(4)}", 'bool', 3)
        return Code('!' * no + f"{self.f.help('same')}({a}, {b})", 'bool', 8 if no else 9)

    def typed(self, what, words):
        """type(x) not in (int,)"""
        code = self.ex(what)
        x = code.within(9)
        test = {'int': f'!Number.isSafeInteger({code})', 'str': f"typeof {x} !== 'string'", 'list': f'!Array.isArray({code})',
                'dict': f'!({x} instanceof Map)', 'bool': f"typeof {x} !== 'boolean'"}
        if len(words) != 1 or words[0] not in test:
            raise Cannot(f"no words for type {' or '.join(words)}")
        if words[0] == 'dict' and self.f.base(code.type)[0] != 'map':
            return Code(f"typeof {x} !== 'object' || {x} === null || Array.isArray({code})", 'bool', 1)
        return Code(test[words[0]], 'bool', 8)

    def among(self, left, right, no):
        one, many = self.value(left), self.sure(right)
        kind, bang = self.kind(many), '!' * no
        if kind == 'str':
            return Code(f'{bang}{many.within(9)}.includes({self.sure(left)})', 'bool', 8)
        if kind == 'map':
            return Code(f'{bang}{many.within(9)}.has({one})', 'bool', 8)
        if kind == 'tuple' or kind == 'list':
            inner = many.type[1] if kind == 'list' else '?'
            if self.kind(one) in ('str', 'int', 'bool'):
                self.f.meet(('list', 'str' if self.kind(one) == 'str' else one.type), ('list', 'str' if self.kind(Code('', inner)) == 'str' else inner))
                if isinstance(right, (ast.List, ast.Tuple)) and self.f.base(one.type)[0] == 'words':
                    many = Code(f'({many} as {self.f.say(one.type)}[])', many.type)
                return Code(f'{bang}{many.within(9)}.includes({one})', 'bool', 8)
            x, = self.free('x')
            return Code(f"{bang}{many.within(9)}.some(({x}) => {self.f.help('same')}({x}, {one}))", 'bool', 8)
        if kind == '?' and not self.strict:
            return Code('?', 'bool')
        raise Cannot(f'nothing can be in {tell(many.type)}')

    def items(self, node):
        """What a loop over the value goes through: (list as code, type of one item)."""
        code = self.sure(node)
        kind = self.kind(code)
        if kind == 'list':
            return code, code.type[1] if code.type[0] == 'list' else self.f.base(code.type)[1]
        if kind == 'tuple':
            return code, self.f.meet(('list', '?'), code.type)[1]
        if kind == 'str':
            return Code(f'[...{code.within(2)}]', ('list', 'str')), 'str'
        if kind == 'map':
            return Code(f'[...{code.within(9)}.keys()]', ('list', code.type[1])), code.type[1]
        if kind == '?' and not self.strict:
            return code, '?'
        raise Cannot(f'{ast.unparse(node)} is {tell(code.type)}, not a list')

    def free(self, *words):
        """Names for a small function that no name in sight has."""
        seen, out = {self.f.name(n) for n in self.local}, []
        for w in words:
            while w in seen or w in self.f.taken - {'event', 'turn'}:
                w += '_'
            out.append(w)
            seen.add(w)
        return out

    def arrow(self, target, t, body):
        """`(x) => …` with x known inside; body() writes what it gives."""
        def bind(node, t):
            if isinstance(node, ast.Name):
                self.local[node.id] = t
                return self.f.name(node.id)
            t = self.f.base(t)
            parts = t[1:] if t[0] == 'tuple' else [t[1] if t[0] == 'list' else '?'] * len(node.elts)
            return '[' + ', '.join(bind(n, p) for n, p in zip(node.elts, parts, strict=True)) + ']'
        before, there = dict(self.local), set(self.there)
        names = {n.id for n in ast.walk(target) if isinstance(n, ast.Name)}
        self.there = {x for x in there if not names & {*re.findall(r'\w+', x)}}
        head = bind(target, t)
        made = body()
        self.local, self.there = before, there
        text = made.text if made.text[0] != '{' else f'({made})'
        return f'({head}) => {text}', made.type

    def ex_ListComp(self, node, last=None):
        """[e for x in xs if c]. last: what to do with each item instead of e."""
        def step(i):
            g = node.generators[i]
            many, t = self.items(g.iter)
            text = many.within(9)
            for n, test in enumerate(g.ifs):
                was = set(self.there)
                for earlier in g.ifs[:n]:
                    self.there |= self.settled(earlier, True)
                text += f'.filter({self.arrow(g.target, t, lambda: self.truth(test))[0]})'
                self.there = was
            held = set().union(*(self.settled(x, True) for x in g.ifs)) if g.ifs else set()

            def inside():
                self.there |= held
                return step(i + 1) if i + 1 < len(node.generators) else self.value(node.elt)
            if i + 1 == len(node.generators) and isinstance(node.elt, ast.Name) and isinstance(g.target, ast.Name) and node.elt.id == g.target.id:
                return Code(text, ('list', t))
            fn, gives = self.arrow(g.target, t, inside)
            return Code(f"{text}.{'flatMap' if i + 1 < len(node.generators) else 'map'}({fn})", gives if i + 1 < len(node.generators) else ('list', gives))
        return step(0)

    ex_GeneratorExp = ex_ListComp

    def ex_DictComp(self, node):
        pairs = self.ex_ListComp(ast.ListComp(ast.Tuple([node.key, node.value], ast.Load()), node.generators))
        inner = pairs.type[1]
        k, v = inner[1:] if inner[0] == 'tuple' else (inner[1], inner[1])
        return self.mapped(pairs.text, k, v)

    def mapped(self, pairs, k, v):
        self.key(k)
        if not self.strict:
            return Code('?', ('map', k, v))
        return Code(f'new Map<{self.f.say(k)}, {self.f.say(v)}>({pairs})', ('map', k, v))

    def key(self, k):
        if self.strict and self.kind(Code('', k)) not in ('str', 'int', 'bool'):
            raise Cannot(f'{tell(k)} as the key of a table')

    def ex_Dict(self, node):
        parts, k, v = [], '?', '?'
        for key, value in zip(node.keys, node.values):
            if key is None:
                many = self.sure(value)
                if self.kind(many) == 'map':
                    k, v = self.f.meet(k, many.type[1]), self.f.meet(v, many.type[2])
                parts.append(f'...{many.within(2)}')
            else:
                a, b = self.value(key), self.value(value)
                k, v = self.f.meet(k, a.type), self.f.meet(v, b.type)
                parts.append(f'[{a}, {b}]')
        if not parts:
            return Code('new Map()', ('map', '?', '?'))
        return self.mapped('[' + ', '.join(parts) + ']', k, v)

    def ex_List(self, node):
        made = [self.value(e) for e in node.elts if not isinstance(e, ast.Starred)]
        if len(made) != len(node.elts):
            code = None
            for e in node.elts:
                part = ast.Call(ast.Name('list'), [e.value], []) if isinstance(e, ast.Starred) else ast.List([e], ast.Load())
                code = part if code is None else ast.BinOp(code, ast.Add(), part)
            return self.ex(code)
        text, t = '[' + ', '.join(map(str, made)) + ']', '?'
        try:
            for m in made:
                t = self.f.meet(t, m.type)
            return Code(text, ('list', t))
        except Cannot:
            return Code(text, ('tuple', *(m.type for m in made)))

    ex_Tuple = ex_List

    def ex_Subscript(self, node):
        of, part = self.sure(node.value), node.slice
        kind = self.kind(of)
        if kind == '?' and not self.strict:
            return Code('?', '?')
        if isinstance(part, ast.Slice):
            if kind not in ('list', 'str'):
                raise Cannot(f'no part of {tell(of.type)}')
            text = f'[...{of.within(2)}]' if kind == 'str' else of.within(9)
            if part.step is not None:
                if ast.unparse(part) != '::-1':
                    raise Cannot(f'no words for {ast.unparse(node)}')
                text = f'[...{of.within(2)}].reverse()'
            elif part.lower or part.upper:
                text += f".slice({', '.join(str(self.number(p)) if p else '0' for p in (part.lower, part.upper) if p or p is part.lower)})"
            return Code(text + ".join('')", 'str') if kind == 'str' else Code(text, of.type)
        if kind == 'tuple':
            if not isinstance(part, ast.Constant):
                raise Cannot(f'no words for {ast.unparse(node)}')
            return Code(f'{of.within(9)}[{part.value}]', of.type[1:][part.value])
        if kind == 'map':
            return Code(f"{self.f.help('under')}({of}, {self.value(part)})", of.type[2])
        if kind not in ('list', 'str'):
            raise Cannot(f'{tell(of.type)} has no items')
        return Code(f"{self.f.help('at')}({f'[...{of.within(2)}]' if kind == 'str' else of}, {self.number(part)})",
                    'str' if kind == 'str' else self.f.base(of.type)[1])

    def ex_Lambda(self, node):
        raise Cannot(f'no words for {ast.unparse(node)}')

    # -- calls
    def ex_Call(self, node):
        if isinstance(node.func, ast.Attribute):
            return self.method(node)
        name = node.func.id
        if name[0].isupper():
            return self.record(node)
        given = [(p, *f) for p, f in self.f.near.items() if name in f[2]]
        if len(given) == 1:
            _, handle, _, theirs = given[0]
            args, gives = theirs[name]
            made = [self.fits(self.ex(a), t, f'{name} takes') for a, (_, t) in zip(node.args, args, strict=True)]
            return Code(f"{handle}.{name}({', '.join(map(str, made))})", ('refusable', gives) if self.f.refusal else gives)
        if name in self.f.book['given'] or given:
            raise Cannot(f'no typed port, or more than one, offers {name}')
        return getattr(self, 'call_' + name)(node, {k.arg: k.value for k in node.keywords})

    def record(self, node, source=None, bare=False):
        """`Item(name='a')` as an object. A field no row states is named, except the detail of a refusal."""
        name = node.func.id
        fields = self.f.fields(name)
        if fields is None:
            raise Cannot(f'no table says what {name} is')
        real = {k.arg if k.arg in fields else k.arg.removesuffix('_'): k.value for k in node.keywords}
        if {*real} - {*fields}:
            raise Cannot(f"{name} has no {min({*real} - {*fields})}")
        out = []
        for f, t in fields.items():
            if f in real:
                code = self.fits(self.value(real[f]), t, f'{name}.{f} is') if self.f.typed else self.value(real[f])
                out.append(f if code.text == f else f'{f}: {code.within(0)}')
            elif name == 'Refusal' and f == 'detail' and t == 'str':
                out.append(f'detail: {quoted(source or "")}')
            elif self.f.base(t)[0] != 'opt' and self.strict:
                raise Cannot(f'no row says {name}.{f}')
        text = '{ ' + ', '.join(out) + ' }' if out else '{}'
        if self.f.typed and any(self.f.base(t)[0] == 'words' for t in fields.values()) and not bare:
            return Code(f'{text} satisfies {self.f.say(("name", name))}', ('name', name), 4)
        return Code(text, ('name', name))

    def fits(self, code, t, what):
        """The value as this type of the contract."""
        real, have = self.f.base(t), self.f.base(code.type)
        if have == '?' or real[0] == 'any' or not self.strict or have == real == 'none':
            return Code(code.text, t, code.tight)
        if real[0] == 'words':
            if code.words and {*code.words} <= {*real} or have[0] == 'words' and {*have} <= {*real}:
                return Code(code.text, t, code.tight)
            raise Cannot(f"{what} {t[1]}, one of {', '.join(real[1:])}")
        if real[0] == 'opt':
            if have in ('none', 'opt') or code.type == 'none':
                return Code(code.text, t, code.tight)
            inner = have[1] if have[0] == 'opt' else code.type
            self.fits(Code('x', inner), real[1], what)
            if self.f.base(real[1])[0] == 'table':
                raise Cannot(f'{what} perhaps a table')
            return Code(code.text, t, code.tight)
        if have[0] == 'opt' or have == 'none':
            if code.type == 'none':
                raise Cannot(f'{what} {tell(t)}, and the row says nothing')
            return self.fits(Code(f"{self.f.help('need')}({code})", have[1]), t, what)
        if real[0] == 'table' and have[0] == 'map':
            self.fits(Code('x', have[1]), real[1], what)
            if self.f.base(real[2])[0] in ('table', 'list'):
                inner = self.fits(Code('v', have[2]), real[2], what)
                if inner.text != 'v':
                    return Code(f'Object.fromEntries([...{code.within(2)}].map(([k, v]) => [k, {inner}]))', t)
            return Code(f'Object.fromEntries({code})', t)
        if real[0] == 'list' and have[0] in ('list', 'tuple'):
            for part in have[1:]:
                inner = self.fits(Code('x', part), real[1], what)
            if inner.text != 'x':
                return Code(f'{code.within(9)}.map((x) => {inner.within(1)})', t)
            return Code(code.text, t, code.tight)
        if real[0] == 'name' and have[0] == 'name' and real[1] != have[1] or type(real) is not type(have) or (
                isinstance(real, str) and real != ('str' if have[0] == 'words' else have)):
            if not (real == 'str' and have[0] == 'words'):
                raise Cannot(f'{what} {tell(t)}, not {tell(code.type)}')
        return Code(code.text, t, code.tight)

    def call_len(self, node, _):
        of = self.sure(node.args[0])
        kind = self.kind(of)
        if kind == 'str':
            return Code(f'[...{of.within(2)}].length', 'int')
        if kind not in ('list', 'map', 'tuple', '?') or kind == '?' and self.strict:
            raise Cannot(f'{tell(of.type)} has no length')
        return Code(of.within(9) + ('.size' if kind == 'map' else '.length'), 'int')

    def call_abs(self, node, _):
        return Code(f'Math.abs({self.number(node.args[0])})', 'int')

    def call_list(self, node, _):
        many, t = self.items(node.args[0])
        return Code(many.text if many.text.startswith('[') else f'[...{many.within(2)}]', ('list', t))

    call_tuple = call_list

    def call_sum(self, node, _):
        many, t = self.items(node.args[0])
        if len(node.args) > 1 or self.strict and self.kind(Code('', t)) != 'int':
            raise Cannot(f'no words for {ast.unparse(node)}')
        return Code(f'{many.within(9)}.reduce((sum, x) => sum + x, 0)', 'int')

    def asks(self, node, how):
        given = node.args[0]
        if isinstance(given, (ast.GeneratorExp, ast.ListComp)) and len(given.generators) == 1:
            g = given.generators[0]
            many = self.ex_ListComp(ast.ListComp(ast.Name(g.target.id), [g])) if g.ifs and isinstance(g.target, ast.Name) else None
            if many or not g.ifs:
                many, t = (many, many.type[1]) if many else self.items(g.iter)
                return Code(f'{many.within(9)}.{how}({self.arrow(g.target, t, lambda: self.truth(given.elt))[0]})', 'bool')
        many, t = self.items(given)
        name = ast.Name(self.free('one')[0])
        return Code(f'{many.within(9)}.{how}({self.arrow(name, t, lambda: self.truth(name))[0]})', 'bool')

    def call_any(self, node, _):
        return self.asks(node, 'some')

    def call_all(self, node, _):
        return self.asks(node, 'every')

    def by(self, key, t, called=None):
        """How two items are compared: (text of the function that gives the key, type of the key)."""
        if key is None:
            return '(x) => x', t                                     # no name of the rows is used in it
        if isinstance(key, ast.Lambda) and len(key.args.args) == 1:
            name = key.args.args[0].arg
            body = ast.parse(ast.unparse(key.body), mode='eval').body
            for n in ast.walk(body):
                if called and isinstance(n, ast.Name) and n.id == name:
                    n.id = called
            return self.arrow(ast.Name(called or name), t, lambda: self.value(body))
        if isinstance(key, ast.Name) and key.id in ('len', 'abs'):
            x = ast.Name(called or self.free('x')[0])
            return self.arrow(x, t, lambda: self.ex(ast.Call(key, [x], [])))
        raise Cannot(f'no words for {ast.unparse(key)}')

    def ordered(self, t):
        kind = self.kind(Code('', t))
        if self.strict and kind not in ('str', 'int', 'bool', 'list', 'tuple') or kind in ('list', 'tuple') and not all(
                self.ordered(x) for x in self.f.base(t)[1:]):
            raise Cannot(f'{tell(t)} has no order')
        return True

    def call_sorted(self, node, more):
        many, t = self.items(node.args[0])
        by, key = self.by(more.get('key'), t)
        self.ordered(key)
        turn = more.get('reverse')
        if turn is not None and not isinstance(turn, ast.Constant):
            raise Cannot(f'no words for {ast.unparse(node)}')
        a, b = ('b', 'a') if turn is not None and turn.value else ('a', 'b')
        fresh = many.text if many.text.endswith(')') and re.search(r'\.(map|filter|flatMap)\(', many.text) or many.text[0] == '[' else f'[...{many.within(2)}]'
        plain = more.get('key') is None
        if self.kind(Code('', key)) == 'int' and plain:
            how = f'(a, b) => {a} - {b}'
        elif plain:
            how = f"(a, b) => {self.f.help('compare')}({a}, {b})" if a == 'b' else self.f.help('compare')
        else:
            one, two = self.free('one', 'two')
            sides = [self.by(more['key'], t, n)[0].split(') => ', 1)[1] for n in ((two, one) if a == 'b' else (one, two))]
            how = f"({one}, {two}) => " + (f'{sides[0]} - {sides[1]}' if self.kind(Code('', key)) == 'int' and all(
                re.fullmatch(r'[\w.!]+', s) for s in sides) else f"{self.f.help('compare')}({', '.join(sides)})")
        return Code(f'{fresh}.sort({how})', ('list', t))

    def extreme(self, node, more, name):
        sign = 1 if name == 'max' else -1
        if len(node.args) > 1 and not more:
            made = [self.sure(a) for a in node.args]
            if {self.kind(m) for m in made} <= {'int', '?'}:
                return Code(f"Math.{name}({', '.join(map(str, made))})", 'int')
            many, t = self.items(ast.List(node.args, ast.Load()))
        elif len(node.args) == 1:
            many, t = self.items(node.args[0])
        else:
            raise Cannot(f'no words for {ast.unparse(node)}')
        by, key = self.by(more.get('key'), t)
        self.ordered(key)
        code = Code(f"{self.f.help('most')}({many}, {sign}, {by})", t)
        if 'default' in more:
            other = self.value(more['default'])
            code = Code(f'{many.within(9)}.length > 0 ? {code} : {other.within(0)}', self.f.meet(t, other.type), 0)
        return code

    def call_min(self, node, more):
        return self.extreme(node, more, 'min')

    def call_max(self, node, more):
        return self.extreme(node, more, 'max')

    def method(self, node):
        name, of = node.func.attr, self.sure(node.func.value)
        kind, args = self.kind(of), node.args
        x = of.within(9)
        if kind == '?' and not self.strict:
            return Code('?', {'strip': 'str', 'lower': 'str', 'upper': 'str', 'split': ('list', 'str'), 'join': 'str', 'replace': 'str',
                              'startswith': 'bool', 'endswith': 'bool'}.get(name, '?'))
        if name in ('get', 'items', 'keys', 'values'):
            if kind != 'map':
                raise Cannot(f'{tell(of.type)} has no {name}')
            _, k, v = of.type
            if name != 'get':
                return Code(f"[...{x}{'' if name == 'items' else f'.{name}()'}]", ('list', {'items': ('tuple', k, v), 'keys': k, 'values': v}[name]))
            key = self.value(args[0])
            if len(args) == 1:
                return Code(f'{x}.get({key})', v if self.f.base(v)[0] == 'opt' else ('opt', v))
            other = self.value(args[1])
            t = self.f.meet(v, other.type)
            if self.f.base(v)[0] == 'opt':
                return Code(f'{x}.has({key}) ? {x}.get({key}) : {other.within(0)}', t, 0)
            return Code(f'{x}.get({key}) ?? {other.within(3)}', t, 0)
        if kind != 'str':
            raise Cannot(f'{tell(of.type)} has no {name}')
        texts = [self.sure(a) for a in args]
        if name in ('lower', 'upper') and not args:
            return Code(f"{x}.to{name.capitalize()}Case()", 'str')
        if name == 'strip':
            return Code(f"{self.f.help('bare')}({of}, {texts[0]})" if args else f'{x}.trim()', 'str')
        if name == 'join' and len(args) == 1:
            many, t = self.items(args[0])
            if self.strict and self.kind(Code('', t)) != 'str':
                raise Cannot(f'{ast.unparse(node)} joins {tell(t)}')
            return Code(f'{many.within(9)}.join({of})', 'str')
        if name == 'split' and len(args) < 2:
            return Code(f'{x}.split({texts[0]})' if args else f"{x}.split(/\\s+/).filter((part) => part !== '')", ('list', 'str'))
        if name == 'replace' and len(args) == 2:
            return Code(f'{x}.replaceAll({texts[0]}, {texts[1] if isinstance(args[1], ast.Constant) and "$" not in args[1].value else f"() => {texts[1]}"})', 'str')
        if name in ('startswith', 'endswith') and len(args) == 1:
            word = 'startsWith' if name == 'startswith' else 'endsWith'
            if self.kind(texts[0]) == 'list':
                return Code(f'{texts[0].within(9)}.some((part) => {x}.{word}(part))', 'bool')
            return Code(f'{x}.{word}({texts[0]})', 'bool')
        raise Cannot(f'no words for {ast.unparse(node)}')


def closes(text):
    """[a, b] and not [a][b]"""
    depth, quote = 0, ''
    for i, c in enumerate(text):
        if quote:
            quote = '' if c == quote and text[i - 1] != '\\' else quote
            continue
        quote = c if c in '\'`' else ''
        depth += (c in '[({') - (c in '])}')
        if not depth and not quote:
            return i == len(text) - 1
