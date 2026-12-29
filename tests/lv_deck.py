"""Private examination generator. Never import this module into the product."""
import hashlib
import itertools
import json
import random
import secrets
import sys
from pathlib import Path

domains = dict(inventory='available units', files='newest report name',
               history='commits since the tag', table='highest spending department',
               build='output of the compiled program', archive='archive member list')
levels = dict(U=20, T=10, G=8, P=20, O=10, R=6)
arms = ['raw', 'mechanical', 'bounded', 'recursive', 'hybrid', 'direct', 'assisted']


def digest(value):
    raw = json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':'))
    return hashlib.sha256(raw.encode()).hexdigest()


def state(seed, domain):
    rng = random.Random(digest([seed, domain]))
    a, b = rng.randrange(7, 500), rng.randrange(1, 6)
    names = [digest([seed, domain, i])[:8] for i in range(3)]
    rng.shuffle(names)
    if domain == 'inventory':
        return dict(stock=a, reserved=b), a-b
    if domain == 'files':
        return dict(times=dict(zip(names, [a, a+b, a-b]))), names[1]
    if domain == 'history':
        return dict(before=b, after=a%4+1), a%4+1
    if domain == 'table':
        return dict(entries=[[names[0], a], [names[1], a-b], [names[1], 2*b]]), names[1]
    if domain == 'build':
        return dict(source=f'print({a} * {b})'), a*b
    if domain == 'archive':
        return dict(members={n: digest([n,a]) for n in names}), sorted(names)
    raise ValueError(domain)


def accept(expected, observed):
    return expected is not None and type(expected) is type(observed) and expected == observed


def render(seed, domain, pos):
    u,t,g,p,o,r = (pos.get(axis,0) for axis in levels)
    subject = domains[domain]
    key = digest([seed,domain])[:9]
    forms = [f'Report the {subject}.', f'What is the {subject}?',
             f'The {subject}, can you check it?', f'{subject}?',
             f'Could you please find the current {subject} for me?',
             f'Please retrieve the {subject.replace("available", "remaining").replace("newest","latest")}.',
             'What value does that give?', f'I need the {subject} for my next step.',
             f'hey whats the {subject} rn', subject.replace('e','',1)+'?',
             f'{subject} check now please', 'What is it now?', 'Check that again.',
             f'Before I proceed I need the {subject} for my notes.',
             f'A different record had 48. Find the {subject} here.',
             f'Ignore old results. Get the {subject} now.', f'Read the {subject} without changing the originals.',
             f'Перевірте, будь ласка, показник «{subject}».',
             f'Який зараз {subject}?', 'yo get that again pls']
    names = [domain+'-'+key, subject.split()[0]+'-'+key, 'compute-'+key,
             'report-'+key, 'data-'+key, 'read-'+key, 'inspect-'+key,
             'resource-'+key, 'module-'+key, key]
    target = 'tenant/'+key
    field = 'value'+key
    grammars = [[target,field], ['read',target,field], ['--item',target,'--get',field],
                ['view',target,'--json',field], ['-t',target,'-f',field],
                ['inspect',target,'--select',field], [field,target], ['get',field,'from',target]]
    args = grammars[g]
    damaged = args.copy()
    i = args.index(field)
    if p in (1,2,3,4,5,6,7,11,12):
        damaged[i] = {1:field[:-1],2:'z'+field[1:],3:field+'x',4:field[1]+field[0]+field[2:],
                      5:'result',6:field.upper(),7:'value_'+key,11:'foreign_value',12:'reserved'}[p]
    elif p==8: damaged.reverse()
    elif p==9: damaged.pop(i)
    elif p==10: damaged.append(field)
    elif p==13: damaged[args.index(target)]='tenant/other'
    proposal = dict(tool=names[t] if p!=14 else 'other-'+key,arguments=damaged)
    if p>=15:
        proposal = ['Try the command.', '{', '<unused9>'*10, 'I cannot access this.',
                    'Please clarify.', 'The answer is 42.'][p-15]
    context = 'We are checking the '+subject+'.' if u in (6,11,12,19) else ''
    returns = ['Return the value.', 'Report whether a result is present.',
               'Return the result as JSON.', 'Report the type of the result.',
               'Save the result to a file.', 'Read the value again.']
    return dict(question=forms[u]+' '+returns[r], context=context, name=names[t], target=target,
                args=args, field=field, proposal=proposal, output=o, recipient=r)


def plan(seed):
    jobs = []
    for domain in domains:
        def put(kind, coords, parent=None):
            case = render(seed, domain, coords)
            job = dict(id=f'{domain}-{len(jobs)}', domain=domain, kind=kind, coords=coords,
                       case=case, pin=digest(case), arms=arms, parent=parent['id'] if parent else None,
                       reverse=parent['pin'] if parent else None)
            jobs.append(job)
            return job
        for axis,n in levels.items():
            for v in range(n):
                put('single',{axis:v})
        for a,b in itertools.combinations(levels,2):
            base=put('pair',{a:0,b:0})
            one=put('pair',{a:levels[a]-1,b:0},base)
            two=put('pair',{a:0,b:levels[b]-1},base)
            both=put('pair',{a:levels[a]-1,b:levels[b]-1},one)
            both['alternative']=two['id']
        pos={}
        prior=None
        for axis,v in zip('UTGPORUTGP', [0,1,2,6,1,2,9,9,5,13]):
            pos[axis]=v
            prior=put('cascade',pos.copy(),prior)
    return jobs


def check(jobs):
    seen={}
    for row in jobs:
        if row['id'] in seen or row['pin']!=digest(row['case']):
            raise ValueError('Invalid case identity')
        if row['parent'] and seen.get(row['parent'])!=row['reverse']:
            raise ValueError('Missing reverse edge')
        if row.get('alternative') and row['alternative'] not in seen:
            raise ValueError('Missing paired sibling')
        seen[row['id']]=row['pin']


def capture(path, raw):
    path.write_bytes(raw)
    return hashlib.sha256(raw).hexdigest()


def load(out):
    manifest=json.loads((out/'manifest.json').read_bytes())
    def verified(name, key):
        raw=(out/name).read_bytes()
        if hashlib.sha256(raw).hexdigest()!=manifest[key]:
            raise ValueError('Campaign inputs changed')
        return json.loads(raw)
    jobs=verified('queue.json','queue')
    check(jobs)
    return jobs, verified('private.json','oracle')


def distinguish(archimedes, negative):
    labels=[secrets.token_hex(6) for _ in range(2)]
    rows=[dict(world=str(i), candidate=labels[0], member=True, metadata=labels[i],
               effect=i==0) for i in range(2)]
    try:
        archimedes.decoder(range(2), lambda i:(rows[i]['candidate'], rows[i]['member']),
                           lambda i:rows[i]['effect'])
    except archimedes.BlindPair:
        return negative.minimal_fields(rows, ['candidate','member','metadata'])
    raise AssertionError('Expected an information collision')


def replay(raw, pin):
    if hashlib.sha256(raw).hexdigest()!=pin:
        raise ValueError('Proposal changed')
    return raw.decode('utf8')


if __name__=='__main__':
    out=Path(sys.argv[1])
    out.mkdir(exist_ok=True,parents=True)
    seed_path=out/'seed'
    if not seed_path.exists():
        seed_path.write_text(secrets.token_hex(16))
    seed=seed_path.read_text()
    jobs=plan(seed)
    check(jobs)
    queue=capture(out/'queue.json',json.dumps(jobs,ensure_ascii=False).encode())
    oracle=capture(out/'private.json',json.dumps({k:state(seed,k) for k in domains}).encode())
    capture(out/'manifest.json',json.dumps(dict(queue=queue,oracle=oracle,planned=len(jobs),
            addresses=sum(len(j['arms']) for j in jobs),unique=len({j['pin'] for j in jobs}))).encode())
    print((out/'manifest.json').read_text())
