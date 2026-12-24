#!/usr/bin/env python3
"""Hash keys for the Atlas I/O manifest. Keys are minted and checked by code (Supergit hashing), never by hand.

  python3 keys.py build MANIFEST OVERLAY OUT     write the keys file
  python3 keys.py check MANIFEST OVERLAY KEYS    exit 0 only when KEYS is exactly what MANIFEST and OVERLAY give
  python3 keys.py get   MANIFEST OVERLAY KEYS KEY   print the one item the key names (after checking its revision)

Every addressable item gets a key (stable name: namespace atlas, a kind, the item's own ID) and a revision
(the Supergit hash of the item's content). The item IDs stay as they are; the keys sit beside them in the keys file.
"""
import hashlib, importlib.util, json, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
HASHING_SHA256 = '8c6052c9'  # prefix of the sha256 of Supergit's hashing.py at commit dc2b183 (checked on import)
SCHEMA = 'atlas.io-manifest.keys/v1'
KINDS = (('station', 'stations'), ('port', 'ports'), ('route', 'routes'), ('adapter', 'adapters'), ('dynamic', 'dynamic'))


def _hashing():
    path = HERE / 'hashing.py'
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if not digest.startswith(HASHING_SHA256):
        raise SystemExit('hashing.py is not the pinned Supergit file')
    spec = importlib.util.spec_from_file_location('sg_hashing', path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def items(manifest, overlay):
    """-> list of (kind, id, parent, item) for every addressable thing, in a fixed order."""
    out = []
    for kind, field in KINDS:
        for it in manifest[field]:
            parent = it.get('station') if kind == 'port' else None
            out.append((kind, it['id'], parent, it))
    for it in overlay.get('engine_contracts', []):
        out.append(('contract', it['id'], it.get('station'), it))
    return out


def slug(item_id):
    return item_id.lower()


def build(manifest, overlay):
    h = _hashing()
    rows, seen = [], set()
    for kind, item_id, parent, it in items(manifest, overlay):
        key = h.mint('atlas', kind, slug(item_id))['key']
        if key in seen:
            raise ValueError('duplicate key for ' + kind + ' ' + item_id)
        seen.add(key)
        rows.append(dict(id=item_id, kind=kind, key=key, revision=h.revision(it), parent=parent))
    rows.sort(key=lambda r: (r['kind'], r['id']))
    root_key = h.mint('atlas', 'manifest', 'io-manifest')['key']
    root_rev = h.revision({r['key']: r['revision'] for r in rows})
    return dict(schema=SCHEMA, hashing='supergit dc2b183 hashing.mint(namespace atlas, kind, lower-case id) and hashing.revision(item)',
                manifest_revision=manifest['revision'], root=dict(key=root_key, revision=root_rev), rows=rows)


def check(manifest, overlay, keys):
    problems = []
    want = build(manifest, overlay)
    have = {r['key']: r for r in keys.get('rows', [])}
    if len(have) != len(keys.get('rows', [])):
        problems.append('duplicate key in the keys file')
    for r in want['rows']:
        got = have.get(r['key'])
        if got is None:
            problems.append('missing key for ' + r['kind'] + ' ' + r['id'])
        elif got['revision'] != r['revision']:
            problems.append('revision differs for ' + r['kind'] + ' ' + r['id'])
        elif got['id'] != r['id'] or got['kind'] != r['kind'] or got['parent'] != r['parent']:
            problems.append('row differs for ' + r['kind'] + ' ' + r['id'])
    wanted = {r['key'] for r in want['rows']}
    for k in have:
        if k not in wanted:
            problems.append('key with no item: ' + k)
    if keys.get('root') != want['root']:
        problems.append('root differs')
    return problems


def get(manifest, overlay, keys, key):
    row = next((r for r in keys['rows'] if r['key'] == key), None)
    if row is None:
        raise KeyError('no such key')
    for kind, item_id, parent, it in items(manifest, overlay):
        if kind == row['kind'] and item_id == row['id']:
            h = _hashing()
            if h.revision(it) != row['revision']:
                raise ValueError('the item no longer matches its revision: ' + item_id)
            return it
    raise KeyError('key names no item')


def _load(p):
    return json.loads(Path(p).read_text(encoding='utf-8'))


def main(argv):
    if len(argv) >= 5 and argv[1] == 'build':
        keys = build(_load(argv[2]), _load(argv[3]))
        Path(argv[4]).write_text(json.dumps(keys, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')
        print(json.dumps(dict(rows=len(keys['rows']), root=keys['root'])))
        return 0
    if len(argv) >= 5 and argv[1] == 'check':
        problems = check(_load(argv[2]), _load(argv[3]), _load(argv[4]))
        print(json.dumps(dict(problems=problems)))
        return 1 if problems else 0
    if len(argv) >= 6 and argv[1] == 'get':
        print(json.dumps(get(_load(argv[2]), _load(argv[3]), _load(argv[4]), argv[5]), indent=1, ensure_ascii=False))
        return 0
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv))
