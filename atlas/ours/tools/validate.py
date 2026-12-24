"""Check our package. usage: validate.py OURS_DIR ATLAS_DIR"""
import json, sys, glob
from pathlib import Path
O, A = Path(sys.argv[1]), Path(sys.argv[2]); load = lambda p: json.loads(p.read_bytes())
M = load(O/'io-manifest.json'); bad = []
def need(ok, msg):
    if not ok: bad.append(msg)
need((O/'io-manifest.json').read_bytes() == (A/'io-manifest.json').read_bytes(), 'manifest differs from theirs')
need((O/'adapter.schema.json').read_bytes() == (A/'adapter.schema.json').read_bytes(), 'schema differs from theirs')
ids = [x['id'] for k in ('stations', 'ports', 'routes', 'adapters', 'dynamic') for x in M[k]]
need(len(ids) == len(set(ids)), 'duplicate ids')
P = {p['id']: p for p in M['ports']}; A_ = {a['id']: a for a in M['adapters']}
for r in M['routes']:
    s, t = P.get(r['source']), P.get(r['target'])
    need(s and t and s['direction'] == 'output' and t['direction'] == 'input', r['id'] + ' ports')
    if not (s and t): continue
    if r['adapter'] == 'identity': need(s['type'] == t['type'], r['id'] + ' identity across types')
    else: need((A_[r['adapter']]['from'], A_[r['adapter']]['to']) == (s['type'], t['type']), r['id'] + ' adapter types')
covered = [x['route'] for f in glob.glob(str(O/'adapters/*.json')) for x in load(Path(f))['routes']]
need(sorted(covered) == sorted(r['id'] for r in M['routes']), 'each route in exactly one adapter config')
o = load(O/'overlay.json')
need(set(o['ports']) == set(P), 'overlay ports'); need(set(o['routes']) == {r['id'] for r in M['routes']}, 'overlay routes')
schema = load(O/'adapter.schema.json')
fields = [f for f in schema['required'] if f != 'record'] + ['record.' + f for f in schema['properties']['record']['required']]
src = sorted(glob.glob(str(O/'sources/*.json')))
for f in src:
    d = load(Path(f)); need(all(d['event_fields'].get(x) for x in fields), f + ' missing a required field')
for s in load(O/'slots.json'):
    need(all(s.get(k) for k in ('goes_in', 'comes_back', 'format', 'errors', 'timeouts', 'usage', 'port')) and s['adapter_instructions'] == '', s['id'] + ' slot')
need(set(load(O/'id-map.json')['ids']) >= set(P), 'id map')
print(json.dumps(dict(ports=len(P), routes=len(M['routes']), adapter_routes=len(covered), required_fields=len(fields), sources=len(src), errors=bad)))
sys.exit(1 if bad else 0)
