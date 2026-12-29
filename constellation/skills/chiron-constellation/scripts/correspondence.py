"""Mechanical projections over Supergit file transitions and Horus clocks."""
from collections import Counter
from difflib import SequenceMatcher
import hashlib
import math
import re


def timing(rows):
    points = Counter()
    seconds = []
    for row in rows:
        start, end = row.get('start'), row.get('end')
        if not all(type(n) in (int, float) and math.isfinite(n) for n in (start, end)) or end < start:
            continue
        points[start] += 1
        points[end] -= 1
        seconds.append(end-start)
    union = active = peak = 0
    last = None
    for t, change in sorted(points.items()):
        if active:
            union += t-last
        active += change
        peak = max(peak, active)
        last = t
    return dict(timed=len(seconds), excluded=len(rows)-len(seconds),
                union_s=round(union, 6) if seconds else None,
                summed_s=round(sum(seconds), 6) if seconds else None, peak=peak if seconds else None)


def delta(before, after):
    if before is None or after is None:
        return None
    try:
        a, b = (data.decode('utf8').splitlines(keepends=True) for data in (before, after))
    except UnicodeDecodeError:
        return None
    if len(a)*len(b) > 4_000_000:
        return None
    spans = [dict(old=i, new=j, count=n) for i, j, n in
             SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks() if n]
    kept = sum(s['count'] for s in spans)
    chars = sum(sum(map(len, a[s['old']:s['old']+s['count']])) for s in spans)
    return dict(unchanged_lines=kept, removed_lines=len(a)-kept, added_lines=len(b)-kept,
                unchanged_characters=chars, spans=spans)


def material(nodes, keys, fetch, delivery, magnitude, totals):
    versions, changes, unique = {}, [], {}
    shipped = {f['sha256'] for f in delivery}

    def resolve(ref):
        key, _, sha = ref.partition('@')
        if key not in keys or not re.fullmatch('[0-9a-f]{64}', sha):
            return None
        data = fetch(sha)
        if data is None or hashlib.sha256(data).hexdigest() != sha:
            versions[ref] = dict(resolved=False)
            return None
        size = magnitude(data)
        versions[ref] = dict(resolved=True, delivery_digest_match=sha in shipped, **size)
        unique[sha] = size
        return data

    for n in nodes:
        old = {}
        for ref in n['inputs']:
            key = ref.partition('@')[0]
            if key in keys:
                old.setdefault(key, set()).add(ref)
                resolve(ref)
        for ref in n['outputs']:
            key = ref.partition('@')[0]
            if key not in keys:
                continue
            values = old.get(key, set())
            prior = next(iter(values)) if len(values) == 1 else None
            current = resolve(ref)
            changes.append(dict(step=n['step'], operator=n['operator'], before=prior, after=ref,
                                ambiguous=len(values)>1, same_revision=prior == ref,
                                comparison=delta(resolve(prior), current) if prior and prior != ref else None))
    return dict(versions=versions, transitions=changes, unique_content=totals(unique.values()),
                unresolved=sum(not r['resolved'] for r in versions.values()))
