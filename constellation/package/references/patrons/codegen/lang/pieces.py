"""Python, TypeScript and HTML in their own smallest pieces. No model, and nothing about any app.

A Python or TypeScript file becomes rows, one for each piece, and the rows become the file's code again.
HTML is checked against its own tables in html.json: elements, attributes, events, style
properties, and what may stand inside what.

usage: pieces.py apart FILE | together ROWS.json | check FILE...
TypeScript needs `TYPESCRIPT`, the installed `typescript` package."""
import ast
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
HTML = json.loads((HERE / 'html.json').read_text())
FREE = re.compile(r'(data|aria)-[a-z][a-z0-9-]*')


def py_apart(text):
    """Rows [number, parent, field, place, kind, plain values]. place is None where the field holds one piece."""
    rows = []

    def go(node, up, field, place):
        me, plain = len(rows), {}
        rows.append([me, up, field, place, type(node).__name__, plain])
        for name, value in ast.iter_fields(node):
            if isinstance(value, ast.AST):
                go(value, me, name, None)
            elif isinstance(value, list) and any(isinstance(v, ast.AST) for v in value):
                plain[name] = ['pieces', len(value)]
                for i, v in enumerate(value):
                    if v is not None:
                        go(v, me, name, i)
            else:
                plain[name] = ['is', type(value).__name__, value if isinstance(value, (list, str, type(None))) else repr(value)]
    go(ast.parse(text), None, None, None)
    return rows


def py_together(rows):
    made = []
    for me, up, field, place, kind, plain in rows:
        node = getattr(ast, kind)()
        for name, (how, *value) in plain.items():
            if how == 'pieces':
                setattr(node, name, [None] * value[0])
            else:
                kind_of, given = value
                setattr(node, name, given if kind_of in ('str', 'list', 'NoneType') else ... if kind_of == 'ellipsis' else ast.literal_eval(given))
        made.append(node)
        if up is not None and place is None:
            setattr(made[up], field, node)
        elif up is not None:
            getattr(made[up], field)[place] = node
    return ast.unparse(ast.fix_missing_locations(made[0])) + '\n'


def _node(what, text):
    done = subprocess.run(['node', str(HERE / 'pieces.mjs'), what], input=text, capture_output=True, text=True)
    if done.returncode:
        raise RuntimeError(done.stderr.strip())
    return done.stdout


def ts_apart(text):
    """Rows [number, parent, kind, own word or null, 1 when a new line stands before it]."""
    return json.loads(_node('apart', text))


def ts_together(rows):
    return _node('together', json.dumps(rows))


def same(path):
    """(pieces, whether the file comes back as the same pieces)."""
    text = Path(path).read_text()
    apart, together = (py_apart, py_together) if str(path).endswith('.py') else (ts_apart, ts_together)
    rows = apart(text)
    bare = lambda r: r if str(path).endswith('.py') else [x[:4] for x in r]
    return len(rows), bare(rows) == bare(apart(together(rows)))


def opening(text):
    """`input type="date" min={today()} .value={from}` as (tag, [(name, text or None, expression or None)])."""
    found = re.match(r'[a-z][a-z0-9]*', text)
    if not found:
        raise ValueError(f'no element: {text}')
    out, i = [], found.end()
    while i < len(text):
        if text[i] == ' ':
            i += 1
            continue
        name = re.match(r'\.?[a-zA-Z][\w-]*', text[i:])
        if not name:
            raise ValueError(f'can not read: {text[i:]}')
        i, plain, code = i + len(name[0]), None, None
        if text[i:i + 2] == '="':
            end = text.index('"', i + 2)
            plain, i = text[i + 2:end], end + 1
        elif text[i:i + 2] == '={':
            end = _closed(text, i + 1)
            code, i = text[i + 2:end - 1], end
        out.append((name[0], plain, code))
    return found[0], out


def _closed(text, i):
    depth, quote = 0, ''
    for j in range(i, len(text)):
        c = text[j]
        if quote:
            quote = '' if c == quote and text[j - 1] != '\\' else quote
        elif c in '"\'`':
            quote = c
        elif c in '{([':
            depth += 1
        elif c in '})]':
            depth -= 1
            if not depth:
                return j + 1
    raise ValueError(f'never closed: {text[i:]}')


def element_faults(tag, attributes, above):
    """What HTML itself says against this element. above: the tags it stands in, nearest first."""
    if tag not in HTML['elements']:
        return [f'HTML has no element <{tag}>']
    faults, one = [], HTML['elements'][tag]
    for name, text, code in attributes:
        if name[0] == '.':                        # a property of the live element: the TypeScript compiler checks it
            faults += [] if code is not None else [f'{name} needs an expression']
            continue
        known = one['attributes'].get(name, HTML['global'].get(name))
        if known is None and not FREE.fullmatch(name):
            faults.append(f'<{tag}> has no attribute {name}')
        elif isinstance(known, list) and text is not None and text not in known:
            faults.append(f'{name}="{text}" is none of {", ".join(known)}')
    if above:
        up = HTML['elements'].get(above[0], {})
        if up.get('void'):
            faults.append(f'<{above[0]}> can not hold anything')
        elif one['parent'] and above[0] not in one['parent'] or up.get('inside') == ['@phrasing'] and not one['phrasing']:
            faults.append(f'<{tag}> can not stand in <{above[0]}>')
        controls = ('a', 'button', 'input', 'select', 'textarea', 'iframe')
        faults += [f'<{tag}> can not stand in <{t}>' for t in above
                   if t in ('a', 'button') and tag in controls or t == tag == 'form' or t == tag == 'label']
    return faults


def event_faults(name):
    return [] if name in HTML['events'] else [f'HTML has no event {name}']


def style_faults(declarations):
    """`color: red; margin: 0`: every property must exist; a name with -- is the page's own."""
    faults = []
    for part in filter(str.strip, re.split(r';(?![^(]*\))', declarations)):
        name, colon, value = (x.strip() for x in part.partition(':'))
        if not colon or not value:
            faults.append(f'can not read: {part.strip()}')
        elif not name.startswith('--') and name not in HTML['properties']:
            faults.append(f'CSS has no property {name}')
    return faults


def main():
    what, *files = sys.argv[1:]
    if what == 'apart':
        print(json.dumps((py_apart if files[0].endswith('.py') else ts_apart)(Path(files[0]).read_text())))
    elif what == 'together':
        rows = json.loads(Path(files[0]).read_text())
        print((py_together if len(rows[0]) == 6 else ts_together)(rows), end='')
    elif what == 'check':
        found = [(f, *same(f)) for f in files]
        for f, n, ok in found:
            print(f'{f}: {n} pieces, {"same" if ok else "DIFFERENT"}')
        sys.exit(not all(ok for *_, ok in found))
    else:
        sys.exit(__doc__)


if __name__ == '__main__':
    main()
