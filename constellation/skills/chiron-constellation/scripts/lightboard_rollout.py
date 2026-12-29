"""Read only native event identifiers and types into the local observation graph."""
import json
import os
from pathlib import Path
import secrets
from uuid import UUID


def session_file(session):
    if str(UUID(session)) != session:
        raise ValueError("invalid session")
    root = (Path(os.environ.get("CODEX_HOME") or Path.home()/".codex")/"sessions").resolve()
    matches = list(root.glob("*/*/*/rollout-*-"+session+".jsonl"))
    if len(matches)!=1 or not matches[0].resolve().is_relative_to(root):
        raise ValueError("session log unavailable")
    return matches[0]


def event(record):
    data = record.get("payload")
    if not isinstance(data,dict):
        return
    kind = data.get("type","")
    if record.get("type")=="response_item" and kind in {
            "function_call","custom_tool_call","function_call_output","custom_tool_call_output"}:
        return data.get("call_id"), "return" if kind.endswith("_output") else "call"
    if record.get("type")=="event_msg" and kind=="item_completed":
        item = data.get("item") or {}
        name = item.get("type")
        if name in {"CommandExecution","FileChange","McpToolCall","CollabAgentToolCall",
                    "Extension","ImageView","SubAgentActivity","UserMessage","AgentMessage",
                    "ContextCompaction","WebSearch","DynamicToolCall","Plan"}:
            return item.get("id"), name
        if name != "Reasoning":
            return item.get("id"), "unclassified"


def sync(board, session, path=None):
    path = path or session_file(session)
    db = board.ledger
    scope = db._ref("scope", session)
    with path.open("rb") as stream, db._write():
        sql = db._db.execute
        sql("CREATE TABLE IF NOT EXISTS positions(scope TEXT PRIMARY KEY, offset INTEGER)")
        sql("CREATE TABLE IF NOT EXISTS native_items(scope TEXT, call TEXT, kind TEXT, "
            "PRIMARY KEY(scope,call,kind))")
        pos = sql("SELECT offset FROM positions WHERE scope=?",(scope,)).fetchone()
        if pos and pos[0] <= os.fstat(stream.fileno()).st_size:
            stream.seek(pos[0])
        added = 0
        while True:
            start = stream.tell()
            line = stream.readline()
            if not line.endswith(b"\n"):
                break
            parsed = event(json.loads(line))
            if not parsed:
                continue
            identity,kind = parsed
            call = db._ref("call",[session,identity or ["offset",start]])
            if not sql("INSERT OR IGNORE INTO native_items VALUES(?,?,?)",(scope,call,kind)).rowcount:
                continue
            first = sql("SELECT occurrence FROM signals WHERE call=? LIMIT 1",(call,)).fetchone()
            key = first[0] if first else secrets.token_hex(16)
            witness = db._ref("witness",[scope,call,kind,start])
            fields = dict(evidence=witness,phase=db._ref("phase",kind))
            if not first:
                fields.update(parent=None,actor=db._ref("actor","codex"),ticket=call,
                              operation=db._ref("operation",kind),purpose=scope,
                              revision=db._ref("revision",board.monitor.revision),payload_ref=witness)
            db._append(key,"sensor_rollout",fields)
            sql("INSERT INTO signals VALUES(NULL,?,?,?,?,?,?,?)",
                (scope,call,key,"rollout",db._ref("stage",kind),None,witness))
            added += 1
        sql("INSERT OR REPLACE INTO positions VALUES(?,?)",(scope,start))
        counts = dict(sql("SELECT kind,count(*) FROM native_items WHERE scope=? GROUP BY kind",(scope,)))
        linked = sql("SELECT count(DISTINCT n.call) FROM native_items n JOIN signals s "
                     "ON n.call=s.call WHERE n.scope=? AND s.source='hook' AND s.stage='pre'",(scope,)).fetchone()[0]
        return dict(added=added, counts=counts, matched_pre=linked)


def witnessed(board,session,identity):
    call = board.ledger._ref("call",[session,identity])
    return [r[0] for r in board.ledger._db.execute("SELECT kind FROM native_items WHERE call=?",(call,))]
