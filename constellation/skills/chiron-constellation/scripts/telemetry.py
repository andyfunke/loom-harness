"""Observe host returns on the existing Horus ticket. Never log payloads."""
from contextvars import ContextVar
import time
import re
import json
import hashlib
from uuid import uuid4

_current = ContextVar("telemetry", default=None)


def usage(raw):
    """Validate aliases together, including nested provider subcounts."""
    if not isinstance(raw, dict):
        return None
    out = {}
    for key, aliases in {
        'input': ('input', 'input_tokens', 'prompt_tokens', 'promptTokenCount'),
        'output': ('output', 'output_tokens', 'completion_tokens'),
        'total': ('total_tokens', 'totalTokenCount', 'total'),
        'cached': ('cached', 'prompt_cache_hit_tokens', 'cachedContentTokenCount',
                   'prompt_tokens_details.cached_tokens', 'input_tokens_details.cached_tokens'),
        'uncached': ('uncached', 'prompt_cache_miss_tokens'),
        'reasoning': ('reasoning', 'completion_tokens_details.reasoning_tokens',
                      'output_tokens_details.reasoning_tokens', 'thoughtsTokenCount'),
        'candidates': ('candidatesTokenCount', 'candidates'),
    }.items():
        for alias in aliases:
            source = raw
            for field in alias.split('.'):
                if not isinstance(source, dict):
                    return None
                if field not in source:
                    break
                source = source[field]
            else:
                if type(source) is not int or source < 0 or out.get(key, source) != source:
                    return None
                out[key] = source
    if 'input' not in out:
        return None
    if 'promptTokenCount' in raw and 'total' in out:
        out.setdefault('output', out['total'] - out['input'])
    if 'output' not in out or out['output'] < 0:
        return None
    if out.setdefault('total', out['input'] + out['output']) != out['input'] + out['output']:
        return None
    if out.get('reasoning', 0) + out.get('candidates', 0) > out['output']:
        return None
    if 'uncached' in out:
        out.setdefault('cached', out['input'] - out['uncached'])
    if 'cached' in out:
        miss = out['input'] - out['cached']
        if not 0 <= miss <= out['input'] or out.setdefault('uncached', miss) != miss:
            return None
    return out


def normalize(reply, envelope=None):
    if not isinstance(reply, dict):
        return reply
    sources = [usage(d['usage']) for d in (reply, envelope or {}) if 'usage' in d]
    if not sources:
        return reply
    counts = {}
    for source in sources:
        if source is None or any(counts.get(k, v) != v for k, v in source.items()):
            return dict(reply, usage=None)
        counts.update(source)
    return dict(reply, usage=counts)


def magnitude(value):
    """Canonical JSON payload size. No source text is stored."""
    try:
        raw = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()
    except (ValueError, TypeError, RecursionError):
        return None
    return dict(bytes=len(raw), characters=len(raw.decode()), lines=len(raw.splitlines()),
                sha256=hashlib.sha256(raw).hexdigest())


def metadata(event):
    result = {}
    for key in ('provider', 'model', 'response_id'):
        value = event.get(key)
        if isinstance(value, str) and re.fullmatch(r'[a-zA-Z0-9._:/-]{1,128}', value):
            result[key] = value
    return result


def inbox_start(frame):
    context = _current.get()
    if context is None:
        return None
    host, span = context
    with host.lock:
        row = dict(start_ns=time.time_ns(), status='open', request=magnitude(frame))
        span.setdefault('inbox', []).append(row)
        host.save()
        return row


def inbox_return(row, answer):
    if row is None:
        return
    host, span = _current.get()
    with host.lock:
        row.update(status='returned', end_ns=time.time_ns(), response=magnitude(answer.get('value')),
                   usage=usage(answer.get('usage')), **metadata(answer))
        host.save()


def settle_inbox(reply, requests):
    if not requests or not isinstance(reply, dict):
        return reply
    meters = [r.get('usage') for r in requests]
    if any(m is None for m in meters):
        return dict(reply, usage=None)
    aggregate = {k: sum(m[k] for m in meters) for k in
                 ('input', 'output', 'cached', 'uncached', 'reasoning') if all(k in m for m in meters)}
    return normalize(reply, dict(usage=aggregate))


def worker_return(returncode):
    """A completed child process is a launch witness, not a model attempt."""
    current = _current.get()
    if current:
        host, span = current
        with host.lock:
            span.setdefault('worker_returns', []).append(dict(
                id=uuid4().hex, end_ns=time.time_ns(), returncode=returncode))


def skill(event):
    """Legacy transport compatibility. A claim cannot attest to its own effect."""
    current = _current.get()
    if current:
        host, span = current
        with host.lock:
            span['unverified_claims'] = span.get('unverified_claims', 0) + 1


def inference(event):
    """Hosts call before each physical send and again on its terminal outcome."""
    current = _current.get()
    if current is None:
        return
    host, span = current
    with host.lock:
        kind = event.get('status') if isinstance(event, dict) else None
        key = event.get('attempt') if isinstance(event, dict) else None
        if type(key) is not int or key < 0:
            span['incomplete'] = True
            return
        attempts = span.setdefault('inference', {})
        item = attempts.get(str(key))
        if kind == 'started' and item is None:
            attempts[str(key)] = dict(status=kind, start_ns=time.time_ns(), **metadata(event))
        elif (kind in ('returned', 'failed', 'limited', 'cancelled', 'timeout')
              and item and item['status'] == 'started'):
            item.update(status=kind, end_ns=time.time_ns(), usage=usage(event.get('usage')), **metadata(event))
        else:
            span['incomplete'] = True
        host.save()


def observe(host, frame, invoke):
    """One binding call can contain zero, one or many provider attempts."""
    span = dict(id=uuid4().hex, start_ns=time.time_ns(), status='started')
    for k in ('run', 'address', 'attempt', 'revision', 'scope', 'tool'):
        if isinstance(frame.get(k), (str, int)):
            span[k] = frame[k]
    with host.lock:
        row = next((r for r in reversed(host.state['ledger'])
                    if r['ticket'] == frame['ticket'] and r['phase'] == frame['phase']), None)
        if row is not None:
            span['actor'] = row.get('actor')
            row.setdefault('observations', []).append(span)
            host.save()
    activity = frame.get('activity')
    if callable(activity):
        def hear(kind='token'):
            with host.lock:
                now = time.time_ns()
                span.setdefault('first_activity_ns', now)
                span['last_activity_ns'] = now
                if kind == 'token':
                    span.setdefault('first_token_activity_ns', now)
            return activity(kind)
        frame['activity'] = hear
    token = _current.set((host, span))
    start = time.monotonic_ns()
    result = None
    try:
        result = settle_inbox(invoke(), span.get('inbox'))
        result = normalize(result)
        return result
    finally:
        _current.reset(token)
        with host.lock:
            span.update(end_ns=time.time_ns(), duration_ns=time.monotonic_ns() - start,
                        status='returned' if isinstance(result, dict) else 'no_reply',
                        usage=usage(result.get('usage')) if isinstance(result, dict) else None)
            host.save()
