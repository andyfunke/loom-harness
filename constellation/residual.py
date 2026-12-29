"""LoomGen operation contracts and durable Horus parent accounting."""
from dataclasses import dataclass
import json
import math
import re
import time
from types import SimpleNamespace

from . import polaris
from .package.references.patrons.horus.scripts.legis_host import Run

OPERATIONS = {'loomgen.tool', 'loomgen.argument'}
MAX_OUTPUT = 128
MAX_INPUT = 1024
SECONDS = 30


@dataclass(frozen=True)
class Node:
    kind: str
    term: str
    candidates: tuple

    def __post_init__(self):
        object.__setattr__(self, 'candidates', tuple(self.candidates))
        if self.operation not in OPERATIONS or not self.candidates:
            raise ValueError('No admissible residual')

    @property
    def operation(self):
        return 'loomgen.' + self.kind

    def accepts(self, answer):
        return isinstance(answer, str) and answer.strip() != 'NONE' and answer.strip() in self.candidates

    def reader(self, independent=None, validate=None):
        def read(request, value):
            valid = validate(value) if validate else self.accepts(value)
            # An identifier alone cannot repair a malformed structured draft.
            if valid is None:
                return dict(request, actual=False, reviewable=False)
            if valid and independent:
                return independent(request, value)
            return dict(request, actual=bool(valid))
        return read

    def packet(self):
        # Only identifier selection may cross the boundary. Approval is still
        # required for the exact packet, including identifier-like private data.
        if not all(re.fullmatch(r'[A-Za-z_][A-Za-z0-9._-]{0,63}', word)
                   for word in (self.term, *self.candidates)):
            raise ValueError('Residual requires additional disclosure')
        return [dict(role='user', content=json.dumps(
            dict(task='Select one listed identifier or NONE. Output only the identifier.',
                 meaning=self.term, choices=self.candidates), separators=(',', ':')))]


def price(details, tokens):
    prices = [details.get('usd_per_million_' + k) for k in ('input','output')]
    if not all(type(n) in (int,float) and math.isfinite(n) and n >= 0 for n in prices):
        raise ValueError('Missing reviewer price bound')
    return (prices[0]*tokens + prices[1]*MAX_OUTPUT)/1_000_000


def input_bound(messages):
    # Conservative for byte-based tokenizers with the admitted framing overhead.
    return len(json.dumps(messages, ensure_ascii=False).encode()) + 64


class Allowance:
    """One SQLite transaction per transition. Unknown usage retains its maximum."""
    def __init__(self, db, lock):
        self.db, self.lock = db, lock
        db.execute('CREATE TABLE IF NOT EXISTS inference_budget(parent TEXT PRIMARY KEY, body TEXT)')

    def read(self, parent):
        with self.lock:
            row = self.db.execute('SELECT body FROM inference_budget WHERE parent=?',(parent,)).fetchone()
            return json.loads(row[0]) if row else dict(ledger=[], spend=dict(calls=0,tokens=0))

    def update(self, parent, change):
        with self.lock, self.db:
            self.db.execute('BEGIN IMMEDIATE')
            state = self.read(parent)
            bridge = SimpleNamespace(state=state, lock=self.lock, local=SimpleNamespace(closing=True),
                                     manifest={'allowance':dict(calls=4, tokens=100000)})
            change(bridge)
            self.db.execute('INSERT OR REPLACE INTO inference_budget VALUES(?,?)',
                            (parent,json.dumps(state,allow_nan=False)))

    def reserve(self, parent, ticket, index, tokens, depth, cost):
        def change(host):
            ledger = host.state['ledger']
            if (index not in (0,1) or not 1 <= depth <= 3 or tokens < 1
                    or tokens > (MAX_INPUT if index else 28672)
                    or not math.isfinite(cost) or cost < 0):
                raise ValueError('Outside inference allowance')
            if any(r['ticket']==ticket for r in ledger):
                raise ValueError('Duplicate dispatch')
            if sum(r['index']==index for r in ledger) >= (1 if index else 3):
                raise ValueError('Parent inference allowance spent')
            host.maximum = lambda op: tokens + (MAX_OUTPUT if index else 4096)
            row = Run.reserve(host,'loomgen','infer',dict(ticket=ticket),'dispatch')
            row.update(index=index, depth=depth, maximum_usd=cost, started=time.time())
        self.update(parent,change)

    def settle(self, parent, ticket, usage):
        def change(host):
            row = next(r for r in host.state['ledger'] if r['ticket']==ticket)
            if 'ended' in row:
                raise ValueError('Duplicate settlement')
            row['ended'] = time.time()
            if isinstance(usage,dict):
                Run.settle_usage(host,row,dict(usage=dict(input=usage.get('prompt_tokens'),
                                                         output=usage.get('completion_tokens'))))
        self.update(parent,change)


def resolve(c, messages, ticket, node=None, validate=None):
    """Local generation and bounded review are distinct grants under one occurrence."""
    from . import governer
    pair = c.call('pair')
    op = node.operation if node else 'loomgen.proposal'
    grant = pair.get('routes', {}).get(op, 'local')
    binding = pair.get('binding')
    revision = polaris.digest([ticket, op, messages, binding, node.candidates if node else ()])
    history = []

    def decide(move, reason):
        request = dict(caller=ticket, revision=revision, phase='loomgen', proposed=move,
                       options=[] if move == 'hold' else [move], prior=list(history))
        decision = governer.authorize(request, rule=reason)
        c.event('intelligence', 'continuation', decision)
        c.persist()
        if decision['status'] != 'authorized' or decision['target'] != move:
            raise ValueError(reason)

    def current():
        if c.call('pair').get('binding') != binding:
            raise PermissionError('Grant changed during inference. Reconcile before retrying.')

    results = {}
    for index in ([1] if grant == 'reviewer' else [0, 1]):
        if index and (not node or grant == 'local' or (grant=='adaptive' and results)):
            break
        if index and not binding:
            decide('hold', 'Missing reviewer grant')
        payload = node.packet() if index else messages
        recipient = 'reviewer' if index else 'local'
        attempt = polaris.digest([revision, recipient])
        limits = dict(parent=c.occurrence, ticket=attempt, index=index, binding=binding,
                      revision=revision, depth=1 if not node else 2 if node.kind=='tool' else 3)
        route = dict(messages=payload, ticket=ticket, operation=op, limits=limits, silent=True)
        if index:
            route.update(binding=binding, index=index)
        current()
        decide(recipient, 'Eligible continuation for the current observation')
        try:
            response = c.call('infer', **route)
        except (TimeoutError, ConnectionError):
            current()
            if node and not index and grant in ('adaptive','compare'):
                history.append(dict(recipient=recipient, effect='unavailable'))
                continue
            raise
        current()
        answer = response.get('text')
        req = dict(ticket=ticket, revision=revision, recipient=recipient,
                   operator=op, subject=polaris.digest(answer))
        valid = isinstance(answer,str) and bool(answer.strip()) and response.get('ok') is not False
        receipt = dict(req, actual=valid)
        if valid and node:
            receipt = node.reader(c.app.effect_reader, None if index else validate)(req.copy(), answer)
        check = polaris.examine(req,receipt,dict(expected=True,counterexample=False))
        effect = check['status']
        history.append(dict(recipient=recipient, effect=effect, subject=req['subject']))
        c.event('intelligence','observation',dict(ticket=ticket, attempt=attempt, revision=revision,
                recipient=recipient, effect=effect, elapsed_ms=response.get('elapsed_ms'),
                usage=response.get('usage'), scope='candidate' if node else 'generation'))
        c.persist()
        if isinstance(receipt, dict) and receipt.get('reviewable') is False:
            decide('hold', 'Identifier review cannot repair the draft')
        if effect == 'hold':
            decide('hold','Missing or stale observation')
        if effect == 'corresponds':
            results[index] = answer.strip()
    current()
    if not results and node and node.kind == 'tool':
        decide('decompose','No supported shortlist candidate. Resume local discovery.')
        return ''
    if not results:
        decide('hold','No supported candidate')
    if len(set(results.values())) > 1:
        decide('hold','Conflicting candidates require new evidence')
    decide('rejoin','Return one supported candidate to the original local caller')
    current()
    return next(iter(results.values()))
