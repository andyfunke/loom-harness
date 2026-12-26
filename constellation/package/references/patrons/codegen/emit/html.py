"""The screens of a feature, from the rows that draw them, as TypeScript with its own HTML and CSS. No model.

It knows what HTML, CSS and the DOM themselves say (lang/html.json) and nothing else: no component, no look, no kind of
app. `screen.ts` is written whole each time, one function for each Screen row. index.ts calls it, so a `typescript` job
lays both; an `html` job (the same keys) lays the screen alone.

A row of a screen: | Row | Kind | In | Name | Is | When | Source |, its Row ending in -feature. A | inside a cell is \\|.
Formulas are TypeScript, and the TypeScript compiler checks them. They see the ports the feature is given, by their
handles, the feature's own operations as `port`, those its rows state beside the port as `rules`, and every name a row
makes.

Kind      In            Name            Is                             When
Screen    -             the operation   -                              -             the rows below draw what this operation of
                                                                                     the port shows, up to the next Screen
Import    -             names           module                         - or type      an outside module; the contract needs none
State     place         name            type = first value             -             what is remembered there
Function  place         name            a function or a value           -             a word for the other formulas
Element   parent        name            tag attr="text" attr={formula}  see below     .property={formula} sets the live element;
          or host                       .property={formula}                          nothing there takes the attribute away
Text      element       -               "text", formula or node formula -
Style     -             name:hover, …   property: value; …              - or a query  (…) is a media query, @… any other one;
                                                                                     Name may be @keyframes word
On        element,      event           a handler, or a statement       see below     `open` is when its place appears; - names no
          view, window                                                               event and only says how the handler runs
          or document
Set       handler       state           formula                         - or formula  a step of a handler, in the order of the rows
Call      handler       -               formula                         - or formula
Await     handler       name            formula                         - or formula  goes on only when the formula holds
Hold      handler       -               formula                         - or formula  what it gives is called when its place goes
Answer    -             field or -      formula                         -             what the operation gives; `end()` takes it down

place     - once for the feature, view each time it is shown, or an element with a When: each time that one appears
When      of an element: `if formula`, or `for x of list by key`. Of an On: `latest` (a late answer never replaces a newer
          one), `once` (not again before it is done), `if formula`, where `event` is the event; `once if …` is both."""
import json
import re
from pathlib import Path

from lang.pieces import HTML, element_faults, event_faults, opening, style_faults

COLUMNS = ('Row', 'Kind', 'In', 'Name', 'Is', 'When', 'Source')
KINDS = ('Screen', 'Import', 'State', 'Function', 'Element', 'Text', 'Style', 'On', 'Set', 'Call', 'Await', 'Hold', 'Answer')
STEPS = ('Set', 'Call', 'Await', 'Hold')
WORDS = set('''break case catch class const continue debugger default delete do else enum export extends false finally for function if import in
instanceof new null return super switch this throw true try typeof var void while with yield let static await async arguments eval
host port draw end look event Piece put when each view window document undefined'''.split())
OURS = re.compile(r'\w+_(on|live|ends|draw|piece|at|list|now|turn|busy|text\d+)')
PIECE = '''/** Something that comes and goes. */
type Piece = { nodes: ChildNode[]; draw(): void; end(): void };'''
PUT = '''/** An attribute as it is now. Nothing there takes it away. */
function put(on: Element, name: string, value: unknown): void {
  if (value === undefined || value === null) on.removeAttribute(name);
  else if (on.getAttribute(name) !== String(value)) on.setAttribute(name, String(value));
}'''
WHEN = '''/** One piece before `at`, there only while it is asked for. */
function when(at: ChildNode, make: () => Piece) {
  let now: Piece | undefined;
  return {
    draw(wanted: boolean): void {
      if (!wanted) {
        now?.end();
        now = undefined;
        return;
      }
      if (!now) {
        now = make();
        at.before(...now.nodes);
      }
      now.draw();
    },
    end: () => now?.end(),
  };
}'''
EACH = '''/** One piece before `at` for each item, in the order of the list. A piece stays with its key. */
function each<T>(at: ChildNode, key: (item: T) => unknown, make: (item: T) => Piece & { give(item: T): void }) {
  let all = new Map<string, ReturnType<typeof make>>();
  return {
    draw(items: readonly T[]): void {
      const next: typeof all = new Map();
      for (const item of items) {
        let name = String(key(item));
        while (next.has(name)) name += ' again';
        const old = all.get(name);
        old?.give(item);
        next.set(name, old ?? make(item));
      }
      for (const [name, piece] of all) if (!next.has(name)) piece.end();
      all = next;
      let before = at;
      for (const { nodes } of [...all.values()].reverse()) {
        for (const node of [...nodes].reverse()) {
          if (node.nextSibling !== before) before.before(node);
          before = node;
        }
      }
      for (const piece of all.values()) piece.draw();
    },
    end: () => all.forEach((piece) => piece.end()),
  };
}'''


def quoted(text):
    return json.dumps(text, ensure_ascii=False)


def screens(text, node):
    """[(operation, its rows)] of one feature, in the order of the rows."""
    rows, head, found = [], None, []
    for line in text.splitlines():
        cells = [c.strip().replace('\\|', '|') for c in re.split(r'(?<!\\)\|', line.strip())[1:-1]] if line.startswith('|') else None
        if not cells:
            head = None
        elif head is None:
            head = cells
        elif set(COLUMNS) <= set(head) and not set(''.join(cells)) <= set('-: '):
            row = dict(zip(head, cells))
            if row['Row'].partition('-')[2] == node:
                if len(cells) != len(head):
                    raise ValueError(f"{row['Row']}: {len(cells)} cells instead of {len(head)}")
                rows.append(row)
    for row in rows:
        if row['Kind'] == 'Screen':
            found.append((row['Name'], [row]))
        elif not found:
            raise ValueError(f"{row['Row']}: no Screen row stands above it")
        else:
            found[-1][1].append(row)
    if len({name for name, _ in found}) != len(found):
        raise ValueError(f'{node}: one operation has two Screen rows')
    return found


class Screen:
    """One operation that draws. The rows are checked here, then written."""

    def __init__(self, node, rows, args, gives, taken):
        self.node, self.rows, self.args, self.gives = node, rows, args, gives
        self.name, self.used = rows[0]['Name'], set()
        by = lambda *kinds: [r for r in rows if r['Kind'] in kinds]
        for r in rows:
            if r['Kind'] not in KINDS:
                self.stop(r, f"no kind {r['Kind']}")
        hosts = [a for a, t in args if t == 'Element']
        if len(hosts) != 1:
            raise ValueError(f'{node}/{self.name}: what draws takes exactly one Element')
        self.host = hosts[0]
        self.element = {r['Name']: r for r in by('Element')}
        self.state = {r['Name']: r for r in by('State')}
        self.steps, self.ons = {}, by('On')
        for r in by(*STEPS):
            self.steps.setdefault(r['In'], []).append(r)
        seen = {n: 'the contract' for n in [*taken, *(a for a, _ in args)]}
        named = [*by('Element', 'State', 'Function'), *(dict(rows[0], Row=s[0]['Row'], Name=n) for n, s in self.steps.items())]
        for r in named:
            n = r['Name']
            if not re.fullmatch(r'[A-Za-z_]\w*', n) or n in WORDS or OURS.fullmatch(n):
                self.stop(r, f'{n} can not be a name here')
            if n in seen:
                self.stop(r, f'{n} is already used by {seen[n]}')
            seen[n] = r['Row']
        self.parts = {n: self.read(r) for n, r in self.element.items()}
        self.place = {}                                              # element -> the piece it comes and goes with
        for n, r in self.element.items():
            self.place[n] = self.piece_of(n)
            above, up = [], r['In']
            while up != 'host':
                above.append(self.parts[up][0])
                up = self.element[up]['In']
            self.stop(r, *element_faults(*self.parts[n], above))
            if any(a == 'class' for a, *_ in self.parts[n][1]):
                self.stop(r, 'an element has the class of its own name; style it by that name')
        for r in by('Text'):
            if r['In'] not in self.element or HTML['elements'][self.parts[r['In']][0]]['void']:
                self.stop(r, f"{r['In']} can not hold text")
        for r in by('State', 'Function'):
            self.where(r, r['In'])
        self.run, homes = {}, {}                                     # handler -> (latest or once, its place)
        self.on = []
        for r in self.ons:
            said = re.fullmatch(r'(latest|once|-)?(?: ?\bif (.+))?', r['When'])
            if not said:
                self.stop(r, 'When is not latest, once or if …')
            how, only = said[1] if said[1] != '-' else None, said[2]
            place = 'view' if r['In'] in ('window', 'document') else self.where(r, r['In'])
            if r['Name'] not in ('open', '-') and r['In'] == 'view':
                self.stop(r, 'the view itself has no events; name an element, document or window')
            self.stop(r, *([] if r['Name'] in ('open', '-') else event_faults(r['Name'])))
            known = r['Is'] in self.steps
            if not known and (how or r['Name'] == '-' or re.fullmatch(r'\w+', r['Is'])):
                self.stop(r, f"{r['Is']} does nothing: no step is in it")
            if known:
                homes.setdefault(r['Is'], []).append(place)
                if how and self.run.setdefault(r['Is'], how) != how:
                    self.stop(r, f"{r['Is']} runs {self.run[r['Is']]} elsewhere")
            self.on.append(dict(r, place=place, only=only, known=known))
        self.home = {h: self.shared(homes.get(h, ['view'])) for h in self.steps}
        for r in by('Set'):
            if r['Name'] not in self.state:
                self.stop(r, f"no state {r['Name']}")

    def stop(self, row, *why):
        if why:
            raise ValueError(f"{row['Row']}: " + '; '.join(why))

    def read(self, row):
        try:
            if row['In'] != 'host' and row['In'] not in self.element:
                raise ValueError(f"nothing is called {row['In']}")
            up, seen = row['In'], [row['Name']]
            while up != 'host':
                if up in seen:
                    raise ValueError(f'{up} stands in itself')
                seen.append(up)
                up = self.element.get(up, {'In': 'host'})['In']
            return opening(row['Is'])
        except ValueError as why:
            self.stop(row, str(why))

    def piece_of(self, name):
        while name != 'host' and self.element[name]['When'] == '-':
            name = self.element[name]['In']
        return 'view' if name == 'host' else name

    def where(self, row, place):
        """The place a row belongs to: '-', view, or an element that comes and goes."""
        if place in ('-', 'view'):
            if place == '-' and row['Kind'] == 'On':
                self.stop(row, 'an event needs a place')
            return place
        if place not in self.element:
            self.stop(row, f'nothing is called {place}')
        return self.place[place]

    def above(self, piece):
        """The piece itself and those it is in, up to the view."""
        out = [piece]
        while out[-1] != 'view':
            up = self.element[out[-1]]['In']
            out.append('view' if up == 'host' else self.place[up])
        return out

    def shared(self, places):
        chains = [self.above(p) for p in places]
        return next(p for p in chains[0] if all(p in c for c in chains))

    # -- writing
    def write(self, given):
        """-> the lines of the function that draws. given: [(handle, port)]"""
        returns = 'void' if self.gives in ('void', None) else self.gives[0]
        out = [f"/** Shows {self.name}. */", f"export function {self.name}({{ {', '.join([*(h for h, _ in given), 'port'])} }}: Given) {{"]
        out += ['  ' + x for x in self.words('-')]
        head = ', '.join(f'{a}: {t}' for a, t in self.shown_args)
        out += [f'  return ({head}): {returns} => {{', *['    ' + x for x in self.view()], '  };', '}', '']
        css = self.css()
        return out + [f'const {self.name}_look = `', *css, '`;', ''] if css else out

    def words(self, place):
        """What is remembered and named in one place, and the handlers that live there."""
        out = []
        for r in self.rows:
            if r['Kind'] == 'State' and self.where(r, r['In']) == place:
                kind, eq, first = r['Is'].partition(' = ')
                if not eq:
                    self.stop(r, 'a state is written `type = first value`')
                out.append(f"let {r['Name']}: {kind} = {first};")
            elif r['Kind'] == 'Function' and self.where(r, r['In']) == place:
                out.append(f"const {r['Name']} = {r['Is']};")
        for name, home in self.home.items():
            if home == place:
                out += self.handler(name, place)
        return out

    def handler(self, name, place):
        steps, how = self.steps[name], self.run.get(name)
        waits, body, before = any(r['Kind'] == 'Await' for r in steps), [], []
        gone = f'!{place}_live()'
        if how == 'latest':
            before.append(f'let {name}_turn = 0;')
            body.append(f'const turn = {name}_turn += 1;')
            gone += f' || turn !== {name}_turn'
        for r in steps:
            only = '' if r['When'] == '-' else f"if ({r['When']}) "
            if r['Kind'] == 'Set':
                body.append(f"{only}{r['Name']} = {r['Is']};")
            elif r['Kind'] == 'Call':
                body.append(f"{only}{r['Is']};")
            elif r['Kind'] == 'Hold':
                body.append(f"{only}{place}_ends.push({r['Is']});")
            else:
                if only:
                    body += [f"if (!({r['When']})) {{", '  draw();', '  return;', '}']
                body += ['draw();', f"{'' if r['Name'] == '-' else 'const ' + r['Name'] + ' = '}await {r['Is']};", f'if ({gone}) return;']
        if how == 'once':
            before.append(f'let {name}_busy = false;')
            body = [f'if ({name}_busy) return;', f'{name}_busy = true;', 'try {', *['  ' + x for x in body], '} finally {', f'  {name}_busy = false;', '}']
        kind = 'async (): Promise<void>' if waits else '(): void'
        return [*before, f'const {name} = {kind} => {{', f'  if (!{place}_live()) return;', *['  ' + x for x in body], '  draw();', '};']

    def call(self, r):
        if not r['known']:
            return [f"{r['Is'].rstrip(';')};", 'draw();']
        waits = any(s['Kind'] == 'Await' for s in self.steps[r['Is']])
        return [f"{'void ' * waits}{r['Is']}();"]

    def listen(self, r, on, place):
        body = [f"if (!({r['only']})) return;"] * bool(r['only']) + ['event.preventDefault();'] * (r['Name'] == 'submit') + self.call(r)
        if r['In'] not in ('window', 'document'):
            return [f"{on}.addEventListener('{r['Name']}', (event) => {{", *['  ' + x for x in body], '});']
        many = f'{place}_stop'
        return [f"{on}.addEventListener('{r['Name']}', (event) => {{", *['  ' + x for x in body], f'}}, {{ signal: {many}.signal }});']

    def children(self, parent, var, place, draw, late):
        """The text and elements that stand in one element, in the order of the rows."""
        out, texts = [], 0
        for r in self.rows:
            if r['In'] != parent or r['Kind'] not in ('Text', 'Element'):
                continue
            if r['Kind'] == 'Text':
                code = r['Is']
                if re.fullmatch(r'"[^"]*"', code):
                    out.append(f'{var}.append({quoted(code[1:-1])});')
                elif code.startswith('node '):
                    out.append(f'{var}.append({code[5:]});')
                else:
                    texts += 1
                    name = f'{parent}_text{texts}'
                    out += [f"const {name} = document.createTextNode('');", f'{var}.append({name});']
                    draw.append(f"{name}.data = String({code} ?? '');" if re.fullmatch(r'[\w.?]+', code) else f'{name}.data = String({code});')
                continue
            name, test = r['Name'], r['When']
            if test == '-':
                out += self.make(name, place, draw, late)
                out += [f'{var}.append({name});'] + [f'{place}_ends.push(() => {name}.remove());'] * (parent == 'host')
                continue
            loop, only = re.fullmatch(r'for (\w+) of (.+) by (.+)', test), re.fullmatch(r'if (.+)', test)
            if not loop and not only:
                self.stop(r, 'When is neither `if …` nor `for … of … by …`')
            out += [f"const {name}_at = document.createComment('');", f'{var}.append({name}_at);'] + [f'{place}_ends.push(() => {name}_at.remove());'] * (parent == 'host')
            self.used |= {'each' if loop else 'when'}
            if loop:
                x, items, key = loop.groups()
                out += [f'const {name}_list = () => {items};', f'type {name}_item = ReturnType<typeof {name}_list>[number];',
                        f'const {name}_piece = ({x}: {name}_item) => {{', *['  ' + y for y in self.piece(name, x)], '};',
                        f'const {name}_now = each<{name}_item>({name}_at, ({x}) => {key}, {name}_piece);']
                draw.append(f'{name}_now.draw({name}_list());')
            else:
                out += [f'const {name}_piece = (): Piece => {{', *['  ' + y for y in self.piece(name)], '};', f'const {name}_now = when({name}_at, {name}_piece);']
                draw.append(f'{name}_now.draw(Boolean({only[1]}));')
            out.append(f'{place}_ends.push({name}_now.end);')
        return out

    def make(self, name, place, draw, late):
        """One element with what stands in it."""
        tag, attributes = self.parts[name]
        out = [f"const {name} = document.createElement('{tag}');", f"{name}.className = '{self.look(name)}';"]
        known = HTML['elements'][tag]['attributes']
        for a, text, code in attributes:
            if a[0] == '.':
                late.append(f'if ({name}{a} !== {code}) {name}{a} = {code};')
            elif code is None:
                out.append(f"{name}.setAttribute('{a}', {quoted(text or '')});")
            elif known.get(a, HTML['global'].get(a)) is True:
                draw.append(f"{name}.toggleAttribute('{a}', Boolean({code}));")
            else:
                self.used.add('put')
                draw.append(f"put({name}, '{a}', {code});")
        out += self.children(name, name, place, draw, late)
        for r in self.on:
            if r['In'] == name and r['Name'] not in ('open', '-'):
                out += self.listen(r, name, place)
        return out

    def piece(self, name, item=None):
        draw, late, up = [], [], self.above(name)[1]
        out = [f'let {name}_on = true;', f'const {name}_live = () => {name}_on && {up}_live(), {name}_ends: (() => void)[] = [];', *self.words(name)]
        out += self.make(name, name, draw, late)
        for r in self.on:
            if r['Name'] == 'open' and r['place'] == name:
                out += ['queueMicrotask(() => {', f'  if (!{name}_live(){" || !(" + r["only"] + ")" if r["only"] else ""}) return;', *['  ' + x for x in self.call(r)], '});']
        out += ['return {', f'  nodes: [{name}],', '  draw() {', *['    ' + x for x in draw + late], '  },', *([f'  give(next: {name}_item) {{', f'    {item} = next;', '  },'] if item else []),
                '  end() {', f'    {name}_on = false;', f'    {name}_ends.forEach((stop) => stop());', f'    {name}.remove();', '  },', '};']
        return out

    def view(self):
        draw, late = [], []
        out = ['let view_on = true;', 'const view_live = () => view_on, view_ends: (() => void)[] = [];']
        wide = [r for r in self.on if r['In'] in ('window', 'document') and r['Name'] not in ('open', '-')]
        if wide:
            out += ['const view_stop = new AbortController();', 'view_ends.push(() => view_stop.abort());']
        out += self.words('view')
        if self.css():
            out += ["const look = document.createElement('style');", f'look.textContent = {self.name}_look;', 'document.head.append(look);', 'view_ends.push(() => look.remove());']
        out += self.children('host', self.host, 'view', draw, late)
        out += ['const draw = () => {', '  if (!view_on) return;', *['  ' + x for x in draw + late], '};']
        out += ['const end = () => {', '  if (!view_on) return;', '  view_on = false;', '  view_ends.forEach((stop) => stop());', '};']
        for r in wide:
            out += self.listen(r, r['In'], 'view')
        out.append('draw();')
        for r in self.on:
            if r['Name'] == 'open' and r['place'] == 'view':
                out += [f"if ({r['only']}) {{", *['  ' + x for x in self.call(r)], '}'] if r['only'] else self.call(r)
        return out + self.answer()

    def answer(self):
        rows = [r for r in self.rows if r['Kind'] == 'Answer']
        if self.gives in ('void', None):
            for r in rows:
                self.stop(r, f'{self.name} gives nothing')
            return []
        kind, fields = self.gives
        if len(rows) == 1 and rows[0]['Name'] == '-':
            return [f"return {rows[0]['Is']};"]
        missing = [f for f in fields if f not in {r['Name'] for r in rows}]
        if missing or not rows:
            raise ValueError(f"{self.node}/{self.name}: no Answer row for {', '.join(missing) or kind}")
        return ['return {', *(f"  {r['Name']}: {r['Is']}," for r in rows), '};']

    def look(self, name):
        return re.sub(r'\W', '-', self.node) + '-' + name

    def css(self):
        """The Style rows. A name of a row stands for that element."""
        out = []
        for r in self.rows:
            if r['Kind'] != 'Style':
                continue
            if r['Name'].startswith('@'):
                rule = f"{r['Name']} {{ {r['Is']} }}"
            else:
                self.stop(r, *style_faults(r['Is']))
                picks = []
                for one in re.split(r',\s*(?![^(]*\))', r['Name']):
                    first = re.match(r'\w+', one)
                    if not first or first[0] not in self.element:
                        self.stop(r, f'nothing is called {one}')
                    picks.append(re.sub(r'(^|(?<=[ (]))([A-Za-z_]\w*)', lambda m: '.' + self.look(m[2]) if m[2] in self.element else m[2], one))
                rule = f"{', '.join(picks)} {{ {r['Is'].rstrip('; ')}; }}"
            if r['When'] != '-':
                if r['When'][0] not in '(@':
                    self.stop(r, 'When is neither a media query nor another @ rule')
                rule = f"{'@media ' * (r['When'][0] == '(')}{r['When']} {{ {rule} }}"
            out.append(rule.replace('\\', '\\\\').replace('`', '\\`').replace('${', '\\${'))
        return out


def write(node, found, port, ops, types, given, up, rules):
    """-> screen.ts. ops: operation -> (args, answer) of the port; given: [(handle, port)]; up: where the contract is;
    rules: the operations its rows state beside the port."""
    drawn, body = [], []
    for name, rows in found:
        if name not in ops:
            raise ValueError(f"{rows[0]['Row']}: the port of {node} has no {name}")
        args, answer = ops[name]
        kind = types.get(answer.rstrip('?'), ('', ()))
        one = Screen(node, rows, args, 'void' if answer == 'void' else (answer, [f for f, t in kind[1] if t[-1] != '?'] if kind[0] == 'record' else []), {*(h for h, _ in given), 'rules'})
        one.shown_args = args
        body += one.write([*given, *[('rules', '')] * bool(rules)])
        drawn.append(one)
    again = [n for n in {n for s in drawn for n in s.element} if sum(n in s.element for s in drawn) > 1]
    if again:
        raise ValueError(f"{node}: two screens name an element {', '.join(sorted(again))}")
    used = set().union(*(s.used for s in drawn))
    code = '\n'.join([*body, *rules, port, *(p for _, p in given)])
    shared = [n for n in types if re.search(rf'\b{n}\b', code)] + [port, *(p for _, p in given)]
    names = sorted({f'type {n}' for n in shared} | ({'isRefusal'} if re.search(r'\bisRefusal\b', code) else set()), key=lambda n: n.removeprefix('type ').lower())
    top = [f'// Written by Codegen from the screen rows of {node}. Change the rows, not this file.', f"import {{ {', '.join(names)} }} from '{up}';"]
    for s in drawn:
        for r in s.rows:
            if r['Kind'] == 'Import':
                line = f"import {'type ' * (r['When'] == 'type')}{{ {r['Name']} }} from '{r['Is']}';"
                top += [line] * (line not in top)
    top += ['', '/** What a screen can reach. */', 'export interface Given {', *(f'  {h}: {p};' for h, p in given), f'  port: {port};', *['  rules: {', *(f'    {r}' for r in rules), '  };'] * bool(rules), '}', '']
    for name, text in (('Piece', PIECE), ('put', PUT), ('when', WHEN), ('each', EACH)):
        if name in used or name == 'Piece' and used & {'when', 'each'}:
            top += [text, '']
    return '\n'.join(top + body).rstrip('\n') + '\n'


def answers(job):
    from emit import typescript
    made = typescript.answers(job)
    screen = {p: t for p, t in made['answers']['rows'].items() if Path(p).stem.endswith('screen')}
    if not screen:
        raise ValueError(f"{job['node']}: no row draws anything")
    return dict(made, answers={'rows': screen}, open=[])
