"""One immutable undertaking identity per admitted workspace. No ambient history."""
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import uuid

from lightboard_link import Board, REVISION, Withheld

LOCAL = Path(__file__).resolve().parents[3] / "runs"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def canonical(work):
    return os.path.normcase(str(Path(work).resolve()))


def settings(work):
    override = os.environ.get("CONSTELLATION_LIGHTBOARD")
    if override == "off" or (not override and not (LOCAL/"lightboard.enabled").is_file()):
        return None
    root = LOCAL/"lightboard"
    directory = Path(work).resolve().parent/".lightboards"
    if override:
        root = Path(os.environ.get("LIGHTBOARD_ROOT", ""))
        if not root.is_absolute() or not Path(override).is_absolute():
            raise ValueError("absolute Lightboard paths required")
        directory = Path(override + ".d")
    installed = LOCAL.parents[1]/"universe.json"
    instance = canonical(LOCAL)
    if installed.is_file():
        u = json.loads(installed.read_bytes())
        package = Path(u["package"])
        if os.name == "posix" and not package.is_absolute():
            from pathlib import PureWindowsPath
            win = PureWindowsPath(u["package"])
            if win.drive and Path("/proc/sys/fs/binfmt_misc/WSLInterop").exists():
                package = Path("/mnt", win.drive[0].lower(), *win.parts[1:])
        if u["state"] != "INSTALLED" or canonical(package) != canonical(LOCAL/"package"):
            raise Withheld("invalid active instance")
        instance = u["instance"]
    path = directory/(digest(canonical(work).encode())+".sqlite")
    return root, path, instance


def identity(db):
    row = db.execute("SELECT receipt FROM undertaking WHERE id=1").fetchone()
    if not row:
        raise Withheld("missing undertaking")
    return json.loads(row[0])


def check(receipt, work, instance):
    if (receipt["instance"], receipt["work"], receipt["pin"]) != (instance, canonical(work), REVISION):
        raise Withheld("foreign undertaking")


def native(work, receipt):
    folder = Path(work)
    if json.loads((folder/"lightboard.json").read_bytes()) != receipt:
        raise Withheld("changed undertaking receipt")
    packet = json.loads((folder/"chiron.json").read_bytes())
    if (folder/"run.json").is_file():
        state = json.loads((folder/"run.json").read_bytes())
        if state.get("lightboard_root") != receipt["root"]:
            raise Withheld("wrong native root")
    if packet["decision"]["binding"] != receipt["binding"]:
        raise Withheld("changed admission")


def select(work, *, preview=False):
    """Take a consistent read-only snapshot without initializing the source."""
    config = settings(work)
    if not config:
        raise Withheld("detached")
    root, path, instance = config
    source = sqlite3.connect(path.as_uri()+"?mode=ro", uri=True)
    try:
        board = Board(root, ":memory:")
        try:
            source.backup(board.ledger._db)
            db = board.ledger._db
            receipt = identity(db)
            check(receipt, work, instance)
            if receipt["binding"]:
                native(work, receipt)
            elif not preview:
                raise Withheld("preparation only")
            board.receipt = receipt
            board.seal = json.loads(db.execute("SELECT seal FROM undertaking").fetchone()[0] or "null")
            board.ledger._key = db.execute("SELECT salt FROM scope WHERE id=1").fetchone()[0]
            db.execute("PRAGMA query_only=ON")
            return board
        except BaseException:
            board.close()
            raise
    finally:
        source.close()


def acquire(work, *, resume=False, supplied=None, preparation=None, parent=None, _repair=False):
    config = settings(work) if supplied is None else None
    marker = Path(work)/"lightboard.json"
    if supplied is False or (supplied is None and not config):
        if marker.exists():
            raise Withheld("cannot detach an existing undertaking")
        return None
    if resume and not marker.is_file():
        raise Withheld("missing original undertaking receipt")
    if marker.exists() and not resume:
        raise Withheld("undertaking already issued")
    if supplied is None:
        root, path, instance = config
        if resume and not path.is_file():
            raise Withheld("original board missing")
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        # A separate transaction holds the writer lease across ledger commits.
        lease = sqlite3.connect(str(path)+".lease", timeout=0, check_same_thread=False)
        try:
            lease.execute("BEGIN IMMEDIATE")
            if path.exists():
                with closing(sqlite3.connect(path.as_uri()+"?mode=ro", uri=True)) as prior:
                    old = identity(prior)
                    check(old, work, instance)
                    if old["binding"]:
                        native(work, old)
                    if not resume and old["binding"]:
                        raise Withheld("already admitted")
            else:
                path.touch(mode=0o600, exist_ok=False)
            board = Board(root, path, _lease=lease)
            board.lease = lease
        except BaseException:
            lease.close()
            raise
    else:
        board = supplied
        if hasattr(board, "receipt") or getattr(board, "managed", False):
            raise Withheld("use the original managed selector")
        instance = board.instance or canonical(LOCAL)
    try:
        db = board.ledger._db
        with board.ledger._write():
            exists = db.execute("SELECT 1 FROM sqlite_master WHERE name='undertaking'").fetchone()
            if not exists:
                if resume or board.events():
                    raise Withheld("unattributed ledger")
                receipt = dict(root=uuid.uuid4().hex, instance=instance, work=canonical(work),
                               pin=REVISION, preparation=preparation, parent=parent, binding=None)
                db.execute("CREATE TABLE undertaking(id INTEGER PRIMARY KEY, receipt TEXT, product BLOB, seal TEXT)")
                db.execute("INSERT INTO undertaking VALUES(1,?,NULL,NULL)", (json.dumps(receipt),))
                db.execute("""CREATE TRIGGER sealed BEFORE INSERT ON journal
                    WHEN (SELECT seal FROM undertaking WHERE id=1) IS NOT NULL
                    BEGIN SELECT RAISE(ABORT,'sealed undertaking'); END""")
            receipt = identity(db)
            check(receipt, work, instance)
            if receipt["parent"] != parent or (preparation and receipt["preparation"] != preparation):
                raise Withheld("changed parent or preparation")
            if db.execute("SELECT seal FROM undertaking").fetchone()[0]:
                raise Withheld("sealed undertaking")
            if resume:
                native(work, receipt)
            elif receipt["binding"]:
                raise Withheld("already admitted")
            if board.ledger.pending() and not _repair:
                raise Withheld("reconcile interrupted effects before continuing")
            board.receipt = receipt
        if supplied is None and os.getenv("CODEX_THREAD_ID"):
            board.attach(instance, os.environ["CODEX_THREAD_ID"])
        return board
    except BaseException:
        if supplied is None:
            board.close()
        raise


def admit(board, work, packet, authority):
    if board is None:
        return
    receipt = board.receipt
    binding = packet["decision"]["binding"]
    if receipt["binding"]:
        if binding != receipt["binding"]:
            raise Withheld("changed undertaking")
        return
    with board.ledger._write():
        db = board.ledger._db
        if receipt["preparation"]:
            product = db.execute("SELECT product FROM undertaking").fetchone()[0]
            if (not product or digest(product) != authority or
                    receipt.get("product") != board.ledger._ref("product", product.hex())):
                raise Withheld("unapproved composition")
        receipt = dict(receipt, binding=binding, revision=authority)
        with (Path(work)/"lightboard.json").open("x", encoding="utf8") as out:
            json.dump(receipt, out, sort_keys=True)
        db.execute("UPDATE undertaking SET receipt=?", (json.dumps(receipt),))
        board.receipt = receipt


def settle(run, work, disposition="delivery"):
    board = run.lightboard
    if board is None:
        return
    folder = Path(work)
    native(folder, board.receipt)
    state = json.loads((folder/"run.json").read_bytes())
    if (not run.complete or not state["complete"] or state["active"] or state["deferred"]
            or state["identity"]["authority"] != board.receipt["revision"]
            or disposition not in ("delivery", "qualification")):
        raise Withheld("incomplete undertaking")
    delivery = (folder/"delivery.json").read_bytes()
    from audit_session import audit
    proof = audit(folder)
    delivered = json.loads(delivery)
    witnesses = [e["reply"] for e in proof["exchanges"] if e["operator"] == "horus.deliver"]
    if len(witnesses) != 1 or proof.get("interrupted") or proof.get("suspended"):
        raise Withheld("missing terminal handoff")
    reply = (folder/"refs"/witnesses[0]).read_bytes()
    if digest(reply) != witnesses[0] or json.loads(reply)["value"] != delivered or not delivered.get("files"):
        raise Withheld("changed recipient")
    target = (folder/"delivery").resolve()
    for name, expected in delivered["files"].items():
        path = (target/name).resolve()
        if not path.is_relative_to(target) or digest(path.read_bytes()) != expected:
            raise Withheld("changed delivery")
    qualification = folder/"qualification.json"
    if qualification.exists() != (disposition == "qualification"):
        raise Withheld("wrong disposition")
    if qualification.exists():
        result = json.loads(qualification.read_bytes())
        if result.get("regression") != "PASS" or result.get("journal") != proof["last_line_sha256"]:
            raise Withheld("unfinished qualification")
    seal = json.dumps(dict(root=board.receipt["root"], revision=board.receipt["revision"],
                           disposition=disposition, delivery=digest(delivery),
                           journal=digest((folder/"run.json").read_bytes())), sort_keys=True)
    _seal(board, seal)


def _seal(board, seal):
    with board.ledger._write():
        db = board.ledger._db
        if board.ledger.pending() or db.execute("SELECT seal FROM undertaking").fetchone()[0] not in (None,seal):
            raise Withheld("unresolved or conflicting settlement")
        db.execute("UPDATE undertaking SET seal=? WHERE seal IS NULL", (seal,))


def reconcile(work, root, occurrence, state, evidence, *, parent=None, **observed):
    """Accept independently established effects only for this root's pending IDs."""
    with closing(acquire(work, resume=True, parent=parent, _repair=True)) as board:
        if root != board.receipt["root"] or occurrence not in board.ledger.pending():
            raise Withheld("foreign or settled occurrence")
        board.ledger.reconcile(occurrence, state, evidence, **observed)


def abandon(work, root, reason, *, parent=None):
    if not reason:
        raise Withheld("explicit owner disposition required")
    with closing(acquire(work, resume=True, parent=parent)) as board:
        if root != board.receipt["root"]:
            raise Withheld("foreign undertaking")
        _seal(board, json.dumps(dict(root=root, revision=board.receipt["revision"],
                                     disposition="abandoned", reason=reason), sort_keys=True))


def handoff(work, expected, reader):
    """Explicit final Workshop acceptance. A draft alone keeps the board open."""
    from audit_session import audit
    folder = Path(work)
    if set(expected) != {"root", "draft"}:
        raise Withheld("require root and draft digest")
    with closing(acquire(folder, resume=True)) as board:
        state = json.loads((folder/"run.json").read_bytes())
        if state.get("suspended") or state.get("active") or state.get("deferred"):
            raise Withheld("unfinished Workshop")
        proof = audit(folder)
        if proof.get("interrupted") or proof.get("suspended") or not proof["exchanges"]:
            raise Withheld("no final draft")
        last = proof["exchanges"][-1]
        raw = (folder/"refs"/last["reply"]).read_bytes()
        draft = (folder/"draft.md").read_bytes()
        reply = json.loads(raw)
        if (digest(raw) != last["reply"] or reply["continuation"] != "draft"
                or reply["value"]["draft"].encode() != draft):
            raise Withheld("unbound draft")
        actual = dict(root=board.receipt["root"], draft=digest(draft))
        db = board.ledger._db

        def consume(value):
            # Claim before the reader. A crash must never silently replay it.
            with board.ledger._write():
                db.execute("CREATE TABLE final_reader (ticket TEXT)")
                db.execute("INSERT INTO final_reader VALUES(?)", (last["ticket"],))
            return reader(draft)

        result = board.checkpoint("delivery", board.receipt["revision"], expected, actual,
                                  consume, ticket=last["ticket"])
        seal = dict(actual, disposition="workshop", revision=board.receipt["revision"],
                    journal=proof["last_line_sha256"])
        _seal(board, json.dumps(seal, sort_keys=True))
        return result


def compare(left, right, premise, payloads, key):
    """Explicit cross-root comparison with independent scope witnesses."""
    if not premise or canonical(left) == canonical(right):
        raise ValueError("select distinct roots and a premise")
    with closing(select(left)) as a, closing(select(right)) as b:
        roots = [x.receipt["root"] for x in (a, b)]
        graphs = [x.graph.project(x.events()) for x in (a, b)]
        scopes = [x.graph.match_scope(x.ledger, g, premise, payloads[r], key)
                  for x, g, r in zip((a, b), graphs, roots)]
        return dict(roots=roots, result=a.graph.compare(*graphs, scopes=scopes))
