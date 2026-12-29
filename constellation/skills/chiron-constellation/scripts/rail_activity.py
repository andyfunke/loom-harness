"""Only a live host owns the board, policies and counsel. Hooks submit JSON, never code."""
from contextlib import contextmanager
from contextvars import ContextVar
import hashlib
import json
from multiprocessing.connection import Client, Listener
import os
from pathlib import Path
import secrets
import threading

_current = ContextVar("active_horus_occurrence",default=None)


def _path(session):
    if not isinstance(session,str) or not session:
        raise ValueError("session required")
    home = Path(os.environ.get("CODEX_HOME") or Path.home()/".codex")
    return home/"lightboard"/"active"/hashlib.sha256(session.encode()).hexdigest()


def _send(info, data):
    with Client(info["address"],authkey=bytes.fromhex(info["key"])) as channel:
        channel.send_bytes(json.dumps(data,allow_nan=False).encode())
        return channel.poll(15) and channel.recv_bytes(8)==b"yes"


def forward(data):
    """No binding means no graph access. A broken binding withholds execution."""
    try:
        path = _path(data.get("session_id"))
        try:
            raw = path.read_bytes()
        except FileNotFoundError:
            return True
        # Never forward chat text, transcript locations or raw tool output.
        keys = ("session_id","tool_use_id","tool_name","tool_input","agent_id",
                "turn_id","cwd","hook_event_name")
        message = {k:data[k] for k in keys if k in data}
        if "tool_response" in data:
            message["tool_response"] = hashlib.sha256(
                json.dumps(data["tool_response"],sort_keys=True).encode()).hexdigest()
        return _send(json.loads(raw),message)
    except Exception:
        return False


class Occurrence:
    def __init__(self,board,frame,actor,commission):
        self.board = board
        self.session = board.session
        self.context = dict(instance=board.instance,commission=commission,
                            actor=actor,ticket=frame["ticket"],revision=frame["revision"],
                            phase=frame["phase"],operator=frame.get("operator"),
                            attempt=frame.get("attempt"))
        self.grants = {}
        self.closed = False
        self.lock = threading.RLock()

    def identity(self,tool,inputs,cwd,agent):
        return self.board.ledger._ref("support",[self.context,self.session,tool,inputs,cwd,agent])

    def accept(self,data):
        from lightboard_link import Withheld
        if self.closed or data.get("session_id")!=self.session:
            return False
        event = data["hook_event_name"]
        board = self.board
        ctx = self.context
        if event not in ("PreToolUse","PostToolUse"):
            # Never import historical turns, prompts or output bodies into this rail.
            board.monitor.observe("lifecycle",self.session,secrets.token_hex(),event,ctx)
            return True
        if event=="PreToolUse" and (not data.get("tool_use_id") or not data.get("cwd")):
            return False
        def decide(_):
            key = self.identity(data["tool_name"],data["tool_input"],data.get("cwd"),data.get("agent_id"))
            with self.lock:
                rule = self.grants.pop(key,None)
            proposal = dict(ctx,call=data["tool_use_id"],tool=data["tool_name"],
                            inputs=data["tool_input"],cwd=data.get("cwd"),agent=data.get("agent_id"))
            occurrence = board.ledger.begin("support",ctx["revision"],payload=proposal,
                    ticket=ctx["ticket"],phase="support",actor=ctx["actor"],purpose=ctx["commission"])
            try:
                return board._route(occurrence,ctx["revision"],"support",proposal,
                        dict(context=ctx,grant=key),rule,
                        lambda admitted: not self.closed and admitted==proposal)
            except Withheld:
                return False
        scoped = dict(data,session_id=board.ledger._ref("scope",[self.session,ctx]))
        return board.monitor.hook(event,scoped,gate=decide)


def allow(tool, inputs, cwd, *, reason, agent=None):
    """Trusted host only. A one-use exact supporting grant expires with its caller."""
    active = _current.get()
    if not active or active.closed or not isinstance(reason,str) or not reason.strip():
        raise ValueError("live caller and independent authority required")
    with active.lock:
        active.grants[active.identity(tool,inputs,cwd,agent)] = reason


def commit(phase, expected, proposed, reader):
    """Deliver the structured commitment only after the owning caller admits it."""
    active = _current.get()
    if not active or active.closed:
        raise ValueError("no active caller")
    ctx = active.context
    return active.board.checkpoint(phase,ctx["revision"],expected,proposed,reader,ticket=ctx["ticket"])


@contextmanager
def bind(board,frame,actor,commission):
    if not board or not board.session or not commission:
        token = _current.set(None)
        try:
            yield
        finally:
            _current.reset(token)
        return
    occurrence = Occurrence(board,frame,actor,commission)
    path = _path(board.session)
    path.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    secret = secrets.token_bytes(32)
    family = "AF_PIPE" if os.name=="nt" else "AF_UNIX"
    with Listener(family=family,authkey=secret) as server:
        info = dict(address=server.address,key=secret.hex())
        def serve():
            while True:
                try:
                    with server.accept() as channel:
                        if not channel.poll(5):
                            continue
                        data = json.loads(channel.recv_bytes(4*1024*1024))
                        if data is None:
                            channel.send_bytes(b"yes")
                            return
                        ok = occurrence.accept(data)
                        channel.send_bytes(b"yes" if ok else b"no")
                except Exception:
                    if occurrence.closed:
                        return
        worker = threading.Thread(target=serve,daemon=True)
        worker.start()
        token = _current.set(occurrence)
        registered = False
        try:
            # Two active callers may not claim the same session.
            try:
                out = path.open("x",encoding="utf8")
            except FileExistsError as error:
                from lightboard_link import Withheld
                raise Withheld("ambiguous or interrupted session binding") from error
            with out:
                registered = True
                json.dump(info,out)
            yield
        finally:
            occurrence.closed = True
            _current.reset(token)
            try:
                _send(info,None)
            finally:
                worker.join(timeout=2)
                if registered:
                    path.unlink(missing_ok=True)
