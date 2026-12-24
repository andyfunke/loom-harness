'use strict';

const SEQ = /^[1-9][0-9]*$/;
const ID = /\S/;

function seqValue(value) {
  if (typeof value !== 'string' || !SEQ.test(value)) throw new Error('invalid sequence');
  return BigInt(value);
}

function cmpSeq(a, b) {
  const left = seqValue(a);
  const right = seqValue(b);
  return left < right ? -1 : left > right ? 1 : 0;
}

function canonical(value) {
  if (value === null || typeof value !== 'object') return JSON.stringify(value);
  if (Array.isArray(value)) return '[' + value.map(canonical).join(',') + ']';
  return '{' + Object.keys(value).sort().map((k) => JSON.stringify(k) + ':' + canonical(value[k])).join(',') + '}';
}

function present(value) {
  if (value === undefined || value === null) return false;
  if (typeof value === 'string') return ID.test(value);
  if (typeof value === 'number') return Number.isInteger(value) && value >= 1;
  return false;
}

function createBuffer({ lag = 2, idleMs = 100 } = {}) {
  if (!Number.isInteger(lag) || lag < 0) throw new Error('invalid lag');
  if (!Number.isInteger(idleMs) || idleMs < 0) throw new Error('invalid idleMs');
  const bySeq = new Map();
  const byId = new Map();
  let displayed = 0n;
  let lastMs = null;
  let ended = false;
  let finalSeq = null;
  let applied = '0';

  function contiguousHead() {
    let head = 0n;
    while (bySeq.has(String(head + 1n))) head += 1n;
    return head;
  }

  function releaseTo(target) {
    const out = [];
    while (displayed < target) {
      displayed += 1n;
      const event = bySeq.get(String(displayed));
      if (!event) {
        displayed -= 1n;
        break;
      }
      out.push(event);
    }
    applied = String(displayed);
    return out;
  }

  function frontier(nowMs, flush) {
    const head = contiguousHead();
    if (flush || ended) return head;
    const held = head > BigInt(lag) ? head - BigInt(lag) : 0n;
    return displayed > held ? displayed : held;
  }

  function ingest(event, nowMs) {
    if (!event || typeof event !== 'object') throw new Error('invalid event');
    if (typeof event.seq !== 'string') throw new Error('invalid sequence');
    const seq = event.seq;
    seqValue(seq);
    if (typeof event.event_id !== 'string' || !ID.test(event.event_id)) throw new Error('missing identity');
    const body = canonical(event);
    const priorId = byId.get(event.event_id);
    if (priorId) {
      if (priorId.body !== body) throw new Error('conflict');
      return [];
    }
    const priorSeq = bySeq.get(seq);
    if (priorSeq) {
      if (canonical(priorSeq) !== body) throw new Error('conflict');
      return [];
    }
    const stored = Object.freeze({ ...event, seq });
    bySeq.set(seq, stored);
    byId.set(event.event_id, { body, seq });
    lastMs = nowMs;
    return releaseTo(frontier(nowMs, false));
  }

  return {
    push(event, nowMs) {
      return ingest(event, nowMs);
    },
    tick(nowMs) {
      if (lastMs === null) return [];
      if (nowMs - lastMs < idleMs) return [];
      return releaseTo(frontier(nowMs, true));
    },
    end(seq) {
      ended = true;
      if (seq == null || seq === '') finalSeq = String(contiguousHead() || '');
      else {
        finalSeq = String(seq);
        seqValue(finalSeq);
      }
      return releaseTo(contiguousHead());
    },
    missing() {
      const present = [...bySeq.keys()].map(seqValue).sort((a, b) => (a < b ? -1 : a > b ? 1 : 0));
      let limit = 0n;
      if (finalSeq && SEQ.test(finalSeq)) limit = seqValue(finalSeq);
      else if (present.length) limit = present[present.length - 1];
      const gaps = [];
      let expect = 1n;
      for (const n of present) {
        if (n > limit) break;
        if (n > expect) gaps.push([String(expect), String(n - 1n)]);
        if (n >= expect) expect = n + 1n;
      }
      if (limit >= expect) gaps.push([String(expect), String(limit)]);
      return gaps;
    },
    applied() {
      return applied;
    },
  };
}

function strictPair(produced, received) {
  if (!produced || !received || typeof produced !== 'object' || typeof received !== 'object') return false;
  if (produced.kind !== 'route.produced' || received.kind !== 'route.received') return false;
  const fields = ['workspace', 'run', 'epoch', 'occurrence', 'attempt', 'rail_revision', 'route', 'source_revision'];
  for (const field of fields) {
    if (!present(produced[field]) || !present(received[field])) return false;
    if (produced[field] !== received[field]) return false;
  }
  if (!present(produced.event_id) || !present(received.event_id) || produced.event_id === received.event_id) return false;
  if (!present(produced.producer) || !present(received.producer) || produced.producer === received.producer) return false;
  if (!Array.isArray(received.parents) || received.parents.length !== 1 || received.parents[0] !== produced.event_id) return false;
  if (!Number.isInteger(produced.attempt) || produced.attempt < 1) return false;
  if (!Number.isInteger(received.attempt) || received.attempt < 1) return false;
  return true;
}

module.exports = { createBuffer, strictPair, canonical, cmpSeq, seqValue };
