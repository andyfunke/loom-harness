"""Operator-mediated review of synthetic residuals. No external API calls.
The reviewer sees only the emitted messages. The transport replays a human/host
submission, and times only the replay. A local provider may run on loopback.
"""
import json
import io
import sys
import os
import random
import uuid
import threading
from pathlib import Path
from unittest.mock import patch

if __name__=='__main__':
    sys.path.insert(0,str(Path(sys.argv[2]).resolve()))
from constellation import loomgen, residual
from constellation.application import Conversation
from loom import Channel


def exercise(folder, node, reply, local='?', live=False, deny=False, revoke=False, semantic=None):
    import http.client
    real=http.client.HTTPConnection
    channel=Channel(folder)
    host=channel.host
    host.ctx.id=uuid.uuid4().hex
    host.ctx.stop=threading.Event()
    host.ctx.stream=False
    ticket=host.ctx.id
    endpoint='https://review.invalid/v1'
    host.settings(dict(endpoint=endpoint,model='replay',remote=True,
                       capabilities=dict(usd_per_million_input=0,usd_per_million_output=0)))
    host.settings(dict(endpoint='http://127.0.0.1:1234/v1',model='loom-lc',
                       check_with=endpoint,routes={node.operation:'adaptive'}))
    sends=[]
    approvals=[]
    def approve(packet):
        approvals.append(packet)
        return not deny and packet['messages']==node.packet() and packet['maximum_usd']==0
    host.approve_residual=approve

    class Transport:
        def __init__(self,hostname,*args,**kw):
            self.remote=hostname=='review.invalid'
        def request(self,method,path,body,headers):
            self.body=json.loads(body)
            sends.append(self.body)
            if self.remote:
                assert self.body['messages']==node.packet() and self.body['max_tokens']==128
                if revoke:
                    host.revoke(endpoint)
        def getresponse(self):
            value=reply if self.remote else local
            r=io.BytesIO(json.dumps(dict(choices=[dict(message=dict(content=value))])).encode())
            r.status=200
            r.getheader=lambda key,default=None:default
            return r
        def close(self):pass

    channel.app.effect_reader=semantic
    c=Conversation(channel.app,'trial')
    c.occurrence=ticket
    status='candidate'
    try:
        with patch('http.client.HTTPConnection',real if live else Transport),patch('http.client.HTTPSConnection',Transport):
            try:
                answer=loomgen.select(c,node.term,list(node.candidates))
            except (ValueError,PermissionError,RuntimeError,TimeoutError) as e:
                status=str(e)
                answer=None
        return dict(answer=answer,status=status,approved=len(approvals),sends=sends,
                    ledger=host.allowance.read(ticket),events=c.out)
    finally:
        channel.close()


if __name__=='__main__':
    out=Path(sys.argv[1]).resolve()
    out.mkdir(exist_ok=True)
    if len(sys.argv)==3:
        # Only synthetic terms. Select the most relevant identifier or abstain.
        rows=[('maturity',['openedOn','renewalDue','issuedBy']),
              ('remaining',['startingQuantity','unitsLeft','totalReceived']),
              ('duration',['elapsedSeconds','beginTimestamp','endTimestamp']),
              ('author',['publishedAt','writtenBy','reviewedBy']),
              ('vacancies',['occupiedBeds','availableBeds','totalBeds']),
              ('endpoint',['regionA','regionB'])]
        records={}
        for term,fields in rows:
            random.SystemRandom().shuffle(fields)
            n=residual.Node('argument',term,fields)
            records[uuid.uuid4().hex[:8]]=json.loads(n.packet()[0]['content'])
        (out/'requests.json').write_text(json.dumps(records,indent=2))
        print(json.dumps(records))
    else:
        records=json.loads((out/'requests.json').read_bytes())
        replies=json.loads((out/'replies.json').read_bytes())
        assert set(records)==set(replies)
        live=sys.argv[3]=='local'
        for key,item in records.items():
            node=residual.Node('argument',item['meaning'],item['choices'])
            mode='local' if live else 'forced'
            folder=out/(mode+'-'+key)
            result=exercise(folder,node,replies[key],live=live)
            (out/(mode+'-'+key+'.json')).write_text(json.dumps(result,indent=2))
            print(key, result['status'],result['answer'],result['approved'],flush=True)