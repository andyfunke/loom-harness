"""Refresh Loom's vendored Constellation at build time only."""
import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
import uuid
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DEST = ROOT / "constellation"
REMOTE = "https://github.com/andyfunke/constellation.git"
PIN = "revision.txt"
MANAGED = ("skills", "package", "recovery", PIN)
SKILL = Path("skills/chiron-constellation")
PYTHON = [sys.executable, "-E", "-s", "-B", "-X", "utf8"]


def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args], timeout=120)


def verify(root):
    scripts = root / SKILL / "scripts"
    subprocess.run([*PYTHON, "-c",
                    "import dispatch,sys; print('Verified',len(dispatch.verify(sys.argv[1])),'modules')",
                    str(root / "package")], cwd=scripts, check=True)


def clean_destination():
    paths = ["constellation/" + name for name in MANAGED]
    changes = git(ROOT, "status", "--porcelain", "--untracked-files=all", "--ignored", "--", *paths)
    if changes:
        raise ValueError("Save local payload changes before updating:\n" + changes.decode())


def replace(candidate, backup):
    backup.mkdir()
    moved, installed = [], []
    try:
        for name in MANAGED:
            if (DEST / name).exists():
                (DEST / name).rename(backup / name)
                moved.append(name)
            (candidate / name).rename(DEST / name)
            installed.append(name)
        verify(DEST)
    except BaseException:
        for name in reversed(installed):
            (DEST / name).rename(candidate / name)
        for name in reversed(moved):
            (backup / name).rename(DEST / name)
        raise
    shutil.rmtree(backup)


@contextmanager
def staging_directory():
    # Normal mkdir inherits workspace ACLs on Windows. TemporaryDirectory
    # would leave renamed files accessible only to the updating account.
    folder = DEST / (".stage-" + uuid.uuid4().hex)
    folder.mkdir()
    try:
        yield folder
    finally:
        shutil.rmtree(folder)


def stage(source, package, revision):
    if git(source, "rev-parse", "HEAD").decode().strip() != revision:
        raise ValueError("Incorrect payload base")
    if git(source, "status", "--porcelain", "--", "skills", "recovery"):
        raise ValueError("Changed payload sources")
    with staging_directory() as candidate:
        for path in git(source, "ls-files", "skills", "recovery").decode().splitlines():
            target = candidate / path
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source / path, target)
        lock = json.loads((candidate / SKILL / "references/constellation-lock.json").read_bytes())
        for module in lock["skills"].values():
            for row in module["files"].values():
                path = Path(row["path"])
                if path.anchor or ".." in path.parts or path.parts[:2] != ("references", "patrons"):
                    raise ValueError(path)
                data = (package / path).read_bytes()
                if hashlib.sha256(data).hexdigest() != row["sha256"]:
                    raise ValueError(path)
                target = candidate / "package" / path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
        (candidate / PIN).write_text(revision + "\n", encoding="ascii", newline="")
        verify(candidate)
        clean_destination()
        # Outside the temporary directory so an interrupted rollback keeps the originals.
        replace(candidate, ROOT / ".previous-constellation")
        print("Installed", revision)


def update(ref):
    clean_destination()
    with tempfile.TemporaryDirectory(prefix="loom-") as folder:
        source = Path(folder)
        git(source, "init", "-q")
        git(source, "-c", "credential.interactive=false", "fetch", "-q", "--depth=1", REMOTE, ref)
        revision = git(source, "rev-parse", "FETCH_HEAD").decode().strip()
        if ref != "refs/heads/main" and ref != revision:
            raise ValueError("Unexpected GitHub revision")
        print("Constellation", revision, flush=True)
        git(source, "-c", "core.autocrlf=false", "checkout", "-q", "--detach", revision)
        subprocess.run([*PYTHON, "recovery/materialize.py"], cwd=source, check=True)
        stage(source, source / "runs/package", revision)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--update", action="store_true", help="fetch current GitHub main and its locked modules")
    mode.add_argument("--restore", action="store_true", help="fetch the recorded revision and modules")
    mode.add_argument("--verify", action="store_true", help="check the local package offline")
    parser.add_argument("local", nargs="*", type=Path, metavar="PATH")
    args = parser.parse_args()
    if args.local and (args.update or args.restore or args.verify):
        parser.error("choose a mode or supply CHECKOUT PACKAGE")
    if args.update:
        update("refs/heads/main")
    elif args.verify:
        verify(DEST)
    elif args.restore or len(args.local) == 2:
        pin = (DEST / PIN).read_text(encoding="ascii").strip()
        if not re.fullmatch("[0-9a-f]{40}", pin):
            parser.error("invalid recorded revision")
        if args.restore:
            update(pin)
        else:
            stage(*args.local, pin)
    else:
        parser.error("use --update, --restore, --verify or CHECKOUT PACKAGE")
