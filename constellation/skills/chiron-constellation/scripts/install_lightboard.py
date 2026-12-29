"""Install the pinned adapter for this Codex user. Leave trust to Codex."""
from pathlib import Path
import json
import os
import shutil
import sys
import subprocess
import shlex
import time
import lightboard_hook as hook
import lightboard_link as link


def install():
    home = Path(os.environ.get("CODEX_HOME") or Path.home()/".codex").resolve()
    target = home/"lightboard"
    source = Path(__file__).resolve().parent
    board = source.parents[2]/"runs/lightboard"
    for name in link.PINS:
        link._load(board,name)
    local = target/"adapter"
    scripts = local/"scripts"
    scripts.mkdir(parents=True,exist_ok=True)
    for name in ["rail_activity.py","lightboard_hook.py","lightboard_rollout.py","lightboard_pipeline.py","lightboard_link.py",
                 "chiron.py","governor.py","governer.pin","../references/universe-template.json",
                 "../references/constellation-lock.json"]:
        dest = scripts/name
        dest.parent.mkdir(exist_ok=True)
        shutil.copyfile(source/name,dest)
    lib = target/"lightboard"
    lib.mkdir(exist_ok=True)
    for name in link.PINS:
        shutil.copyfile(board/"lightboard"/(name+".py"),lib/(name+".py"))
    # This adapter only forwards live occurrences.
    command = [sys.executable,"-I","-B",str(scripts/"lightboard_hook.py"),"hook","--user-board"]
    line = subprocess.list2cmdline(command) if os.name=="nt" else shlex.join(command)
    config = home/"hooks.json"
    data = json.loads(config.read_text(encoding="utf-8-sig")) if config.exists() else {}
    hooks = data.setdefault("hooks",{})
    for name in hook.config()["hooks"]:
        row = {"hooks":[{"type":"command","command":line}]}
        entries = hooks.setdefault(name,[])
        if row not in entries:
            entries.append(row)
    if config.exists():
        shutil.copyfile(config,target/("before-"+str(time.time_ns())+".json"))
    temp = target/"hooks.new"
    temp.write_text(json.dumps(data,indent=2,ensure_ascii=False),encoding="utf8")
    temp.replace(config)
    print("Installed",scripts,"Review the user hooks in Codex.")


if __name__=="__main__":
    install()
