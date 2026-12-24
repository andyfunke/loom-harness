'use strict';

const crypto = require('crypto');
const { canonical } = require('./contract');

const SCHEMA = 'throughway.recording/v1';
const MAX_BYTES = 16 * 1024 * 1024;
const MAX_EVENTS = 50000;
const MAX_DEPTH = 32;

const DENY = /^(prompt|reply|text|content|html|script|key|secret|token|authorization|password|endpoint|baseUrl|abs|absolute|env|environ)$/i;

function depthOf(value, depth = 1) {
  if (depth > MAX_DEPTH) return depth;
  if (!value || typeof value !== 'object') return depth;
  let max = depth;
  for (const item of Array.isArray(value) ? value : Object.values(value)) max = Math.max(max, depthOf(item, depth + 1));
  return max;
}

function scrub(value) {
  if (Array.isArray(value)) return value.map(scrub);
  if (!value || typeof value !== 'object') {
    if (typeof value === 'string' && (/^[A-Za-z]:[\\/]/.test(value) || value.startsWith('/tmp/') || value.startsWith('/home/') || value.includes('sk-'))) return undefined;
    return value;
  }
  const out = {};
  for (const [k, v] of Object.entries(value)) {
    if (DENY.test(k)) continue;
    const next = scrub(v);
    if (next !== undefined) out[k] = next;
  }
  return out;
}

function digestOf(payload) {
  const { digest, ...rest } = payload;
  return crypto.createHash('sha256').update(canonical(rest)).digest('hex');
}

function exportRecording({ manifest, checkpoint, state, events, files, bindings, gaps, view }) {
  const payload = scrub({
    schema: SCHEMA,
    manifest,
    checkpoint,
    state: state && state.status === 'running' ? { ...state, partial: true } : state,
    events,
    files,
    bindings,
    gaps,
    view: view || { universe: 'artifact' },
  });
  if ((payload.events || []).length > MAX_EVENTS) throw new Error('too many events');
  if (depthOf(payload) > MAX_DEPTH) throw new Error('nesting too deep');
  payload.digest = digestOf(payload);
  const text = canonical(payload);
  if (Buffer.byteLength(text) > MAX_BYTES) throw new Error('recording too large');
  return text;
}

function importRecording(text) {
  if (typeof text !== 'string') throw new Error('malformed recording');
  if (Buffer.byteLength(text) > MAX_BYTES) throw new Error('oversize recording');
  let payload;
  try { payload = JSON.parse(text); } catch { throw new Error('malformed recording'); }
  if (!payload || payload.schema !== SCHEMA) throw new Error('unsupported recording');
  if (depthOf(payload) > MAX_DEPTH) throw new Error('nesting too deep');
  if ((payload.events || []).length > MAX_EVENTS) throw new Error('too many events');
  if (payload.digest !== digestOf(payload)) throw new Error('invalid digest');
  const ids = new Set();
  const seqs = new Set();
  for (const event of payload.events || []) {
    if (!event || typeof event.event_id !== 'string' || typeof event.seq !== 'string') throw new Error('malformed event');
    if (ids.has(event.event_id) || seqs.has(event.seq)) throw new Error('conflicting IDs');
    ids.add(event.event_id);
    seqs.add(event.seq);
    if (event.path) {
      const p = String(event.path);
      if (p.startsWith('/') || p.includes('..') || p.includes('\\') || /^[A-Za-z]:/.test(p)) throw new Error('unsafe path');
    }
  }
  for (const file of payload.files || []) {
    if (file.path && (String(file.path).includes('..') || String(file.path).startsWith('/'))) throw new Error('unsafe path');
    if (file.invocation && !(payload.events || []).some((e) => e.invocation === file.invocation || e.event_id === file.invocation)) {
      if (!(payload.bindings || []).some((b) => b.invocation === file.invocation)) throw new Error('impossible reference');
    }
  }
  return payload;
}

module.exports = { exportRecording, importRecording, digestOf, SCHEMA, MAX_BYTES };
