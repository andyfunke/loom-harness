"""Codex command hook and local event-stream reader. No network or tool executor."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

if __name__=="__main__" and sys.flags.isolated:
    sys.path.insert(0,str(Path(__file__).resolve().parent))
import lightboard_link as link
import lightboard_rollout as rollout
import lightboard_pipeline as pipeline
import sqlite3


def config():
    command = subprocess.list2cmdline([sys.executable, "-B", str(Path(__file__).resolve()), "hook"])
    if sys.platform != "win32":
        import shlex
        command = shlex.join([sys.executable, "-B", str(Path(__file__).resolve()), "hook"])
    names = ("SessionStart UserPromptSubmit PreToolUse PostToolUse PermissionRequest "
             "SubagentStart SubagentStop PreCompact PostCompact Stop SessionEnd")
    # Omitting matcher receives every supported occurrence of the event.
    return {"hooks":{event:[{"hooks":[{"type":"command","command":command}]}]
                     for event in names.split()}}


def handle(data):
    import rail_activity
    if rail_activity.forward(data):
        return {}
    event = data.get("hook_event_name","PreToolUse")
    output = refusal(event)
    if event=="PreToolUse":
        output["hookSpecificOutput"]["permissionDecisionReason"] = (
            "Lightboard withheld this action. Return to the active Horus instruction "
            "and resolve the missing or changed authority before retrying.")
    return output


def refusal(event):
    reason = "Lightboard could not bind this occurrence. Check the local audit."
    if event == "PreToolUse":
        return {"hookSpecificOutput":{"hookEventName":event,"permissionDecision":"deny",
                                      "permissionDecisionReason":reason}}
    return {"systemMessage":reason}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("config","hook","ingest","audit","sync","pipeline","collect"))
    parser.add_argument("--user-board", action="store_true")
    parser.add_argument("--session")
    parser.add_argument("--port",type=int,default=4318)
    parser.add_argument("--follow",type=int,default=0,help="seconds to sample local streams")
    parser.add_argument("--app-server",type=Path)
    args = parser.parse_args()
    mode = args.mode
    if mode=="config":
        print(json.dumps(config(),indent=2))
        return
    board = None
    event = "PreToolUse"
    try:
        if mode=="hook":
            data = json.load(sys.stdin.buffer)
            event = data["hook_event_name"]
            print(json.dumps(handle(data)))
            return
        if mode == "audit":
            parser.error("use lightboard_link.py --audit --work WORKSPACE in the owning instance")
        # Unattributed sensor data never enters a commission.
        root = Path(__file__).resolve().parents[2] if args.user_board else Path(__file__).resolve().parents[3]/"runs/lightboard"
        board = link.Board(root, ":memory:")
        if mode=="collect":
            import os
            with pipeline.receiver(board,args.port,os.environ["LIGHTBOARD_OTLP_TOKEN"]) as server:
                server.serve_forever()
        elif mode=="pipeline":
            output = {"rollout":rollout.sync(board,args.session)}
            try:
                output["runtime"]=pipeline.local(board,args.session)
            except (sqlite3.Error,OSError):
                output["runtime"]="unavailable"
            if args.app_server:
                if not args.app_server.is_absolute():
                    raise ValueError("supply the trusted absolute Codex executable")
                output["app_added"]=pipeline.snapshot(board,args.session,str(args.app_server))
            if args.follow:
                import time
                end=time.monotonic()+args.follow
                while time.monotonic()<end:
                    time.sleep(2)
                    rollout.sync(board,args.session)
                    pipeline.local(board,args.session)
                output["rollout"]=rollout.sync(board,args.session)
                if args.app_server:
                    output["app_added"]+=pipeline.snapshot(board,args.session,str(args.app_server))
            output["report"]=pipeline.report(board,args.session)
        elif mode=="sync":
            output = rollout.sync(board,args.session)
        else:
            if mode=="ingest":
                for line in sys.stdin.buffer:
                    pipeline.ingest(board,json.loads(line))
            output = board.monitor.audit()
    except Exception:
        if mode!="hook":
            raise
        output = refusal(event)
    finally:
        if board:
            board.close()
    print(json.dumps(output))


if __name__=="__main__":
    main()
