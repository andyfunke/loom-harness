"""Workshop return contracts and finite discrimination. Horus owns every step."""
import hashlib
import itertools
import json
from pathlib import Path
from types import SimpleNamespace

DAEDALUS = 'daedalus.construct'
ARCH = 'archimedes.distinguish'
JANUS = 'janus.compare'
HECATE = 'hecate.sentences'
RULES = 'megistus.rules'
CASES = 'megistus.cases'
FIELDS = {
    DAEDALUS: ('available', 'required', 'recipient', 'path', 'challenge'),
    JANUS: ('shared', 'rivals', 'witness', 'decision'),
    HECATE: ('sentences', 'preserve', 'residual'),
    RULES: ('rules',),
    CASES: ('cases',),
}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def utility(package, modules, name, key):
    item = modules[name]['files'][key]
    path = Path(package)/item['path']
    data = path.read_bytes()
    require(hashlib.sha256(data).hexdigest() == item['sha256'], 'changed ' + key)
    ns = dict(__file__=str(path), __name__='registered_' + name)
    exec(compile(data, str(path), 'exec'), ns)
    return SimpleNamespace(**ns)


def distinguish(arch, comparison):
    """Each row is one probe. Only observed rows filter the supplied rivals."""
    require(isinstance(comparison, dict), 'comparison must be a matrix')
    models, rows = comparison.get('models'), comparison.get('probes')
    require(isinstance(models, list) and 2 <= len(models) <= 32
            and all(isinstance(m, str) and m.strip() for m in models)
            and len(set(models)) == len(models), 'need 2..32 distinct model ids')
    require(isinstance(rows, dict) and 1 <= len(rows) <= 16, 'need 1..16 probes per exact search')
    def token(x):
        return json.dumps(x, sort_keys=True, allow_nan=False, separators=(',', ':'))
    for key, row in rows.items():
        require(key.strip() and isinstance(row, dict) and isinstance(row.get('predict'), dict)
                and set(row['predict']) == set(models), 'incomplete prediction matrix')
    def value(m, p):
        return token(rows[p]['predict'][m])
    def fits(m):
        return all(value(m, p) == token(row['observed']) for p, row in rows.items() if 'observed' in row)
    def vector(m):
        return tuple(value(m, p) for p in sorted(rows))
    state, groups = arch.fit(models, fits, vector)
    alive = [m for m in models if fits(m)]
    result = dict(state=state, groups=[list(g) for g in groups], survivors=alive,
                  eliminated=[m for m in models if m not in alive], minimum=[], blind_pairs=[])
    if not alive:
        return result, JANUS, 'No model fits. Revisit the predictions, evidence and alternatives.'
    pairs = set(itertools.combinations(alive, 2))
    covers = {p: {pair for pair in pairs if value(pair[0], p) != value(pair[1], p)}
              for p in sorted(rows)}
    missing = pairs.difference(*covers.values())
    result.update(pair_count=len(pairs), blind_pairs=[list(p) for p in sorted(missing)])
    if missing:
        try:
            arch.decoder(alive, vector, lambda m: m)
        except arch.BlindPair as exc:
            result['collision'] = [exc.left, exc.right]
        return result, DAEDALUS, 'Available probes collapse required rivals. Check existing observations before redesign.'
    chosen = arch.minimum_suite(pairs, covers)
    arch.decoder(alive, lambda m: tuple(value(m, p) for p in chosen), lambda m: m)
    result['minimum'] = list(chosen)
    return result, JANUS, 'Review surviving IDs and witnesses. A planned distinction supplies no observation.'


def validate(code, value, nxt, previous):
    require(isinstance(value, dict), 'SpecGen needs a structured return')
    if nxt == 'ask':
        require(value.get('question') and 'comparison' not in value, 'ask one material owner question')
        return
    for field in FIELDS[code]:
        require(value.get(field), 'missing ' + field)
    if code == JANUS:
        require(isinstance(value['rivals'], list) and len(value['rivals']) >= 2, 'supply rivals')
    if code == DAEDALUS:
        require(nxt in (JANUS, ARCH), 'challenge the alteration')
    if code == RULES:
        require(isinstance(value['rules'], dict) and all(value['rules'].values()), 'rules must map ids to obligations')
        require(nxt == CASES, 'lower rules to examples')
    if code == CASES:
        require(previous and previous[-1]['operator'] == RULES, 'cases require current rules')
        cases = value['cases']
        require(isinstance(cases, dict) and cases.keys() == previous[-1]['value']['rules'].keys()
                and all(isinstance(c, list) and len(c) == 3 and all(c) for c in cases.values()),
                'one positive, adverse and invariant triple per rule')
        require(nxt in (JANUS, ARCH), 'challenge the lowered examples')
    if nxt == CASES:
        require(code == RULES, 'cases must follow rules')
    require(('comparison' in value) == (nxt == ARCH), 'finite comparison must route to Archimedes')
    if nxt == 'draft':
        require(not previous or previous[-1]['operator'] != ARCH or previous[-1]['value']['survivors'],
                'revisit a comparison with no surviving model before drafting')
        require(code == JANUS and isinstance(value.get('draft'), str) and value['draft'].strip() and value.get('residuals') == [],
                'only final Janus with a draft and explicit empty residuals may close')
        # Demand fresh lowering after the most recent change to the obligations.
        latest = next((r['operator'] for r in reversed(previous)
                       if r['operator'] in (CASES, HECATE, DAEDALUS)), None)
        require(latest == CASES, 'lower changed obligations before closing')
        require(any(r['operator'] == HECATE for r in previous), 'enumerate obligations first')
        require(isinstance(value.get('coverage'), dict) and 'ROOT' in value['coverage'], 'map features and ROOT to current rules')
        live = {}
        for r in previous:
            if r['operator'] == RULES:
                live.update(r['value']['rules'])
        require(all(isinstance(ids, list) and ids for ids in value['coverage'].values())
                and all(key in value['draft'] for key in live)
                and {i for ids in value['coverage'].values() for i in ids} == set(live),
                'coverage must account for all lowered rule ids')
