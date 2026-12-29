"""Optional external object. Keep Horus's run state and ticket vocabulary unchanged."""
from contextlib import contextmanager
from contextvars import ContextVar
import hashlib
import os
from pathlib import Path
from types import ModuleType

import chiron

REVISION = "45be861861aef4468141c56b633dfc451efb2473"
PINS = {
    "monitor": "945454dc12b6159a955fe91d496c00641b868acbf694122699f2783d835fdbbe",
    "host": "c38797d62608cd79b34395b4c907c355cc4e8b32d1641df5f59b56b6cb6c1490",
    "ledger": "ad9f05c9bf9e4a48b9d0108ea9ca9a5e6ef76b14f8232884517742bf6db8d9d2",
    "graph": "a82c5adaca803e17bc762c91fa57f8f5001dfea30a48044b1978e122796b2270",
}
_SCOPE = ContextVar("horus_lightboard", default=None)
_ACTIONS = {"workshop.reply": "workshop.reply", "workshop.review": "workshop.review",
            "transport.reply": "transport.reply",
            "genesis.reply": "genesis.reply", "genesis.compose": "python.local"}


class Withheld(RuntimeError):
    pass


def _load(root, name):
    path = Path(root)/"lightboard"/(name+".py")
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != PINS[name]:
        raise ValueError("changed Lightboard binding " + name)
    module = ModuleType("bound_lightboard_" + name)
    module.__file__ = str(path)
    exec(compile(data, str(path), 'exec'), module.__dict__)
    return module


class Board:
    """Created only by the trusted host. Never read a grant from the operand."""
    def __init__(self, root, db, *, counsel=None, grants=None, lookup=None, _lease=None):
        self.managed = _lease is not None
        if not self.managed and str(db) != ":memory:" and Path(db).is_file():
            import sqlite3
            from contextlib import closing
            with closing(sqlite3.connect(Path(db).resolve().as_uri()+"?mode=ro", uri=True)) as prior:
                if prior.execute("SELECT 1 FROM sqlite_master WHERE name='undertaking'").fetchone():
                    raise Withheld("select the owning workspace")
        self.monitor_api = _load(root, "monitor")
        self.lookup = lookup
        self.instance = self.session = None
        self.contracts = {}
        self.host = _load(root, "host").Host
        self.graph = _load(root, "graph")
        self.ledger = _load(root, "ledger").Ledger(db)
        self.monitor = self.monitor_api.Monitor(self.ledger, REVISION)
        self.counsel = counsel
        self.grants = dict.fromkeys(_ACTIONS, True) if grants is None else dict(grants)
        self.extra = {}

    def attach(self, instance, session):
        if not instance or not session or self.session:
            raise ValueError("one instance and session binding required")
        with self.ledger._write():
            sql = self.ledger._db.execute
            sql("CREATE TABLE IF NOT EXISTS instance_owner (id INTEGER PRIMARY KEY, owner TEXT)")
            owner = self.ledger._ref("instance",instance)
            sql("INSERT OR IGNORE INTO instance_owner VALUES(1,?)",(owner,))
            if sql("SELECT owner FROM instance_owner WHERE id=1").fetchone()[0]!=owner:
                raise Withheld("board belongs to a different instance")
        self.instance,self.session = instance,session
        return self

    def expect(self, revision, operation, request, commitments):
        """Bind a trusted, ticket-specific reply contract before dispatch."""
        from copy import deepcopy
        if not request.get("ticket") or not commitments or "ticket" in commitments:
            raise ValueError("invalid commitment")
        identity = (revision,operation,request["ticket"])
        if identity in self.contracts:
            raise ValueError("duplicate commitment")
        self.contracts[identity] = (self.ledger._ref("payload",request),deepcopy(commitments))

    def _route(self, key, revision, phase, option, evidence, rule, handler):
        """Only the host contributes an eligible continuation. Persist before acting."""
        packet = chiron.admit("lightboard", revision, phase, {phase:option} if option is not None else {},
                              phase=phase, evidence=evidence, parent=key, rule=rule,
                              counsel=self.counsel)
        def record(p):
            d = p["decision"]
            self.ledger.mark(key,"authorized" if d["status"]=="authorized" else "held",
                             binding=d["binding"], evidence=d, reason=evidence)
        def apply(value, operand):
            if operand:
                self.ledger.mark(key,"held",reason="changed rescue operand")
                raise Withheld("changed operand")
            self.ledger.mark(key,"attempted")
            self.ledger.mark(key,"returned",result=value)
            return self.ledger.consume(key,value,"reader",handler)
        try:
            return chiron.realize(packet,{phase:apply},record)
        except chiron.Withheld as exc:
            raise Withheld("Ada held "+phase+" "+key) from exc

    def checkpoint(self, phase, revision, expected, actual, reader, *, parent=None, ticket=None):
        """Compare host-owned structured commitments before delivering a handoff."""
        if not isinstance(expected,dict) or not expected:
            raise ValueError("missing commitments")
        key = self.ledger.begin("ada."+phase,revision,parent,payload=actual,actor="ada",phase=phase,ticket=ticket)
        mismatch = self.monitor_api.divergence(expected,actual)
        return self._route(key,revision,phase,actual if mismatch is None else None,
                           dict(expected=expected,divergence=mismatch),
                           "preserve host commitments" if mismatch is None else None,reader)

    def recover(self, original, revision, operation, request, expected, issue, reader):
        """Recover a trusted receipt once. Never repeat the producing callback."""
        from copy import deepcopy
        binding = self.ledger._ref("handoff",[revision,operation,request,expected])
        query = dict(binding=binding, occurrence=original, ticket=expected["ticket"],
                     operation=operation, revision=revision)
        key = self.ledger.begin("ada.rescue",revision,original,payload=query,
                                ticket=expected["ticket"],phase="rescue",actor="ada",reason=issue)
        with self.ledger._write():
            sql = self.ledger._db.execute
            sql("CREATE TABLE IF NOT EXISTS rescues (binding TEXT PRIMARY KEY, occurrence TEXT)")
            claimed = sql("INSERT OR IGNORE INTO rescues VALUES (?,?)",(binding,key)).rowcount
        try:
            found = self.lookup(deepcopy(query)) if claimed and self.lookup else None
        except Exception:
            self.ledger.mark(key,"held",reason="receipt unavailable")
            raise Withheld("rescue lookup failed") from None
        reply = None
        evidence = dict(query,divergence=issue)
        if (isinstance(found,dict) and found.get("binding")==binding and found.get("evidence")
                and self.monitor_api.divergence(expected,found.get("reply")) is None):
            reply = deepcopy(found["reply"])
            evidence["receipt"] = found["evidence"]
        return self._route(key,revision,"rescue",reply,evidence,
                           "sole independently verified receipt" if reply and not self.counsel else None,reader)



    def register(self, name, capability, handler, *, grant):
        """The embedding host binds additional activities before dispatch."""
        if (not isinstance(name, str) or not name or name in self.extra
                or name in _ACTIONS or name in ("digest", "length")
                or not isinstance(capability, str) or not capability or not callable(handler)):
            raise ValueError("invalid host registration")
        self.extra[name] = (capability, handler)
        self.grants[name] = grant

    def close(self):
        self.ledger.close()
        if getattr(self, "lease", None):
            self.lease.close()

    def events(self):
        return self.ledger.events()

    def occurrences(self, ticket, phase):
        """Join using the local key without disclosing raw rail tickets in exports."""
        t = self.ledger._ref("ticket", ticket)
        p = self.ledger._ref("phase", phase)
        return [row for row in self.events() if row.get("ticket")==t and row.get("phase")==p]

    def atlas(self):
        """Project requesting actor to requested activity. Only resolve public names."""
        import csv
        import io
        import json
        base = Path(__file__).resolve().parents[1]
        actors = json.loads((base/'references/constellation-lock.json').read_bytes())['skills']
        def vocabulary(field, names):
            return {self.ledger._ref(field, name):name for name in names}
        known = vocabulary("actor", [*actors, "chiron-constellation"])
        phases = vocabulary("phase", ["execute", "select", "review", "prepare"])
        actions = vocabulary("operation", _ACTIONS)
        bundle = self.graph.atlas(self.graph.project(self.events()))
        rows = csv.DictReader(io.StringIO(bundle["exchanges.csv"]))
        out = io.StringIO()
        writer = csv.DictWriter(out, fieldnames=rows.fieldnames)
        writer.writeheader()
        for row in rows:
            row["giver"] = known.get(row["actor"], row["actor"] or row["giver"])
            row["taker"] = actions.get(row["operator"], row["operator"])
            row["phase"] = phases.get(row["phase"], row["phase"])
            writer.writerow(row)
        bundle["exchanges.csv"] = out.getvalue()
        legend = json.loads(bundle["legend.json"])
        if hasattr(self, "receipt"):
            legend["undertaking"] = self.receipt["root"]
        legend["projection"] = "requesting actor to requested activity"
        bundle["legend.json"] = json.dumps(legend)
        return bundle

    def prepare(self, revision, ticket, plan, required, compose):
        frame = dict(revision=revision, ticket=ticket, phase="prepare")
        with scope(self, frame, "host"):
            return perform("genesis.compose", plan, compose, required=required)


def current():
    return _SCOPE.get()


def prepare(session, plan, ticket, compose, *, workspace, resume=False):
    import lightboard_store as store
    import json
    revision = hashlib.sha256((session/'draft.md').read_bytes()).hexdigest()
    ordered = json.dumps(plan, ensure_ascii=False, separators=(',', ':'), allow_nan=False)
    actual = hashlib.sha256(ordered.encode()).hexdigest()
    key = dict(session=store.canonical(session), ticket=ticket, draft=revision, plan=actual)
    board = store.acquire(workspace, resume=resume, preparation=key)
    if board is None:
        return compose(session, plan)
    try:
        expected = os.environ.get("LIGHTBOARD_PLAN_SHA256")
        required = os.environ.get("LIGHTBOARD_REQUIRED", "python.local")
        if expected is not None and actual != expected:
            required = "unapproved-plan"
        db = board.ledger._db
        cached = db.execute("SELECT product FROM undertaking").fetchone()[0]
        if cached is not None:
            if required != "python.local" or board.ledger._ref("product",cached.hex()) != board.receipt["product"]:
                raise Withheld("changed approval or composition")
            return cached
        if board.events():
            raise Withheld("inspect unfinished preparation")
        data = board.prepare(revision, ticket, dict(plan=ordered, session=str(session)),
                             required, lambda x: compose(Path(x['session']), json.loads(x['plan'])).decode())
        product = data.encode()
        with board.ledger._write():
            receipt = dict(board.receipt, product=board.ledger._ref("product",product.hex()))
            db.execute("UPDATE undertaking SET product=?, receipt=?", (product,json.dumps(receipt)))
        return product
    finally:
        board.close()


@contextmanager
def scope(board, frame, actor, *, commission=None):
    import rail_activity
    token = _SCOPE.set((board, frame, actor) if board else None)
    try:
        with rail_activity.bind(board,frame,actor,commission):
            yield
    finally:
        _SCOPE.reset(token)


def perform(operation, payload, handler, *, required=None, reader=None, expected=None):
    """Adapters supply trusted handlers. Never dispatch a handler from a prompt."""
    context = current()
    if context is None:
        result = handler(payload)
        return reader(result) if reader else result
    board, frame, actor = context
    policy = dict(_ACTIONS)
    if operation in board.extra:
        policy[operation], handler = board.extra[operation]
    rail = board.host(board.ledger, chiron, frame["revision"], board.grants,
                      counsel=board.counsel, required=policy)
    errors = []
    def invoke(value):
        try:
            return handler(value)
        except Exception as error:
            errors.append(error)
            raise
    if operation in policy:
        import marshal
        rail.register(operation, invoke, policy[operation], script=marshal.dumps(handler.__code__))
    response = rail.run(operation, payload, required=required, actor=actor,
                        ticket=frame["ticket"], phase=frame["phase"],
                        context={"address":frame.get("address"), "attempt":frame.get("attempt")})
    if errors:
        raise errors[0]
    if response["state"] != "returned":
        raise Withheld("Lightboard " + response["state"] + " " + response["id"])
    value = response["result"]
    if expected and reader:
        issue = board.monitor_api.divergence(expected,value)
        if issue is not None:
            board.ledger.mark(response["id"],"superseded",reason=issue)
            return board.recover(response["id"],frame["revision"],operation,payload,
                                 expected,issue,reader)
    if reader:
        return board.ledger.consume(response["id"], value, "reader", reader)
    return value


def action(name, payload, *, required=None, reader=None):
    """A participating worker supplies data. Its host selects the adapter."""
    if current() is None:
        raise Withheld("no attached Horus ticket")
    if name in _ACTIONS or name in ("digest", "length"):
        raise Withheld("reserved host operation")
    return perform(name, payload, None, required=required, reader=reader)


def exchange(operation, request, callback, *, accept=lambda reply: reply):
    if current() is None:
        return accept(callback(request))
    def receive(reply):
        if not isinstance(reply, dict) or reply.get("ticket") != request["ticket"]:
            raise ValueError("unbound reply")
        return accept(reply)
    if not request.get("ticket"):
        raise Withheld("missing request ticket")
    board,frame,_ = current()
    expected = {"ticket":request["ticket"]}
    contract = board.contracts.get((frame["revision"],operation,request["ticket"]))
    if contract:
        binding, fields = contract
        if binding != board.ledger._ref("payload",request):
            board.checkpoint("request",frame["revision"],{"binding":binding},
                             {"binding":board.ledger._ref("payload",request)},lambda _:None)
        expected.update(fields)
    return perform(operation, request, callback, reader=receive, expected=expected)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Export attached Horus requests to a new Atlas folder")
    import lightboard_store
    parser.add_argument("--work", required=True, type=Path)
    parser.add_argument("--audit", action="store_true")
    parser.add_argument("folder", type=Path, nargs="?")
    args = parser.parse_args()
    if args.audit == bool(args.folder):
        parser.error("choose --audit or a fresh export folder")
    board = lightboard_store.select(args.work)
    try:
        if args.audit:
            import json
            events = board.events()
            print(json.dumps(dict(root=board.receipt["root"], seal=board.seal,
                             occurrences=len(events), transitions=sum(len(e["history"]) for e in events),
                             attempts=sum(e["history"].count("attempted") for e in events),
                             pending=board.ledger.pending(), monitor=board.monitor.audit())))
            raise SystemExit(0)
        bundle = board.atlas()
        args.folder.mkdir()
        for name, body in bundle.items():
            with (args.folder/name).open("x", encoding="utf8", newline="") as output:
                output.write(body)
    finally:
        board.close()
