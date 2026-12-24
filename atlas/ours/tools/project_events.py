"""Turn a saved Horus session's AST into atlas.adapter-event/v1 lines. Read only; nothing is invented.
usage: project_events.py MANIFEST SESSION_DIR OUT.jsonl OVERLAY"""
import hashlib, json, sys, collections
from pathlib import Path
M = json.loads(Path(sys.argv[1]).read_bytes()); S = Path(sys.argv[2]); OUT = Path(sys.argv[3])
ST = {s['id']: s for s in M['stations']}
ROUTES = collections.defaultdict(list)
for r in M['routes']:
    if not r.get('draft'): ROUTES[(r['from'], r['to'])].append(r)
NEVER = {i for i, r in json.loads(Path(sys.argv[4]).read_bytes())['routes'].items() if r['state'] == 'never_produced'}
box = json.loads((S/'CanaryBox.json').read_bytes())
ident = box['identity']; refs = box['ast']
def load(ref): return json.loads((S/'ast'/'objects'/ref.rsplit('@', 1)[1]).read_bytes())
nodes = {}
for step, ref in refs.items():
    if '#' in step and '@' in str(ref):
        n = load(ref)
        if n.get('sg') == 'node' and 'op' in n: nodes[step] = (ref, n)

def station_parents(node, seen):
    """Nearest earlier steps whose operator is a rail station."""
    for p in node.get('from', []):
        step = p.get('step')
        if step in seen: continue
        seen.add(step)
        if step not in nodes: continue
        ref, n = nodes[step]
        if n['op'] in ST: yield step, ref, n
        else: yield from station_parents(n, seen)

lines, hit, held = [], collections.Counter(), collections.Counter()
for cstep, (cref, c) in nodes.items():
    if c['op'] not in ST: continue
    for pstep, pref, p in station_parents(c, set()):
        pair = ROUTES.get((p['op'], c['op']), [])
        for r in pair:
            if r['id'] in NEVER:
                held['event not written: the step result is not the output this route names'] += 1; continue
            hit[r['id']] += 1
            body, _, attempt = pstep.rpartition('#')
            st = ST[r['from']]
            rec = dict(run=body.split('/', 1)[0], authority_revision=ident.get('authority'), epoch=p.get('scope'), node_id=p['op'],
                       module=st['entry'], procedure=st['procedure'], occurrence=body, attempt=int(attempt), actor=st['actor'], phase='return',
                       input_revision_refs=p.get('in', []), output_revision_refs=p.get('out', []), evidence_refs=[], recipient=c['op'],
                       status={'settled': 'returned', 'failed': 'failed'}.get(p.get('status'), p.get('status')))
            e = dict(schema='atlas.adapter-event/v1', revision=M['revision'],
                     event_id=hashlib.sha256(f"{r['id']}|{pref}|{cref}".encode()).hexdigest()[:32],
                     route=r['id'], source_port=r['source'], target_port=r['target'], adapter=r['adapter'], guard=r['guard'],
                     guard_result='unknown', record={k: v for k, v in rec.items() if v is not None}, step=pstep, ast_ref=pref)
            if len(pair) > 1: held['pair has several routes; output cannot be split by port'] += 1
            elif len(p.get('out', [])) != 1: held[f"producer has {len(p.get('out', []))} outputs; no single source revision"] += 1
            else: e['source_revision'] = p['out'][0]
            lines.append(json.dumps(e, sort_keys=True))
OUT.write_text(''.join(x + '\n' for x in lines))
print(json.dumps(dict(ast_nodes=len(nodes), station_nodes=sum(n['op'] in ST for _, n in nodes.values()), events=len(lines),
      routes_seen=len(hit), held=held)))
