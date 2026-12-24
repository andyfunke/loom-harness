"""Run a JSONL file through a copy of the Atlas adapter and count every reason. usage: replay.py ATLAS_COPY EVENTS.jsonl"""
import collections, json, sys
sys.path.append(sys.argv[1])
import adapter
lines = open(sys.argv[2]).read().splitlines()
ok, first, every, ready = [], collections.Counter(), collections.Counter(), set()
for line in lines:
    e = json.loads(line)
    try:
        adapter.check(e); ok.append(e); ready.add(e['route'])
    except ValueError as x:
        first[str(x)] += 1
    for err in adapter.CHECK.iter_errors(e):
        every[f'{err.json_path} {err.validator}' + (f' ({err.message})' if err.validator == 'required' else '')] += 1
snap = adapter.snapshot(lines)
print(json.dumps(dict(events=len(lines), accepted=len(ok), rejected=len(lines) - len(ok), snapshot_records=len(snap.get('records', [])),
      snapshot_issues=len(snap.get('issues', [])), accepted_routes=sorted(ready), first_reason=dict(first), all_schema_reasons=dict(every)), indent=1))
