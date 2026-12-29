"""Project Codex infrastructure metadata. No producer callback or admission authority."""
import collections
import json
import os
from pathlib import Path
import re
import secrets
import sqlite3
import subprocess
from uuid import UUID

EVENTS = {"codex."+x for x in ("api_request sse_event websocket_request websocket_event "
          "conversation_starts user_prompt agent_response guardian_assessment tool_decision "
          "tool_result tool_call agent_communication code_mode.host_timing").split()}
ITEMS = set("commandExecution fileChange mcpToolCall dynamicToolCall collabToolCall webSearch "
            "imageView contextCompaction userMessage agentMessage plan".split())
TARGETS = {"codex_core::tools::parallel":"dispatch","codex_code_mode::timing":"timing",
           "codex_core::tools::router":"router","codex_core::guardian::review::request":"guardian",
           "codex_core::stream_events_utils":"stream","codex_core::session::turn":"turn",
           "codex_app_server::request_processors::thread_lifecycle":"thread",
           "codex_otel.agent_communication":"communication"}


def save(board, records):
    db = board.ledger
    added = 0
    with db._write():
        sql = db._db.execute
        sql("CREATE TABLE IF NOT EXISTS crossings(scope TEXT, call TEXT, source TEXT, "
            "kind TEXT, witness TEXT PRIMARY KEY)")
        sql("CREATE INDEX IF NOT EXISTS crossing_scope ON crossings(scope,call)")
        for session, source, kind, identity, stamp in records:
            if not isinstance(session,str) or not session:
                raise ValueError("missing conversation identity")
            scope = db._ref("scope",session)
            call = db._ref("call",[session,identity or [source,kind,stamp]])
            witness = db._ref("witness",[scope,source,kind,call,stamp])
            if not sql("INSERT OR IGNORE INTO crossings VALUES(?,?,?,?,?)",
                       (scope,call,source,kind,witness)).rowcount:
                continue
            row = sql("SELECT occurrence FROM signals WHERE call=? LIMIT 1",(call,)).fetchone()
            key = row[0] if row else secrets.token_hex(16)
            fields = dict(evidence=witness,phase=db._ref("phase",kind))
            if not row:
                fields.update(parent=None,actor=db._ref("actor",source),ticket=call,
                              operation=db._ref("operation",kind),purpose=scope,
                              revision=db._ref("revision",board.monitor.revision),payload_ref=witness)
            db._append(key,"sensor_"+source,fields)
            sql("INSERT INTO signals VALUES(NULL,?,?,?,?,?,?,?)",
                (scope,call,key,source,db._ref("stage",kind),None,witness))
            added += 1
    return added


def item_record(thread, item, stage):
    kind = item.get("type")
    if kind=="reasoning":
        return
    if not item.get("id"):
        raise ValueError("missing item identity")
    return thread,"app",kind if kind in ITEMS else "unclassified",item["id"],stage


def ingest(board, message):
    if "method" in message:
        p = message["params"]
        if message["method"] in ("item/started","item/completed"):
            record = item_record(p["threadId"],p["item"],message["method"])
            return save(board,[record] if record else [])
        if message["method"] in ("turn/started","turn/completed"):
            return save(board,[(p["threadId"],"app","turn",p["turn"]["id"],message["method"])])
        return 0
    def attrs(obj):
        return {a["key"]:a["value"].get("stringValue") for a in obj.get("attributes",[])}
    records = []
    duplicates = collections.Counter()
    for resource in message["resourceLogs"]:
        base = attrs(resource.get("resource",{}))
        for scope in resource["scopeLogs"]:
            for r in scope["logRecords"]:
                a = base | attrs(r)
                name = r.get("eventName") or a.get("event.name")
                if name not in EVENTS:
                    continue
                thread = a.get("conversation.id") or a.get("thread.id") or a.get("thread_id")
                stamp = r.get("timeUnixNano") or r.get("observedTimeUnixNano")
                if not stamp:
                    raise ValueError("missing OTLP timestamp")
                identity=a.get("call_id") or a.get("tool.call_id")
                key=(thread,name,identity,stamp,r.get("traceId"),r.get("spanId"))
                duplicates[key]+=1
                records.append((thread,"otel",name,identity,
                                [stamp,r.get("traceId"),r.get("spanId"),duplicates[key]]))
    return save(board,records)


def local(board, session, path=None):
    UUID(session)
    path = path or Path(os.environ.get("CODEX_HOME") or Path.home()/".codex")/"logs_2.sqlite"
    src = sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True,timeout=2)
    db = board.ledger
    scope = db._ref("scope",session)
    try:
        with db._write():
            sql = db._db.execute
            sql("CREATE TABLE IF NOT EXISTS log_positions(scope TEXT PRIMARY KEY, last_id INTEGER)")
            prev = sql("SELECT last_id FROM log_positions WHERE scope=?",(scope,)).fetchone()
        first, last = src.execute("SELECT min(id),max(id) FROM logs").fetchone()
        if not last:
            return dict(added=0,empty=True)
        start = prev[0] if prev and prev[0]<=last else 0
        rows = src.execute("SELECT id,target,thread_id,substr(feedback_log_body,1,8192) FROM logs "
                           "WHERE id>? AND id<=? AND (thread_id=? OR target=?)",
                           (start,last,session,"codex_otel.agent_communication"))
        records = []
        for seq,target,thread,body in rows:
            if target not in TARGETS:
                continue
            header = re.split(r'\b(?:content|arguments|input|output|command|payload)=',body or "",1)[0]
            def field(key):
                found = re.search(r'(?:^|[ {])'+re.escape(key)+r'="?([\w.:-]+)',header)
                return found.group(1) if found else None
            if thread!=session and session not in (field("sender_thread_id"),field("receiver_thread_id")):
                continue
            name = field("event.name")
            source,kind = ("local_otel",name) if name in EVENTS else ("runtime",TARGETS[target])
            records.append((session,source,kind,field("call_id") or field("communication_id"),seq))
        count = save(board,records)
        with db._write():
            sql("INSERT OR REPLACE INTO log_positions VALUES(?,?)",(scope,last))
        return dict(added=count,retention_gap=bool(prev and (prev[0]<first-1 or prev[0]>last)))
    finally:
        src.close()


def report(board,session):
    db=board.ledger
    save(board,[])
    scope=db._ref("scope",session)
    rows=db._db.execute("SELECT source,kind,count(*) FROM crossings WHERE scope=? GROUP BY source,kind",
                        (scope,)).fetchall()
    joined=collections.defaultdict(set)
    for call,source,stage in db._db.execute("SELECT call,source,stage FROM signals WHERE scope=?",(scope,)):
        joined[call].add(stage if source=="hook" else source)
    return dict(sources={s+"."+k:n for s,k,n in rows},
                app_rollout=sum({"app","rollout"}<=v for v in joined.values()),
                telemetry_rollout=sum("rollout" in v and bool(v & {"local_otel","otel"}) for v in joined.values()),
                with_pre=sum("pre" in v and "rollout" in v for v in joined.values()),
                coverage="observations only")


def snapshot(board,session,executable):
    """Read one current turn without resuming it. No history content is saved."""
    UUID(session)
    with subprocess.Popen([executable,"app-server"],stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL,text=True,encoding="utf8") as proc:
        try:
            def send(i,method,params):
                proc.stdin.write(json.dumps(dict(id=i,method=method,params=params))+"\n")
                proc.stdin.flush()
                for line in proc.stdout:
                    data=json.loads(line)
                    if data.get("id")==i:
                        if "error" in data:
                            raise ValueError("App Server declined "+method)
                        return data["result"]
                raise EOFError("App Server disconnected")
            send(1,"initialize",dict(clientInfo=dict(name="lightboard",version="1"),
                                    capabilities=dict(experimentalApi=True)))
            result=send(2,"thread/turns/list",dict(threadId=session,limit=1,sortDirection="desc",itemsView="full"))
            records=[item_record(session,i,"snapshot") for t in result["data"] for i in t["items"]]
            return save(board,[r for r in records if r])
        finally:
            proc.stdin.close()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()



def receiver(board, port, token):
    """OTLP/HTTP JSON on loopback only. An authenticated sensor cannot grant execution."""
    from http.server import BaseHTTPRequestHandler, HTTPServer
    import hmac
    if len(token)<32 or not token.isascii():
        raise ValueError("set LIGHTBOARD_OTLP_TOKEN to a private random value")
    class Handler(BaseHTTPRequestHandler):
        def setup(self):
            super().setup()
            self.connection.settimeout(4)

        def log_message(self,*args):
            pass

        def do_POST(self):
            if self.path!="/v1/logs" or self.headers.get_content_type()!="application/json":
                self.send_error(415)
                return
            if not hmac.compare_digest(self.headers.get("x-lightboard-token","").encode(),token.encode()):
                self.send_error(403)
                return
            try:
                n=int(self.headers.get("Content-Length","0"))
                if n<=0 or n>4194304 or self.headers.get("Transfer-Encoding"):
                    raise ValueError("invalid length")
                raw=self.rfile.read(n)
                if len(raw)!=n:
                    raise ValueError("truncated")
                ingest_otlp=json.loads(raw)
                if "resourceLogs" not in ingest_otlp or "method" in ingest_otlp:
                    raise ValueError("expected log export")
                ingest(board,ingest_otlp)
            except (ValueError,KeyError,AttributeError,TypeError,RecursionError):
                self.send_error(400)
                return
            self.send_response(200)
            self.send_header("Content-Type","application/json")
            self.end_headers()
            self.wfile.write(b"{}")
    return HTTPServer(("127.0.0.1",port),Handler)
