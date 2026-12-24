"""Build our overlay, adapter configs, source configs and slots. usage: build.py MANIFEST CALLS.json OUT"""
import json, re, sys, shutil, collections
from pathlib import Path
M = json.loads(Path(sys.argv[1]).read_bytes()); CALLS = json.loads(Path(sys.argv[2]).read_bytes()); OUT = Path(sys.argv[3])
H = 'horus skills/horus/scripts/legis_host.py'
PINS = dict(chiron='46af56a', horus='e3a68b6', legis='c37508d', via_wrapper='via-local abb058a', atlas_rail='268f0c4 (byte-identical rail at 46af56a)')
ST = {s['id']: s for s in M['stations']}; P = {p['id']: p for p in M['ports']}; R = {r['id']: r for r in M['routes']}
MODE = {'code_first': 'standard run', 'judged': 'judged order only', 'judged_heal': 'healing only'}

# ---- what the captures show
dispatched = collections.defaultdict(set); frames = collections.defaultdict(list); ops_at = collections.defaultdict(dict); lanes = collections.defaultdict(set)
for c in CALLS:
    if c['phase'] in ('execute', 'admit', 'select', 'review'):
        if not c['address'] in ('Admission', 'Testgen', 'Build', 'Wiring', 'Examination', 'Delivery'):
            if c['op'] != 'ada.checkpoint':
                dispatched[c['op']].add(c['mode']); ops_at[c['mode']][c['address']] = c['op']
                lanes[(c['mode'], c['address'].rsplit('/', 1)[0])].add(c['op'])
        if c['op'] == 'ada.checkpoint': dispatched['ada.checkpoint'].add(c['mode'])
        frames[c['op']].append(c)
BRANCH = {'janus.compare': 'material_rivals', 'horus.intervene': 'stall', 'horus.defer': 'blocked',
          'horus.resume': 'released', 'horus.reproduce': 'descendants_required'}

def node_status(n):
    if n in dispatched:
        m = dispatched[n]
        return ('standard' if 'code_first' in m else 'judged_only' if 'judged' in m else 'healing_only')
    return 'ada_branch_only' if n in BRANCH else 'never_seen'

def refs(mode, frame):
    """operator -> the frame field that references a result of that operator."""
    found = {}
    for field in ('inputs', 'admitted_inputs', 'cut'):
        v = frame.get(field)
        if not isinstance(v, dict): continue
        for key in v:
            if key in ops_at[mode]: found.setdefault(ops_at[mode][key], field)
            for op in lanes.get((mode, key), ()): found.setdefault(op, field + ' (lane bundle)')
    return found

direct = collections.defaultdict(set)   # (mode, address) -> addresses its frame names
for op, cs in frames.items():
    for c in cs:
        for field in ('inputs', 'admitted_inputs', 'cut', 'predecessors'):
            v = c['frame'].get(field)
            if not isinstance(v, (dict, list)): continue
            for key in v:
                if not isinstance(key, str): continue
                if key in ops_at[c['mode']]: direct[(c['mode'], c['address'])].add(key)
                direct[(c['mode'], c['address'])].update(x for x in ops_at[c['mode']] if x.rsplit('/', 1)[0] == key)
def in_history(mode, address, op):
    todo, seen = [address], set()
    while todo:
        for x in direct.get((mode, todo.pop()), ()):
            if x not in seen: seen.add(x); todo.append(x)
    return any(ops_at[mode].get(x) == op for x in seen)

NEVER_OUT = {'defect': 'no reply field of this name is asked for or read; faults reach horus.settle as gate_failures and residuals',
             'rivals': 'never produced as a value; Janus is reached only by a Lovelace review decision',
             'convergence_frame': 'nothing emits it; horus.intervene is reached only by a Lovelace "stall" decision'}
route_state = {}
for r in R.values():
    a, b = r['from'], r['to']
    if r['emit'] in NEVER_OUT: s = dict(state='never_produced', evidence=NEVER_OUT[r['emit']])
    elif node_status(a) in ('ada_branch_only', 'never_seen') or node_status(b) in ('ada_branch_only', 'never_seen'):
        s = dict(state='not_exercised', evidence='one end is reached only on a Lovelace branch decision; no capture took it')
    elif b == 'ada.checkpoint': s = dict(state='carried', field='result (the review frame is the producer frame)', evidence=H + ':1181')
    elif a == 'ada.checkpoint': s = dict(state='carried', field='selection', evidence=H + ':1100')
    else:
        hit = None
        for c in frames[b]:
            f = refs(c['mode'], c['frame']).get(a)
            if f: hit = (f, c['mode'], c['address']); break
        if hit: s = dict(state='carried', field=hit[0], evidence=f'captured frame {hit[2]} ({MODE[hit[1]]})')
        elif any(in_history(c['mode'], c['address'], a) for c in frames[b]):
            s = dict(state='history_only', evidence=f'{a} ran earlier in the chain that reaches {b}, but no frame of {b} names its result')
        else: s = dict(state='not_in_frame', evidence=f'no captured frame of {b} names a result of {a}, directly or through earlier steps')
    route_state[r['id']] = s

# ---- inputs that come from context, by name
def sample(op, field):
    for c in frames.get(op, []):
        if field in c['frame'] and c['frame'][field] not in (None, {}, [], ''): return {field: c['frame'][field]}
    for c in frames.get(op, []):
        if field in c['frame']: return {field: c['frame'][field]}
    return None
def ctx(node, name):
    """(status, frame field or None, note)"""
    if name == 'package': return 'filled', None, 'host side: Chiron dispatch.py verify(package) before Horus starts; not a frame field'
    if name == 'authority': return 'filled', 'revision', 'authority revision string (identity.authority / revision); no grant object is passed'
    if name == 'epoch': return 'filled', 'scope', 'job + scope + entry stand for the epoch'
    if name == 'uberspec': return 'partial', 'slice', 'only when the host passes --slices; a worker gets its own pieces, never the whole file'
    if name == 'user.go': return 'declared_never_filled', None, 'no frame field or reply carries the go instruction; the manifest file stands in for it'
    if name == 'universe': return 'filled', 'inputs', 'result of chiron.install'
    if name == 'root': return 'partial', 'entry', 'manifest cards and crossings by reference; no root object'
    if name in ('frame',): return 'filled', 'address', 'the frame itself'
    if name in ('current_observations',): return 'filled', 'result', 'review frames carry result and observation'
    if name == 'current_evidence': return 'partial', 'suites' if node == 'horus.settle' else 'result' if node == 'ada.checkpoint' else 'admitted_inputs', 'no single current-evidence value; suites, gate_failures and prior results are passed instead'
    if name == 'repair_grant': return 'filled', 'finding', 'the Reaper reply fields finding + grant, in context "finding"'
    if name == 'terminal_node_receipts': return 'filled', 'cut', 'cut bundle of accepted results plus residuals'
    if name == 'expected_ports': return 'filled', 'admitted_inputs', 'port_contract result'
    if name == 'actual_read': return 'partial', 'fault', 'healing frames carry fault and caller; no read-receipt value is passed in'
    if name == 'root_integration_if_applicable': return 'partial', 'admitted_inputs', 'inside the prior-job bundle'
    if name in ('reproduction_commission', 'blocker', 'changed_prerequisite_or_reconciled_effect'):
        return 'unknown', None, 'only on a Lovelace branch decision; the branch frame carries "branch" and "operand", not this name'
    return 'unknown', None, 'not located'

LINES = {'chiron.install': 'chiron scripts/dispatch.py:bind', 'ada.checkpoint': H + ':961 invoke, :1087-1190 perform',
         'canary.expected': H + ':1950 lane (healing)', 'horus.partial': H + ':2397 partial', 'horus.flash': H + ':1723 heal'}
def code(node): return LINES.get(node, H + ':1011 perform / :961 invoke; order in Legis references/Legis.json')

def example_out(node, name):
    for c in frames.get(node, []):
        if c['phase'] == 'execute':
            keep = {k: c['reply'][k] for k in ('output', 'value') if k in c['reply']}
            return dict(address=c['address'], reply=keep)
    return None

overlay = {}
for p in P.values():
    node, name, inp = p['station'], p['name'], p['direction'] == 'input'
    ns = node_status(node)
    routes = p['routes']
    e = dict(key=f"{node}|{name}|{p['direction']}|268f0c4", station=p['id'].split('.')[0], node=node, patron=ST[node]['actor'],
             direction=p['direction'], name=name, type=p['type'], scope=p['scope'], cardinality=p['cardinality'],
             producers=[R[i]['source'] for i in routes] if inp else [p['id']],
             consumers=[p['id']] if inp else [R[i]['target'] for i in routes],
             guards=sorted({R[i]['guard'] for i in routes}), context=p['context'], station_dispatch=ns, code=code(node), example=None,
             example_source='stand-in worker replies on the pinned code (current field names, fixture values)')
    if not inp and name in NEVER_OUT: st, note, field = 'declared_never_filled', NEVER_OUT[name], None
    elif ns in ('ada_branch_only', 'never_seen'): st, note, field = 'unknown', f'station runs only if Lovelace returns "{BRANCH.get(node)}"; not exercised', None
    elif inp:
        hits = [route_state[i] for i in routes]
        carried = [h for h in hits if h['state'] == 'carried']
        if carried: st, field, note = 'filled', carried[0]['field'].split(' ')[0], 'the whole step result is carried; the port is not named or separated'
        elif p['context']: st, field, note = ctx(node, name)
        elif any(h['state'] == 'history_only' for h in hits): st, field, note = 'partial', None, 'the producer ran earlier in the chain, but its result is not handed to this worker'
        elif any(h['state'] == 'not_in_frame' for h in hits): st, field, note = 'declared_never_filled', None, 'no captured frame references the producer'
        else: st, field, note = 'unknown', None, 'producers never ran in any capture' if hits else 'no fixed route'
    else:
        st, field, note = 'filled', 'reply.value', 'one reply value per step; named outputs of a station are not separated'
        if node == 'ada.checkpoint': field = 'reply.decision'
    e.update(status=st, frame_field=field, note=note)
    if field:
        if inp: e['example'] = sample(node, field)
        else: e['example'] = example_out(node, name)
    overlay[p['id']] = e

# things the runner passes that the Atlas has no port or station for
common = {'address','attempt','entry','identity','inputs','job','operator','output','phase','position','procedure','recipient','requires','return_to','revision','run','scope','ticket'}
portish = {e['frame_field'] for e in overlay.values()}
new_fields = {}
for op, cs in frames.items():
    for c in cs:
        for k, v in c['frame'].items():
            if k not in common and k not in portish:
                new_fields.setdefault(k, dict(status='new', seen_on=set(), example=v))['seen_on'].add(op)
for v in new_fields.values(): v['seen_on'] = sorted(v['seen_on'])
new_stations = {op: dict(status='new', note='dispatched by the runner; the Atlas rail has no station for it',
                         runs=sorted(MODE[m] for m in dispatched[op])) for op in sorted(dispatched) if op not in ST}
new_stations['ariadne.rule'] = dict(status='new', note='Legis audit.py; runs only if the host binds an auditor; Chiron dispatch.py binds none', runs=[])
missing = {'directions': dict(status='missing', note='Legis.json holds directions for megistus.testgen, hecate.enumerate, megistus.up and down; no frame carries them', code='Legis references/Legis.json "directions"; ' + H + ':961 builds the frame without them'),
           'auditor (Ariadne)': dict(status='missing', note='no auditor bound, so audit_stalls returns at once', code=H + ':1634; chiron scripts/dispatch.py:main'),
           'ruling recipient': dict(status='missing', note='rulings are appended to state["mail"]; nothing delivers them (only its length is read)', code=H + ':1451 area and set_aside')}

def dump(name, obj):
    (OUT/name).parent.mkdir(parents=True, exist_ok=True)
    (OUT/name).write_text(json.dumps(obj, indent=1, default=str) + '\n')
dump('overlay.json', dict(schema='rha.atlas-overlay/v1', manifest_revision=M['revision'], pins=PINS, ports=overlay,
                          routes=route_state, stations={n: node_status(n) for n in ST}, not_in_atlas=dict(stations=new_stations, frame_fields=new_fields), missing=missing))
dump('id-map.json', dict(from_revision='268f0c4', to_revision='268f0c4', note='rail unchanged; every ID maps to itself',
                         ids={k: k for k in list(P) + list(R) + [a['id'] for a in M['adapters']] + [d['id'] for d in M['dynamic']]}))

# ---- adapter configs: one per type projection
MEAN = {'identity': 'Equal types: pass the same typed revision.'} | {a['id']: a['meaning'] for a in M['adapters']}
parallel = collections.Counter((r['from'], r['to']) for r in R.values())
for aid in ['identity', 'A01', 'A02', 'A03', 'A04']:
    routes = []
    for r in (x for x in R.values() if x['adapter'] == aid):
        s = route_state[r['id']]
        ready = s['state'] == 'carried' and 'ada.checkpoint' not in (r['from'], r['to'])
        hold = []
        if s['state'] != 'carried': hold.append(s['state'] + ': ' + s['evidence'])
        if 'ada.checkpoint' in (r['from'], r['to']): hold.append('Lovelace steps write no AST node, so there is no source revision to bind')
        if parallel[(r['from'], r['to'])] > 1: hold.append(f"{parallel[(r['from'], r['to'])]} routes share one step result; the host cannot say which part is {r['consume']}")
        if ready and parallel[(r['from'], r['to'])] > 1: ready = False
        unproven = {'R051': 'the AST links only the last node of a bundled lane, so this producer is not recorded'}
        if r['id'] in unproven: ready = False; hold.append(unproven[r['id']])
        if aid in ('A03', 'A04'): hold.append('needs caller and evidence_revision; no convergence frame exists')
        routes.append(dict(route=r['id'], source_port=r['source'], target_port=r['target'], source=f"{r['from']}.{r['emit']}", target=f"{r['to']}.{r['consume']}",
                           guard=r['guard'], scope=r['scope'], source_record=f"AST node with op={r['from']} and its out[0] revision (SESSION/ast)",
                           frame_field=s.get('field'), ready_to_pipe=ready, hold_if=hold))
    frm, to = ('any T', 'the same T') if aid == 'identity' else next((a['from'], a['to']) for a in M['adapters'] if a['id'] == aid)
    dump(f'adapters/{aid}.json', dict(id=aid, from_type=frm, to_type=to, meaning=MEAN[aid], manifest_revision='268f0c4',
         projection=dict(source_revision='out[0] of the producing AST node (the value key)', payload='referenced, never copied or transformed',
                         preserve=['revision', 'run', 'scope', 'step', 'attempt'], rule='hold on any missing value; never fill one in'),
         field_mapping='sources/ast-store.json', counts=dict(routes=len(routes), ready=sum(x['ready_to_pipe'] for x in routes)), routes=routes))

# ---- source configs: where each event field comes from
ev = ['schema','revision','event_id','route','source_port','target_port','adapter','guard','guard_result','source_revision',
      'record.run','record.authority_revision','record.epoch','record.node_id','record.module','record.procedure','record.occurrence','record.attempt',
      'record.actor','record.phase','record.input_revision_refs','record.output_revision_refs','record.evidence_refs','record.recipient','record.status',
      'caller','evidence_revision','step','ast_ref']
NO = 'no source today'
const = {'schema': 'constant atlas.adapter-event/v1', 'revision': 'constant 268f0c4 (manifest)'}
from_route = {k: 'manifest route' for k in ('route','source_port','target_port','adapter','guard')}
from_station = {k: 'manifest station of route.from (constant, not observed)' for k in ('record.module','record.procedure','record.actor')}
def source(name, path, reads, fields, notes):
    dump(f'sources/{name}.json', dict(id=name, reads=reads, location=path, event_fields={f: fields.get(f, NO) for f in ev},
         can_emit_route_events=all(fields.get(f, NO) != NO for f in ev[:25] if not f.startswith('record.evidence')), notes=notes))
source('ast-store', 'SESSION/ast/objects + CanaryBox.json["ast"]', 'one node per settled, failed or refused step',
  const | from_route | from_station | {'event_id': 'hash(route, producer node ref, consumer node ref)', 'guard_result': 'always "unknown": Horus never evaluates rail guards',
   'source_revision': 'producer node out[0]; held when the pair has more than one route', 'record.run': 'step prefix (CanaryBox identity.execution, or healing child run)',
   'record.authority_revision': 'CanaryBox identity.authority', 'record.epoch': 'node.scope (card:x, edge:x-y, ROOT, CUT)', 'record.node_id': 'node.op',
   'record.occurrence': 'node.step without #attempt', 'record.attempt': 'number after # (0 for steps passed by rule, which the schema refuses)',
   'record.phase': 'projection: a node is written when the step returns, so "return"', 'record.input_revision_refs': 'node.in',
   'record.output_revision_refs': 'node.out', 'record.evidence_refs': '[] (nodes hold none)', 'record.recipient': 'op of the consuming node',
   'record.status': 'node.status settled->returned, failed->failed', 'step': 'node.step', 'ast_ref': 'CanaryBox ast[step]'},
  'The only source that records which step fed which (node.from). Walk back through steps the Atlas has no station for. Lovelace steps write no node.')
source('horus-session', 'SESSION/CanaryBox.json', 'ledger, history, accepted, active, deferred, gate_failures, findings, mail',
  const | from_station | {'record.run': 'history[0] / identity.execution', 'record.authority_revision': 'identity.authority', 'record.node_id': 'ledger.operator',
   'record.occurrence': 'history[1] address, joined to ledger on ticket', 'record.attempt': 'attempts[run/address]', 'record.phase': 'ledger.phase (select, execute, review)',
   'record.evidence_refs': 'accepted[address].evidence (free text from the worker, not a revision)', 'record.status': 'active->in_flight, accepted->returned, deferred->deferred'},
  'Knows timing, usage and state, not which revision went where. Use it to add status and timing to AST events.')
source('chiron-ledgers', 'WORKSPACE/.chiron/ledgers.sqlite', 'events(kind, run_id, occurrence, phase, data)',
  const | {'record.run': 'events.run_id', 'record.occurrence': 'events.occurrence', 'record.phase': 'events.phase'},
  'Nothing in the standard runner writes it: neither Horus nor Chiron dispatch.py calls chiron_ledgers.py. Schema only.')
source('canary', 'SESSION/canary.sqlite and SESSION/canary-box/', 'placements, attempts, expected, reads, matrix; box.json, study.jsonl',
  const | {'record.run': 'context.payload run_id', 'record.attempt': 'attempts.attempt'},
  'Records test-level canary flow, not rail routes. Keep it in the collector snapshot format, as ADAPTER.md item 6 says.')
source('via-rails-log', 'Via job folder: calls.jsonl, run.json, run.jsonl (via_wrapper make/job.js, telemetry.js)', 'one record per model call',
  const | {'record.occurrence': 'calls.address', 'record.attempt': 'calls.attempt', 'record.authority_revision': 'calls.revision', 'record.node_id': 'calls.step',
   'record.status': 'calls.ended (finished, stopped, cut off, refused, error): needs a mapping'},
  'Via also runs Horus, so its session folder is the better source (ast-store). calls.jsonl adds tokens and time per call.')

# ---- the outside edges (slots; piping is a later stage)
SLOT = lambda i, **k: dict(id=i, **k, adapter_instructions='')
line = 'JSON lines, one object per line with an id: chiron scripts/dispatch.py'
slots = [
 SLOT('model.claude-host', goes_in='{id, actor, code, frame}; frame fields as in overlay.json', comes_back='{id, reply:{ticket (same), evidence, consumed:true, output, value, current, revision, actor}, records:{name: body}}', format=line,
      errors='{id, limit:{retry_after, sent}} on provider limit; {id, busy:true} if not started; a reply missing ticket, evidence or consumed holds the lane', timeouts='{id, activity:"token"|"tool"}; 30 s silence stalls; tool steps 600 s; silent mark 900 s', usage='reply.usage {input, output} integers, else "unknown"', port='Loom M02/M12; Via make/host.js'),
 SLOT('model.lmstudio', goes_in='{system, messages, maxTokens, schema, thinking:"on"|"off"|unset}', comes_back='{usage:{input,output,reasoning}|null, cut, endpointTps} + streamed text and thought', format='LM Studio /api/v1/chat (thinking set, no schema) else OpenAI-compatible /v1; default http://127.0.0.1:1234',
      errors='"Could not reach <origin>..."; "<status>: <body>"; "stream ended early"; refuses thinking off with a schema', timeouts='caller supplies abort signal; Via limits.stallMs and perCallMs', usage='result.stats input_tokens, total_output_tokens, reasoning_output_tokens', port='Via make/adapter.js; Loom M02'),
 SLOT('model.ollama', goes_in='same port request', comes_back='same port reply', format='/api/chat with think and format', errors='as above; e.error from the stream', timeouts='as above', usage='prompt_eval_count, eval_count; reasoning not reported', port='Via make/adapter.js; Loom M02'),
 SLOT('model.openai-compatible', goes_in='same port request', comes_back='same port reply', format='OpenAI streaming', errors='as above; cannot switch thinking', timeouts='as above', usage='endpoint usage, else not reported', port='Via providers.js; Loom M02'),
 SLOT('model.cloud-providers', goes_in='same port request plus a saved key held by the app', comes_back='same port reply', format='Anthropic, OpenAI, Gemini streaming', errors='provider status and body; key never in records', timeouts='as above', usage='provider usage', port='Via providers.js + keys.js; Loom M02 (D-14)'),
 SLOT('examiner', goes_in='frame for examiner.independent: admitted_inputs, producers', comes_back='reply.independent_witness = record {kind:"witness", ticket, revision, gate:null, verdict:"PASS", actor not in producers}', format=line, errors='missing or producer-authored witness is refused', timeouts='as model.claude-host', usage='as model', port='Loom M08 (says "examiner not run")'),
 SLOT('tools-and-host', goes_in='{id, tools_for: actor, code}', comes_back='{id, tools:[names]}; only Bash/shell and Read/Write/Edit pass, shell only on shell operators', format=line, errors='no answer or an extra tool holds the step', timeouts='tools answer within stall seconds', usage='none', port='Loom M12, M17'),
 SLOT('tools.suite-runner', goes_in='horus.run_suite frame: suite, blank, blank_scope; born frame: born{tests,witness,scope,mode}, script{key,path}', comes_back='cases[{id, result}], suite sha, actor; born: value naming the stored born report', format='Legis run_suite.py, born.py, report.py', errors='suite failed, nothing passed, or blank run still passes: held', timeouts='binding deadline', usage='none', port='Loom M17; Via make/sandbox.js'),
 SLOT('sessions-and-files', goes_in='manifest{commission, authority, execution, cards, crossings}, session folder, slices folder', comes_back='CanaryBox.json, ast/, refs/, records/; writer replies files:[absolute paths]', format='JSON files; references {address, sha256}', errors='"existing session: reconcile before restarting"; changed reference; missing file', timeouts='none', usage='none', port='Loom M04, M08'),
 SLOT('telemetry', goes_in='one record per model call', comes_back='nothing (append only)', format='Via telemetry.js FIELDS; atlas.adapter-event/v1 for route events; chiron.atlas.snapshot/v1 from collect.py', errors='a bad line is counted, never skipped silently', timeouts='none', usage='input, output, thinking, total tokens, ms, tokens/s', port='Loom M05, M09'),
 SLOT('canary-box', goes_in='canary_box folder on the ROOT run_suite frame (--canary-box)', comes_back='box.json, study.jsonl, runs/', format='Legis report.py and flow.py', errors='a canary problem is data and never holds a run', timeouts='none', usage='counts: laid, fired, never fired, red, not run, changed tests', port='Loom M09'),
 SLOT('mcp', goes_in='unknown', comes_back='unknown', format='MCP', errors='unknown', timeouts='unknown', usage='unknown', port='Loom M11 (1.1); no MCP exists in Horus, Legis or Chiron today'),
 SLOT('delivery', goes_in='horus.deliver frame: admitted_inputs, findings', comes_back='reply.recipient_effect = record {kind:"effect", ticket, revision, gate:null, verdict:"PASS", actor}', format=line, errors='open findings refuse delivery; missing effect refused', timeouts='as model.claude-host', usage='as model', port='Loom M08 (save app to a folder)'),
]
dump('slots.json', slots)
dump('proposals.json', dict(status='PROPOSALS ONLY; nothing decided or built',
  dynamic=[dict(id=d['id'], source=f"{d['source']}.{d['output']}", proposal=p) for d, p in zip(M['dynamic'], [
    'Resolve from the AST: the first rerun node after horus.reopen; hold until a reopen frame names a stable rail ID.',
    'Resolve from the continuation saved by horus.defer (address + attempt); hold if absent. No capture has one.',
    'Do not add a port. Derive one receipt per terminal disposition from AST nodes plus deferred[], typed TerminalReceipt at the target only (see untyped_receipt).',
    'Keep as a fixed pair S19.O01 -> S20.I01, released only on a matched changed prerequisite.',
    'Leave unbound until reproduction is commissioned; no code path has produced a descendant.',
    'Return to the saved Megistus caller from the frame; hold while nothing emits a convergence frame.'])],
  unconsumed=[dict(port=i, name=f"{P[i]['station']}.{P[i]['name']}", proposal=q) for i, q in zip(M['unconsumed'], [
    'Wire to the owner: it is what set-aside and open rulings already mean (state["mail"] to "owner").',
    'Terminal: delivery report goes to the person.', 'Terminal: continuation is the resumable session folder.',
    'Terminal: lineage report goes to the person.', 'Terminal: partial artifact goes to the person.',
    'Terminal: residual report goes to the person.', 'Terminal: continuation is the resumable session folder.'])],
  context_only=[dict(port=i, name=f"{P[i]['station']}.{P[i]['name']}", today=overlay[i]['status'], field=overlay[i]['frame_field'],
                     proposal=('bind to frame field "%s"' % overlay[i]['frame_field']) if overlay[i]['frame_field'] else 'host-owned; leave as a named slot until a real source exists') for i in M['context_only']],
  untyped_receipt='Give terminal_node_receipt the type TerminalReceipt in the producer too, so DY03 is identity and A02 stays unused. It is a rail change, so it needs a new manifest revision.'))
