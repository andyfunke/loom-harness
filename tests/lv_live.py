"""Fresh per-occurrence LV inference. Only trusted, synthetic LV inputs.

Invoke run(folder, out, arms, workers) from the host rail. Do not put personal
prompts into the synthetic fixture. Only the examiner grades candidate commands.
The executable under test is never launched by model output.
"""
import collections
import concurrent.futures
import http.client
import json
import os
from pathlib import Path
import shutil
import subprocess
import threading
import time
import uuid
from types import SimpleNamespace

from lv_campaign import tasks, narrow, prepare, grade, digest, environment, residual, deck


def check(entry, ids):
    # A provider-confirmed immediate EOS is an observed non-answer. An
    # interrupted connection or absent message is missing evidence.
    empty_stop = (entry.get('provider')=='gemma' and entry.get('finish')=='stop'
                  and (entry.get('usage') or {}).get('completion_tokens',0)>0)
    if (not entry.get('request') or not entry.get('id')
            or not isinstance(entry.get('text'),str) or
            (not entry['text'].strip() and not empty_stop)):
        raise ValueError('Missing live evidence')
    if entry['id'] in ids:
        raise ValueError('Reused provider response')
    ids.add(entry['id'])


def audit(row, ids):
    calls = row['calls']
    for call in calls:
        check(call, ids)
    sequence = [x['provider'] for x in calls]
    g, f = 'gemma', 'chatgpt'
    allowed = dict(bounded=[[g]], recursive=[[g],[g,g]],
                   hybrid=[[g,g,f]] if row.get('review') else [[g],[g,g]],
                   direct=[[f]], assisted=[[f]])
    if sequence not in allowed[row['arm']]:
        raise ValueError('Incomplete or incorrect live route')


def decode(events):
    threads = [e['thread_id'] for e in events if e['type']=='thread.started']
    complete = [e for e in events if e['type']=='turn.completed']
    items = [e['item'] for e in events if e['type']=='item.completed']
    if (len(threads)!=1 or len(complete)!=1 or not complete[0].get('usage')
            or any(i['type'] not in ('agent_message','reasoning') for i in items)):
        raise ValueError('Unexpected tool use or incomplete ChatGPT turn')
    outputs = [i['text'] for i in items if i.get('phase')=='final_answer']
    if len(outputs)!=1:
        raise ValueError('No unique final reply')
    return dict(id=threads[0],text=outputs[0],usage=complete[0]['usage'])


def frontier(messages, empty):
    exe = shutil.which('codex')
    if not exe or os.getenv('LV_CHATGPT')!='live':
        raise RuntimeError('Live ChatGPT opt-in required')
    args = [exe,'exec','--ephemeral','--skip-git-repo-check','--sandbox','read-only',
            '--no-subagents','--no-read-memories','--web-search','disabled',
            '--effort','low','--json','-']
    prompt = ('Act solely as the next assistant in this synthetic transcript. No tools, '
              'file access or external actions. Respond with the requested proposal only. '
              'Use only supplied evidence. Return NONE if unresolved.\n'+json.dumps(messages))
    p = subprocess.run(args,cwd=empty,input=prompt.encode(),capture_output=True,timeout=150,
                       creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    events = [json.loads(line) for line in p.stdout.splitlines() if line.strip()]
    if p.returncode:
        raise RuntimeError(str([e.get('message','') for e in events if e['type']=='error'])[:300])
    return decode(events)


def gemma(messages):
    if os.getenv('LOOM_LIVE_DISCOVERY')!='loom-lc':
        raise RuntimeError('Live Gemma opt-in required')
    client = http.client.HTTPConnection('127.0.0.1',1234,timeout=180)
    body = dict(model='loom-lc',messages=messages,stream=False,reasoning_effort='none',
                temperature=0,max_tokens=128)
    try:
        client.request('POST','/v1/chat/completions',json.dumps(body),
                       {'Content-Type':'application/json'})
        response = client.getresponse()
        data = json.load(response)
        if response.status!=200 or data['model']!='loom-lc':
            raise RuntimeError('Check local model')
        choice = data['choices'][0]
        if choice.get('finish_reason')!='stop':
            raise ValueError('Incomplete Gemma response')
        return dict(id=data['id'],usage=data.get('usage'),text=choice['message']['content'],
                    finish=choice['finish_reason'])
    finally:
        client.close()


def trial(arm, req, first, row, dispatch):
    question = (req['context']+' '+req['question']).strip()
    system = environment.tool_prompt([req['name']],question)
    messages = [dict(role='system',content=system),dict(role='user',content=question)]
    initial = prepare(req,first)
    if arm!='direct':
        messages += [dict(role='assistant',content=first),
                     dict(role='user',content='Verify this draft for my original request. Reply KEEP '
                          'if it is a supported command, a corrected JSON command if repairable, '
                          'or NONE if unsure. No explanation.')]
    answer = dispatch('chatgpt' if arm in ('direct','assisted') else 'gemma',messages)
    candidate = initial if arm!='direct' and answer.strip()=='KEEP' else prepare(req,answer)
    if candidate or arm not in ('recursive','hybrid'):
        return candidate

    node, selection = narrow(req)
    binding = digest([row['occurrence'],selection])
    def call(op, **kw):
        if op=='pair':
            return dict(binding=binding,routes={node.operation:'adaptive' if arm=='hybrid' else 'local'})
        if op!='infer':
            raise ValueError(op)
        review = bool(kw.get('index'))
        if review:
            if arm!='hybrid' or kw['messages']!=node.packet():
                raise ValueError('Invalid disclosure')
            row['review'] = True
        value = dispatch('chatgpt' if review else 'gemma',kw['messages'])
        return dict(text=value,usage=row['calls'][-1].get('usage'))

    caller = SimpleNamespace(occurrence=row['occurrence'],call=call,persist=lambda:None,
                             app=SimpleNamespace(effect_reader=None),
                             event=lambda k,p,v:row['route'].append({p:v}))
    try:
        name = residual.resolve(caller,selection,row['occurrence']+'/tool',node)
    except ValueError as exc:
        if str(exc)!='Residual requires additional disclosure':
            raise
        row['blocked'] = True
        return None
    row['selected'] = name
    if not name:
        return None
    try:
        draft = environment.proposed_files(first)
    except ValueError:
        return None
    if isinstance(draft,dict) and set(draft)=={'tool','arguments'}:
        return prepare(req,dict(draft,tool=name))
    return None



def run(folder, out, arms, workers, limit=None):
    import lv_trials
    from constellation import governer
    if not set(arms)<=set(deck.arms[2:]) or not 1<=workers<=4:
        raise ValueError('Unknown arm or concurrency')
    items = list(tasks(folder))
    _, oracle = deck.load(folder)
    observed = {}
    for domain in oracle:
        data = folder.parent/'measure1'/domain
        raw = subprocess.check_output([os.sys.executable,'-B',lv_trials.__file__,'--read',domain,data])
        observed[domain] = json.loads(raw)
        if not deck.accept(oracle[domain][1],observed[domain]):
            raise ValueError('Changed reference')
    done, attempts, empty = [out/k for k in ('done','attempts','empty')]
    for path in (done,attempts,empty):
        path.mkdir(exist_ok=True,parents=True)
    lock = threading.Lock()
    seen = set()
    completed = set()
    for path in done.glob('*.json'):
        row = json.loads(path.read_bytes())
        audit(row,seen)
        completed.add((row['id'],row['arm'],row['subject']))
    queue = [(job,req,first,arm) for job,req,first in items for arm in arms
             if (job['id'],arm,job['pin']) not in completed]
    counts = collections.Counter()
    stop = threading.Event()

    def execute(item):
        if stop.is_set():
            return
        job,req,first,arm = item
        key = job['id']+'-'+arm
        occurrence = uuid.uuid4().hex
        row = dict(id=job['id'],subject=job['pin'],arm=arm,occurrence=occurrence,
                   route=[],calls=[],started=time.time(),draft=digest(first) if arm!='direct' else None)
        path = attempts/(occurrence+'.json')
        def save():
            path.write_text(json.dumps(row))
        def dispatch(provider,messages):
            ticket = occurrence+'/'+str(len(row['calls']))
            decision = governer.authorize(dict(caller=ticket,revision=digest(messages),
                    phase='live',proposed=provider,options=[provider]),
                    rule='User authorized live synthetic LV inference only')
            row['route'].append(decision)
            save()
            if decision['status']!='authorized' or decision['target']!=provider:
                raise PermissionError('Dispatch held')
            start = time.time()
            response = gemma(messages) if provider=='gemma' else frontier(messages,empty)
            response.update(provider=provider,request=messages,start=start,elapsed=time.time()-start)
            row['calls'].append(response)
            save()
            check(response,set())
            return response['text']
        try:
            candidate = trial(arm,req,first,row,dispatch)
            domain = job['domain']
            with lock:
                status, projection = grade(job,candidate,observed[domain],oracle[domain][1])
                row.update(candidate=candidate,status=status,projection=projection,finished=time.time())
                audit(row,seen)
                save()
                path.rename(done/(key+'.json'))
                counts['complete'] += 1
                if counts['complete']%20==0 or counts['complete']==1:
                    print(arms,dict(counts),flush=True)
        except Exception as exc:
            row['error'] = str(exc)[:360]
            save()
            with lock:
                counts['failed'] += 1
                print(key,row['error'],flush=True)
                if isinstance(exc,RuntimeError) or (counts['failed']>=6 and not counts['complete']):
                    stop.set()
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
        list(pool.map(execute,queue[:limit]))
    print(dict(counts),flush=True)
    if stop.is_set():
        raise RuntimeError('Provider interrupted, missing observations remain open')
