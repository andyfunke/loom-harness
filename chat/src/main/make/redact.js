// Takes secrets out of anything that leaves the run manager: state, events, reports, error text.
// A secret and its second half are both removed, since a log line can cut a key short.
function redact(value, secrets) {
  const list = [];
  for (const s of secrets || []) {
    if (typeof s !== 'string' || !s) continue;
    list.push(s);
    if (s.length >= 8) list.push(s.slice(Math.floor(s.length / 2)));
  }
  list.sort((a, b) => b.length - a.length);
  const clean = (v) => {
    if (typeof v === 'string') return list.reduce((t, s) => t.split(s).join('[key]'), v);
    if (v instanceof Error) return clean(String(v));
    if (Array.isArray(v)) return v.map(clean);
    if (v && typeof v === 'object') return Object.fromEntries(Object.entries(v).map(([k, x]) => [clean(k), clean(x)]));
    return v;
  };
  return clean(value);
}

module.exports = { redact };
