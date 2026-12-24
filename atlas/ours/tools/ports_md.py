"""Readable table of every port. usage: ports_md.py OURS"""
import json, sys
from pathlib import Path
O = Path(sys.argv[1]); M = json.loads((O/'io-manifest.json').read_bytes()); o = json.loads((O/'overlay.json').read_bytes())
esc = lambda s: str(s).replace('|', '/')
out = ['# Every port', '', 'Status: filled, partial, declared_never_filled, unknown. Full records and examples are in overlay.json.', '']
for st in M['stations']:
    out += [f"## {st['key']} {st['id']} ({st['actor']}, {o['stations'][st['id']]})", '', '| Port | Dir | Name | Type | Routes | Required or context | Status | Frame field | Note |', '|---|---|---|---|---|---|---|---|---|']
    for i in st['ports']:
        p = next(x for x in M['ports'] if x['id'] == i); e = o['ports'][i]
        out.append(f"| {i} | {p['direction'][:-3]} | {p['name']} | {p['type']} | {len(p['routes'])} | {'context' if p['context'] else 'required'} | {e['status']} | {esc(e['frame_field'] or '')} | {esc(e['note'])} |")
    out.append('')
(O/'PORTS.md').write_text('\n'.join(out) + '\n')
