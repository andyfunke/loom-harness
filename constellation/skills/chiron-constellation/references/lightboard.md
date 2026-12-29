# Lightboard on Horus

[Lightboard](https://github.com/andyfunke/lightboard/tree/45be861861aef4468141c56b633dfc451efb2473) owns a separate SQLite journal. Chiron still binds Horus to the registered operator. Inside that call the dispatcher supplies the current ticket, revision and phase to a local Lightboard scope. Native occurrence counts, receipts, retries and completion predicates remain under Horus. A decision may withhold an action before its handler starts.

## Attach

Use a trusted checkout of the linked revision. Set LIGHTBOARD_ROOT to its absolute directory and CONSTELLATION_LIGHTBOARD to an absolute private storage prefix (one database per workspace under PREFIX.d). Run the usual Workshop or Genesis command. Both workers and host must agree on paths within the executing OS. Windows paths and WSL paths differ.

For a local checkout you can instead clone the pinned revision at `runs/lightboard` and create an empty `runs/lightboard.enabled` marker. Each undertaking receives a random root in its private `lightboard.json` and a separate journal in a sibling `.lightboards` directory. Remove the marker to detach. Setting CONSTELLATION_LIGHTBOARD to `off` disables automatic attachment for a process. The loader verifies the bytes of the external Host and Ledger before execution. Changed or missing bytes under an active attachment stop the operation. Detached operation needs no Lightboard install.

## Ownership and settlement

A session locates a live occurrence. It cannot select a graph. Keep the original
workspace, receipt and private store together. Use the same storage configuration
to resume. A missing or mismatched receipt, conflicting writer or unresolved
attempt holds continuation. Preview and launch share the verified composition.
The private store may contain the full specification. Keep it out of exports.

Use `lightboard_store.select(work)` for a read-only snapshot. Close it after use.
Compare two selected roots with `compare(left, right, premise, payloads, key)`
using the pinned graph's scope witnesses. Private operations without verifiable
correspondence remain incomparable. No automatic historical migration is safe.

An ask, draft, handle close or interruption keeps the undertaking open.
For a separately commissioned final Workshop draft the host may call
`handoff(work, {"root": root, "draft": approved_sha256}, reader)` once.
The reader receives bytes. Construction requires its own approval.
Genesis and maintenance verify Horus delivery and file hashes before sealing.
Qualification stays separate from release. An owner can explicitly call
`abandon(work, root, reason)` for unresolved work with no pending effects.
Use `reconcile` with independent effect evidence for interrupted ledger actions.
Never replay a producer or infer an outcome from a missing receipt.

## What the attachment observes

* Workshop reply and review callbacks on attached Horus tickets, including retries.
* JSON transport handoffs to the line host and Genesis inbox requests. Consumption records the immediate transport reader, never a later product effect.
* The Genesis plan before manifest construction. Set LIGHTBOARD_REQUIRED from the commissioning host. The registered builder can supply `python.local`. A different required capability holds before composition. The default is the selected local Python host. This cannot infer the intended runtime from a prompt.
* To bind a separately approved plan, supply LIGHTBOARD_PLAN_SHA256 from outside the plan. Use SHA-256 of the UTF-8 representation from `json.dumps(plan, ensure_ascii=False, separators=(',', ':'), allow_nan=False)` in its original key order. Do not derive permission from an untrusted candidate. Without this setting there is no independent plan digest check.
* Additional host actions explicitly registered and invoked through the interface below. Native bookkeeping and the board's own bookkeeping are outside this population.

## Embed a host action

With the Constellation scripts directory on the trusted Python import path, configure the board before handing it to `dispatch.bind(..., lightboard=board)` or `workshop.start(..., lightboard=board)`.

```python
import lightboard_link as link

board = link.Board(lightboard_root, private_database)
def inspect_text(text):
    return len(text.splitlines())
board.register("count-lines", "inspect", inspect_text, grant=True)

# Inside a bound actor on the same context
count = link.action("count-lines", text, required="inspect")
```

Use a host-owned Python function. For an unresolved choice use `grant="counsel"` and supply an actual Lovelace reply provider as `Board(..., counsel=provider)`. A missing or conflicting decision withholds the operation. If a consumer is available, pass it as `reader=` to record actual callback application. Query `board.occurrences(ticket, phase)` to join the local observations to Horus. Close the explicit board after the run. Never put a grant or handler in model-produced data.

## Coverage and recovery

This is mediation of the named boundaries. A client can have other capabilities. Independent shell commands, arbitrary subprocesses inside a trusted callback, detached sessions, background work outside the current context and prior bootstrap actions are unobserved. Reader verification, replay and reconciliation use the standalone journal. Preserve incomplete attempts and inspect real effects before retry. Sensitive content can reach the bound handler. Keep the database local and do not publish it.

Run `python skills/chiron-constellation/scripts/lightboard_link.py --work WORKSPACE new-directory` from the attached checkout to project each requesting actor onto its requested activity. The standalone Lightboard CLI offers the complementary host-to-journal view. Import the legend and exchange CSV together in Atlas. Public actor and operation names resolve locally. Other identities stay opaque. The graph retains separate provenance. Lightboard import does not manufacture native receipts.

For short worker deadlines in WSL keep the database on the Linux filesystem. Each proposed, authorized, attempted, returned and consumed transition requires durable storage. Latency on a mounted Windows volume can affect a timing-sensitive test.

## Active rail only

Install the adapter once for the Codex user. The installed hook resolves the
Codex session before opening any board. No active binding means no action and
no history import. Historical instance and user databases remain untouched. Diagnostics run in memory and expire on exit.

The default attachment reads the installed universe and CODEX_THREAD_ID.
An embedding host with an explicit board calls board.attach(instance, session)
before passing it to dispatch.bind or workshop.start. Use a dedicated private
database per undertaking. The first attachment fixes its owner. Keep the host
and the adapter in the same user and OS environment.

During each Horus invocation the host publishes an authenticated local pipe
for the session and removes it on return. The host retains the commission,
revision, ticket, operator, grants and counsel. A second live owner of the
same session is withheld. An abandoned binding also withholds actions.
After an interruption reconcile the active caller and possible prior effects
before retiring the stale binding in CODEX_HOME/lightboard/active. Protect
this directory as private runtime state. This boundary assumes a trusted
local host and a trusted user account.

For an independently authorized supporting call the host can issue an exact
single-use grant inside the occurrence.

```python
import rail_activity as rail
rail.allow("Bash", {"command":"git status --short"}, approved_cwd,
           reason="inspect the commissioned repository before editing")
```

The operation, input, working directory and worker identity must agree.
For a subagent sharing a session, bind agent= to its actual agent ID.
A separate worker session needs its own host binding to the same instance.
A missing grant goes through Chiron with the board's Lovelace counsel.
Absent counsel holds the call. Return the intelligence to its current
instruction on a denial. An admitted proposal never overrides native Codex
permissions. Hook returns are observations. The admission reader is distinct
from a product recipient.

For specifications, delegation and settlement handoffs call
rail.commit(phase, expected, proposed, reader) in the host. Supply commitments
independently from the owner or registered procedure. A mismatched proposal is
held before reader invocation. The caller must supply a corrected handoff or
obtain independent recovery evidence. No natural language intent is inferred.
The hook does not cover work between invocations, unrelated processes, or
clients without active trusted hook support.

## Codex intake

Run `python skills/chiron-constellation/scripts/lightboard_hook.py config` to
generate a project hooks.json for this machine. Merge its arrays with any existing
hooks and review them in Codex. Remove these entries before detaching.
Run `python skills/chiron-constellation/scripts/lightboard_link.py --audit --work WORKSPACE` for paired calls, holds, anomalies and pending
or unmatched IDs. Pipe newline-delimited App Server notifications or OTLP JSON
log exports into `ingest`. Those streams require a separate host connection.
Local hooks leave native permission decisions intact. Duplicate pre-calls are
denied. Sensor events never establish consumption. Hosted tools, interactive
input, hook failures and uninstrumented descendants can escape observation.

## Ada and handoffs

Each attached dispatch compares the selected action with the proposed handoff
and records Chiron admission as its immediate reader. For structured decisions
call board.checkpoint(phase, revision, expected, actual, reader) using independent
host commitments. Before a Workshop exchange use board.expect(revision,
operation, request, commitments) for additional required reply fields.
Ticket matching applies automatically. Prose equivalence needs a host judgment.

On a divergent Workshop reply the board preserves the superseded return and
opens a rescue child. A trusted host can bind Board(Ã¢â‚¬Â¦, lookup=lookup,
counsel=counsel). The lookup receives a query with binding, occurrence, ticket,
operation and revision. Return a dict containing the same binding, independently
verified evidence and the original reply. The host must authenticate this
receipt independently. Missing proof holds the exchange. Counsel can withhold
restoration. The ledger reserves one recovery per binding even across restarts.
Reconcile interruptions before further action. No rescue repeats the producer.

## User-wide Codex installation

With the pinned Lightboard checkout in runs/lightboard, run
`python -B skills/chiron-constellation/scripts/install_lightboard.py`.
This copies the adapter, register, governor and verified Lightboard modules
to CODEX_HOME/lightboard. It backs up existing user hooks before merging.
Review the new User entries in Codex Settings â†’ Hooks. Remove redundant project
entries after comparing their definitions. Review the local adapter on update.
Diagnostic data is separate from all instance ledgers.

To reconcile a local session, run the following from CODEX_HOME.

```text
python -I -B lightboard/adapter/scripts/lightboard_hook.py sync --user-board --session SESSION_UUID
```

Explicit sync reads complete lines of the corresponding local rollout.
The reader projects occurrence IDs to keyed references and keeps event classes.
It skips reasoning, does not retain messages, arguments or outputs, and never
executes log content. Records without a reliable identity use their file offset.
A rollout notification is evidence of observation only. The matched_pre count
requires a native pre-hook with that exact call ID. Nested process effects and
semantic changes require additional host evidence. No telemetry exporter,
network listener or background service is enabled by this installer.

## Central Codex observations

Run the installed adapter from PowerShell with an explicit session and trusted
Codex executable. This reads local history without resuming or steering a turn.

```powershell
$adapter = Join-Path $HOME '.codex/lightboard/adapter/scripts/lightboard_hook.py'
python -I -B $adapter pipeline --user-board --session $env:CODEX_THREAD_ID --app-server (Get-Command codex).Source --follow 30
```

Omit --follow to take one sample. The rollout reader projects saved IDs for
the whole thread. The App Server snapshot reads the latest turn at the start
and end, retaining item IDs as keyed references and item classes only.
Runtime sampling reads the local logs_2.sqlite diagnostic cache in read-only
mode. Its format and retention are implementation details. A missing or rolled
cache can leave gaps. Only matching threads and named metadata are projected.
Automatic hook dispatch does not sample this cache.

The pipeline report separates local_otel events, runtime metadata, app items
and otel exports. Counts can overlap. Exact thread and call IDs link witnesses.
The App Server and rollout may share the same underlying history. Correlation
alone cannot establish authority, semantic fidelity or a child process effect.
The sensor path never executes an instruction or retries a producer.

### OTLP/HTTP JSON

For an explicitly configured exporter set LIGHTBOARD_OTLP_TOKEN to a private
random ASCII value of at least 32 characters in the collector environment.
Run `python -I -B $adapter collect --user-board --port 4318` in the foreground.
Use the loopback endpoint `http://127.0.0.1:4318/v1/logs`, JSON protocol and
the matching x-lightboard-token header. Stop the collector with Ctrl+C.
The receiver accepts uncompressed batches up to 4 MiB. Use one collector
per port. No exporter, background service or remote forwarding is configured
by installation. Keep prompt and response capture disabled.

The ingest command also reads one JSON export or App Server notification per
line from standard input. Supported OTLP records require an event name,
timestamp and conversation identity. Unsupported event names are ignored.
Never treat missing telemetry as a successful run.
