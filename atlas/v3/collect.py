"""Read one local Chiron workspace into a portable evidence snapshot. Python 3.10+."""
import hashlib, re
import argparse, datetime, json, os, sqlite3, tempfile, time
from pathlib import Path
from contextlib import closing
from matrix_reader import MatrixReader

ROOT = Path(__file__).resolve().parent
KINDS = 'inference heal operator observation artifact resource error metatelemetry decision'.split()
TABLES = 'context placements current_placements attempts expected reads conflicts qualifications outbox'.split()
TAGS = dict(expected='canary.expected', reads='canary.actual', placements='canary.expected')

def reject(x):
    raise ValueError('invalid number '+x)

def parse(raw):
    return json.loads(raw, parse_constant=reject)

def collect(root):
    root = Path(root).resolve()
    rail = parse((ROOT/'rail.json').read_bytes())
    nodes = {n['id'] for n in rail['nodes']}
    rows, issues, sources = [], [], {}
    def issue(source, loc, message):
        issues.append(dict(source=source, location=str(loc), message=str(message)))
    def add(source, loc, kind, data, run=None, node=None):
        if not isinstance(data, dict) or not data:
            raise ValueError('expected nonempty object')
        if not isinstance(kind,str) or not kind.strip():
            raise ValueError('missing kind')
        body = data.get('data') if isinstance(data.get('data'),dict) else data
        candidate = node or body.get('node_id') or body.get('node') or body.get('operator')
        if not isinstance(candidate,str) or candidate not in nodes:
            candidate = None
        row = dict(source=source,location=str(loc),kind=kind,run=run or data.get('run_id') or data.get('run'),
                   node=candidate,phase=data.get('phase'),status=body.get('disposition') or body.get('status'),
                   observed_at=data.get('observed_at'),record=data)
        json.dumps(row, allow_nan=False)
        if (source in ('ledger','journal') and kind in rail['events']):
            event={**data,**body}
            absent=[k for k in rail['record_envelope']['required'] if event.get(k) is None]
            if absent: issue(source,loc,'missing rail fields: '+', '.join(absent))
            if event.get('status') not in rail['record_envelope']['statuses']: issue(source,loc,'invalid status')
            if event.get('node_id') not in nodes: issue(source,loc,'unknown node')
        rows.append(row)
    def attempt(src, loc, fn):
        try:
            fn()
        except (ValueError,TypeError,KeyError,AttributeError,IndexError,sqlite3.Error,OSError) as exc:
            issue(src,loc,exc)
    def database(src,path,canary):
        with closing(sqlite3.connect(path.as_uri()+'?mode=ro',uri=True)) as db:
            db.row_factory=sqlite3.Row
            db.execute('PRAGMA trusted_schema=OFF')
            db.execute('BEGIN')
            run = parse(db.execute('SELECT payload FROM context WHERE id=1').fetchone()[0])['run_id'] if canary else None
            tables=TABLES if canary else ['session','events','conflicts','relations']
            actual={x[0] for x in db.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")}
            for name in actual-set(tables):
                issue(src,name,'unrecognized table')
            for name in tables:
                if name not in actual:
                    issue(src,name,'missing table')
                    continue
                for rec in db.execute(f'SELECT rowid AS pos,* FROM "{name}"'):
                    loc=name+'/'+str(rec['pos'])
                    def ingest():
                        data=dict(rec)
                        data.pop('raw',None)
                        for key in ('payload','manifest'):
                            if key in data:
                                data[key]=parse(data[key])
                        payload=data.get('payload',{})
                        if not isinstance(payload,dict):
                            raise ValueError('malformed payload')
                        if name=='events':
                            for key in ('kind','phase','run_id'):
                                if data[key]!=payload[key]:
                                    raise ValueError('event column mismatch '+key)
                            if not isinstance(payload['data'],dict) or not payload['occurrence']:
                                raise ValueError('invalid ledger envelope')
                            add(src,loc,data['kind'],dict(payload,ledger={k:v for k,v in data.items() if k!='payload'}))
                        else:
                            add(src,loc,('canary.' if canary else 'ledger.')+name,data,run,TAGS.get(name))
                        if name=='conflicts' or (name=='outbox' and not data['delivered']):
                            issue(src,loc,'conflict' if name=='conflicts' else 'undelivered Canary record')
                    attempt(src,loc,ingest)
            # Prefer the published matrix, which may include external worker state.
            if canary and not (root/'report-canary-matrix.json').is_file():
                for i,entry in enumerate(MatrixReader(db).matrix()):
                    add(src,'derived/'+str(i),'canary.matrix',entry,run,'canary.settle')
    def ast_node(step,ref):
        if not isinstance(ref,str) or not re.fullmatch(r'[^@]+@[0-9a-f]{64}',ref):
            raise ValueError('invalid AST reference')
        rev=ref.split('@')[1]
        path=root/'ast'/'objects'/rev
        if not path.resolve().is_relative_to(root): raise ValueError('external AST path')
        raw=path.read_bytes().decode('utf-8')
        canonical=json.dumps({'text':raw},ensure_ascii=False,separators=(',',':')).encode()
        if hashlib.sha256(canonical).hexdigest()!=rev: raise ValueError('AST revision mismatch')
        obj=parse(raw)
        if obj.get('sg')!='node' or obj.get('step')!=step or not isinstance(obj.get('op'),str):
            raise ValueError('AST step mismatch')
        for field in ('in','out','from'):
            if not isinstance(obj.get(field),list): raise ValueError('invalid AST '+field)
        add('host',step,'ast.node',dict(obj,ref=ref),node=obj['op'])
    def load(src,path):
        if src in ('ledger','canary'):
            database(src,path,src=='canary')
        elif src in ('journal','diagnostics'):
            for i,line in enumerate(path.read_bytes().splitlines(),1):
                def ingest():
                    obj=parse(line)
                    kind=obj.get('kind') or obj.get('event') or obj.get('type')
                    add(src,i,kind or ('compiler.diagnostic' if src=='diagnostics' else None),obj)
                attempt(src,i,ingest)
        else:
            obj=parse(path.read_bytes())
            if src=='host':
                if not isinstance(obj.get('ledger'),list) or not isinstance(obj.get('identity'),dict):
                    raise ValueError('invalid CanaryBox')
                for name,block in obj.items():
                    items=enumerate(block) if isinstance(block,list) else block.items() if isinstance(block,dict) else [('value',block)]
                    for key,val in items:
                        loc=f'{name}/{key}'
                        def ingest():
                            if name=='ast':
                                ast_node(key,val)
                            elif name=='history':
                                run,address,ticket,action,evidence=val
                                add(src,loc,'host.history',dict(run=run,address=address,ticket=ticket,action=action,evidence=evidence),node=address)
                            elif name=='ledger':
                                for k in ['ticket','phase','actor','operator','usage']: val[k]
                                add(src,loc,'host.ledger',val)
                            else:
                                add(src,loc,'host.'+name,dict(key=key,value=val))
                        attempt(src,loc,ingest)
            elif src=='matrix':
                items=obj.get('rows') if isinstance(obj,dict) else obj
                if not isinstance(items,list): raise ValueError('missing matrix rows')
                for i,row in enumerate(items):
                    def ingest():
                        if not row.get('disposition'): raise ValueError('missing disposition')
                        add(src,i,'canary.matrix',row,obj.get('run_id') if isinstance(obj,dict) else None,'canary.settle')
                    attempt(src,i,ingest)
            else:
                add(src,path.name,'report',obj)
    paths={'host':['CanaryBox.json'],'ledger':['.chiron/ledgers.sqlite'],
           'canary':['canary.sqlite','canary/canary.sqlite','.chiron/canary/canary.sqlite'],
           'journal':['events.jsonl'],'diagnostics':['diagnostics.jsonl'],'matrix':['report-canary-matrix.json'],
           'reports':[str(p.relative_to(root)) for p in sorted((root/'.chiron/reports').glob('*.json'))]}
    for src,names in paths.items():
        found=[name for name in names if (root/name).is_file()]
        start,errors=len(rows),len(issues)
        for name in found:
            if not (root/name).resolve().is_relative_to(root):
                issue(src,name,'path outside session')
                continue
            offset=len(rows)
            attempt(src,name,lambda:load(src,root/name))
            for row in rows[offset:]: row['path']=name
        count=len(rows)-start
        sources[src]=dict(paths=found,records=count,state='missing' if not found else 'attention' if len(issues)>errors else 'read' if count else 'empty')
    def missing(expected,seen):
        return sorted(set(expected)-set(seen))
    measurements={}
    for row in rows:
        if row['kind']=='inference' and row['source']=='ledger':
            body=row['record']['data']
            usage=body.get('usage') or {}
            if not isinstance(usage,dict):
                issue('ledger',row['location'],'invalid usage')
                usage={}
            for name in ('input_tokens','output_tokens','cached_input_tokens','reasoning_output_tokens','provider_calls','elapsed_ns','first_token_ns','last_token_ns','reported_turns'):
                count=measurements.setdefault(name,{'known':0,'unknown':0,'invalid':0})
                value=usage.get(name) if name.endswith('_tokens') or name=='provider_calls' else body.get(name)
                key='unknown' if value is None else 'known' if type(value) is int and value>=0 else 'invalid'
                if key=='invalid': issue('ledger',row['location'],'invalid '+name)
                count[key]+=1
    if any(i['source']=='ledger' for i in issues): sources['ledger']['state']='attention'
    return dict(measurements=measurements,schema='chiron.atlas.snapshot/v1',captured_at=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                sources=sources,issues=issues,records=rows,
                unseen_events=missing(rail['events'],[x['kind'] for x in rows if x['source'] in ('ledger','journal')]),
                unseen_ledger_kinds=missing(KINDS,[x['kind'] for x in rows if x['source']=='ledger']),
                unmapped_nodes=missing(nodes,[x['node'] for x in rows]))
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('session',type=Path)
    p.add_argument('--output',type=Path,default=Path('atlas-snapshot.json'))
    p.add_argument('--watch',type=float,metavar='SECONDS')
    args=p.parse_args()
    if not args.session.is_dir(): p.error('missing session directory')
    if args.watch is not None and not args.watch>=1: p.error('minimum interval is 1 second')
    if args.output.resolve().is_relative_to(args.session.resolve()): p.error('save outside the session')
    while True:
        snapshot=collect(args.session)
        with tempfile.NamedTemporaryFile(dir=args.output.parent,mode='w',delete=False) as f:
            json.dump(snapshot,f,allow_nan=False)
        os.replace(f.name,args.output)
        print(len(snapshot['records']),'rows',len(snapshot['issues']),'issues',flush=True)
        if not args.watch: break
        time.sleep(args.watch)
