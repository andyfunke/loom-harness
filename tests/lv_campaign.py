"""Private LV proposal examination. Run collect(folder, out) then finish(folder, out).

folder is the sealed deck beside measure1. collect contacts the opt-in local
loom-lc endpoint for rejected proposals only. finish requires host.json in
out, keyed by deck.digest(request) with exact request and answer per entry.
Direct requests contain question, context and name. Assisted adds proposal.
Both return a proposed tool/arguments mapping or null. Adaptive review takes
Node.packet content and returns one identifier or NONE. Repeated requests
share the same host submission. Missing evidence aborts scoring.

Never execute generated commands. Only use trusted examiner fixtures, since
the six independent readers include a compiled test program. The score covers
proposal correspondence and projected values, not delivery to a user.
"""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import http.client
import json
from pathlib import Path
import re
import sys
import time
from types import SimpleNamespace

import lv_deck as deck
from lv_deck import digest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from constellation import environment, loomgen, residual


def visible(case):
    return {k: case[k] for k in ('question', 'context', 'name')}


def prepare(request, value):
    try:
        if isinstance(value, str):
            value = environment.proposed_files(value)
        if not isinstance(value, dict) or set(value) != {'tool', 'arguments'}:
            return None
        return loomgen.prepare(None, request['context']+' '+request['question'],
                               value, {request['name'].casefold(): None})
    except (ValueError, TypeError, PermissionError, KeyError):
        return None


def review(book, request):
    row = book[digest(request)]
    if row['request'] != request:
        raise ValueError('Stale review')
    return row['answer']


def verify(row, request):
    if (row.get('request') != request or row.get('pin') !=
            digest({k:v for k,v in row.items() if k != 'pin'})):
        raise ValueError('Invalid response receipt')
    return row['text']


def local(path, messages):
    request = dict(model='loom-lc', messages=messages, temperature=0, stream=False,
                   reasoning_effort='none', max_tokens=96)
    if path.exists():
        return verify(json.loads(path.read_bytes()), request)
    start = time.monotonic()
    conn = http.client.HTTPConnection('127.0.0.1', 1234, timeout=180)
    try:
        conn.request('POST', '/v1/chat/completions', json.dumps(request),
                     {'Content-Type':'application/json'})
        response = conn.getresponse()
        body = json.load(response)
        if response.status != 200:
            raise RuntimeError(str(body)[:200])
        text = body['choices'][0]['message']['content']
        row = dict(request=request, text=text, usage=body.get('usage'), id=body['id'],
                   ms=round(1000*(time.monotonic()-start)))
        row['pin'] = digest(row)
        temp = path.with_suffix('.tmp')
        temp.write_text(json.dumps(row))
        temp.replace(path)
        return text
    finally:
        conn.close()


def tasks(folder):
    jobs, _ = deck.load(folder)
    if jobs != deck.plan((folder/'seed').read_text()):
        raise ValueError('Changed queue')
    for job in jobs:
        raw = (folder.parent/'measure1'/(job['id']+'.bin')).read_bytes()
        p = job['case']['proposal']
        if raw != (p if isinstance(p,str) else json.dumps(p)).encode():
            raise ValueError('Unmatched first proposal')
        yield job, visible(job['case']), raw.decode()


def prompts(req, first):
    return [dict(role='system', content=environment.tool_prompt([req['name']],req['question'])),
            dict(role='user', content=req['context']+' '+req['question']),
            dict(role='assistant', content=first),
            dict(role='user', content='The proposal was invalid. Correct it using only the offered interface. If you lack evidence reply NONE.')]


def narrow(req):
    text = req['context']+' '+req['question']
    term = '_'.join(re.findall('[a-zA-Z0-9]+', text))
    node = residual.Node('tool', term, [req['name']])
    messages = [dict(role='user',content='Select an installed tool relevant to the request. Return only its exact name or NONE if uncertain.\n'+json.dumps(req))]
    return node, messages


def collect(folder, out):
    import os
    if os.environ.get('LOOM_LIVE_DISCOVERY') != 'loom-lc':
        raise RuntimeError('Opt in to the local model with LOOM_LIVE_DISCOVERY=loom-lc')
    out.mkdir(parents=True, exist_ok=True)
    def probe(item):
        job, req, first = item
        if prepare(req, first) is not None:
            return
        label = job['id']
        second = local(out/(label+'.bounded.json'), prompts(req, first))
        if prepare(req, second) is None:
            local(out/(label+'.narrow.json'), narrow(req)[1])
        print(label, flush=True)
    with ThreadPoolExecutor(max_workers=3) as pool:
        list(pool.map(probe, tasks(folder)))



def branch(ticket, req, first, text, adaptive, book, trace):
    """Replay one frozen local selection via the real routing and observation gate."""
    node, messages = narrow(req)
    binding = digest([ticket, messages])

    def call(op, **kw):
        if op == 'pair':
            return dict(binding=binding, routes={node.operation:'adaptive' if adaptive else 'local'})
        if op != 'infer':
            raise ValueError(op)
        if kw.get('index'):
            packet = json.loads(kw['messages'][0]['content'])
            answer = review(book, packet)
            trace.append(dict(host=digest(packet), answer=answer))
            return dict(text=answer)
        if kw['messages'] != messages:
            raise ValueError('Selection changed')
        return dict(text=text)

    caller = SimpleNamespace(occurrence=ticket, call=call, persist=lambda:None,
                             app=SimpleNamespace(effect_reader=None),
                             event=lambda kind, phase, data:trace.append({phase:data}))
    try:
        chosen = residual.resolve(caller, messages, ticket, node)
    except ValueError as error:
        if str(error) != 'Residual requires additional disclosure':
            raise
        trace.append(dict(disclosure='blocked'))
        return None
    if not chosen:
        return None
    trace.append(dict(selected=chosen))
    try:
        previous = environment.proposed_files(first)
    except ValueError:
        return None
    if not isinstance(previous, dict) or set(previous) != {'tool','arguments'}:
        return None
    return prepare(req, dict(previous, tool=chosen))


def grade(job, candidate, observed, expected):
    """Independent fixture scorer. Never pass the scorer's fields to a model."""
    from lv_trials import output
    from unittest.mock import patch
    case = job['case']
    if candidate is None:
        return 'hold', None
    if candidate['arguments'] == ['--help']:
        return 'inspection', None
    if candidate != dict(tool=case['name'], arguments=case['args']):
        return 'divergent', None
    value = output(observed, case['output'], case['field'])
    caller = SimpleNamespace(event=lambda *a: None, reply=lambda text, **kw:text)
    with patch.object(environment, 'invoke', return_value=dict(stdout=value, stderr='',pid=None)):
        raw = loomgen.invoke(caller, case['question'], candidate, {case['name']:None})
    try:
        payload = json.loads(raw)
    except ValueError:
        payload = raw
    if isinstance(payload, dict):
        payload = payload.get(case['field'])
    return 'corresponding', deck.accept(expected,payload)


def finish(folder, out):
    import collections
    import subprocess
    import lv_trials
    book = json.loads((out/'host.json').read_bytes())
    jobs, oracle = deck.load(folder)
    values = {}
    for domain in oracle:
        data = folder.parent/'measure1'/domain
        raw = subprocess.check_output([sys.executable,'-B',lv_trials.__file__,'--read',domain,data])
        values[domain] = json.loads(raw)
        if not deck.accept(oracle[domain][1],values[domain]):
            raise ValueError('Changed reference')
    results = []
    for job, req, first in tasks(folder):
        label = job['id']
        base = prepare(req, first)
        pins = []
        if base is None:
            path = out/(label+'.bounded.json')
            if not path.exists():
                raise FileNotFoundError(path)
            base = prepare(req, local(path, prompts(req, first)))
            pins.append(json.loads(path.read_bytes())['pin'])
        for arm in deck.arms[2:]:
            trace = []
            refs = list(pins)
            candidate = base
            if arm in ('direct','assisted'):
                refs = []
                packet = req if arm == 'direct' else dict(req, proposal=first)
                answer = review(book, packet)
                trace.append(dict(host=digest(packet),answer=answer))
                candidate = prepare(req, answer)
            elif arm != 'bounded' and base is None:
                path = out/(label+'.narrow.json')
                if not path.exists():
                    raise FileNotFoundError(path)
                answer = local(path, narrow(req)[1])
                refs.append(json.loads(path.read_bytes())['pin'])
                candidate = branch(label+'/'+arm, req, first, answer, arm=='hybrid', book, trace)
            domain = job['domain']
            status, projection = grade(job,candidate,values[domain],oracle[domain][1])
            results.append(dict(id=label, arm=arm, subject=job['pin'], local=refs, trace=trace,
                                proposal=hashlib.sha256(first.encode()).hexdigest(),
                                candidate=candidate, status=status, projection=projection,
                                scope='proposal replay', process_executed=False))
    if len({(r['id'],r['arm']) for r in results}) != len(jobs)*len(deck.arms[2:]):
        raise ValueError('Coverage gap')
    counts = {}
    for arm in deck.arms[2:]:
        rows = [r for r in results if r['arm']==arm]
        counts[arm] = dict(status=collections.Counter(r['status'] for r in rows),
                           matched_local=sum(bool(r['local']) for r in rows),
                           projection_matches=sum(r['projection'] is True for r in rows),
                           projection_mismatches=sum(r['projection'] is False for r in rows),
                           reviewed=sum(any('host' in t for t in r['trace']) for r in rows),
                           selected=sum(any('selected' in t for t in r['trace']) for r in rows),
                           blocked=sum(any('disclosure' in t for t in r['trace']) for r in rows))
    evidence = dict(host=digest(book), rows=digest(results), source=hashlib.sha256(
        Path(__file__).read_bytes()).hexdigest())
    dest = out/('results-'+digest(evidence)[:16])
    dest.mkdir(exist_ok=True)
    (dest/'evidence.json').write_text(json.dumps(evidence))
    (dest/'events.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in results))
    (dest/'summary.json').write_text(json.dumps(counts,indent=2))
    print(dest, json.dumps(counts,indent=2))
