# Throughway 01 · Cursor execution plan

**Deliver one observable Loom build that another person can inspect offline in Atlas.** Build the inspection path in Loom's private working tree. Keep the existing Atlas interface. No production deployment, public repository, remote model, new Via core surface, or changes to engine decisions. This is an implementation assignment. Continue through the gates, reporting only earned results.

## 0 · Establish the workspace

The folder containing this file belongs at `loom-harness/throughway/`, beside `chat/`. It supplies the full Atlas development HTML, reference validator, pinned rail, baseline tests and five new contract tests. The public demo ZIP omits imports. Do not use that ZIP as source. Do not commit this handoff directory or duplicate source snapshots by default. Check repository instructions first. Preserve any uncommitted changes. Use a separate local branch or worktree from the reviewed baseline. Never reset an existing checkout.

| Pin | Expected value |
|---|---|
| GitHub | andyfunke/loom-harness, branch wire-1 |
| Reviewed Loom commit | a6a1db4e17a165d7c6e0a04552743dddee099d76 |
| Via ancestry recorded in SOURCE.md | 54eb64db8cb02c6dc936598316480ccf558b039a |
| Engine commit | 268f0c48540962cf535b1c8712e3d8015c94a543 |
| Rail SHA-256 | a3444dae25a8f0b61fd947dba6458b9434f09afd0c2354c831e14748672f206b |

Read SOURCE.md, chat/CONTRIBUTING.md, docs/EXTENDING.md, chat/docs/KEYS.md, chat/scripts/verify.js, chat/src/core/surface.json and throughway/atlas/ADAPTER.md. If wire-1 moved, compare to the pin and work in an isolated checkout of the pinned commit. If the pin is unavailable, document the actual delta and stop only the dependent integration. Do not substitute main or a Via branch.

Use Node 24, npm, a supported Electron desktop or virtual display, Python 3.10+, jsonschema 4.18+, Python Playwright and Chromium on PATH. The baseline browser script expects the executable name chromium. If necessary point the test launch at an installed Chromium executable. Use the project lockfile. Run from repo root, one command at a time.

~~~text
node throughway/preflight.cjs --initial
python -m unittest discover -s throughway/atlas -p "test_*.py"
python throughway/acceptance/baseline.py
npm --prefix chat ci
npm --prefix chat run verify
~~~

For Atlas-only work without the private repository, use `node throughway/preflight.cjs --initial --atlas-only`. Record baseline failures separately. The baseline script verifies the original app. Its cross-attempt match and restart 404 are known defects. Leave that reference unmodified. New tests must exercise the integrated implementation.

In chat/ run the two real engine proofs below only in a disposable test environment. The existing proof sets VIA_BOX=none. Use the bundled scripted fixture, isolated test data, no private source, no customer credentials and no paid provider. Keep production sandbox behavior unchanged. Use --engine DIR with both commands when a verified local engine is available. Otherwise the script downloads its pinned engine. Apply an external timeout of five minutes per proof and clean up owned child processes if stalled.

~~~text
node scripts/prove-wiring.js --keep
node scripts/prove-wiring.js --refuse --keep
~~~

Inspect actual status, positions, missing positions, file inventory, job/session and report counts. Exit zero alone is insufficient. Record whether the normal case reaches horus.deliver. A held or incomplete positive baseline is a delivery blocker, never an invitation to fake a writer. The refusal must be held without delivery. Continue independent adapter work against fixtures if infrastructure blocks these proofs.

## 1 · Freeze the interface and run the red tests

Keep new logic in `chat/src/main/throughway/`. Use CommonJS and built-in Node modules. Copy `throughway/acceptance/contract.test.cjs` unchanged to `chat/test/unit/throughway.test.js`. Run `node --test chat/test/unit/throughway.test.js` from root. The missing module is the expected initial failure. Implement `contract.js` with two named exports. The supplied tests are minimum cases. Add additional tests in separate files.

- `createBuffer({lag,idleMs})` returns push(event,nowMs), tick(nowMs), end(finalSeq) and missing(). The first three return arrays of newly released events. missing() returns inclusive decimal-string intervals. Sequence starts at 1. Use integer-safe comparison. Persist the applied cursor separately.
- `strictPair(produced,received)` accepts normalized, previously validated events from independent producer and recipient hooks. Require matching workspace, run, epoch, occurrence, attempt, rail_revision, route and source_revision. Every required value must exist and be valid. Require distinct event IDs, distinct producer identities, the exact two event kinds and direct parent reference. Fail closed on missing or ambiguous evidence. The predicate is necessary but does not itself validate a rail claim.
- Use one engine run, one stream and one durable sequence allocator. Keep three reads. `manifest()` returns protocol, run, revision, rail digest, allowed capabilities and expiry. `manifold()` returns the last visible checkpoint, durable head, both projections, tree, bindings, gaps and run status from one consistent read. `observe(after)` returns bounded batches strictly after the visible cursor. Initially use a local pull loop every 50 ms, no overlapping reads, up to 256 records per batch, with immediate catch-up while more are available. No server or network port. Reject a cursor from another run or grant. On stale cursors re-snapshot.
- Use `throughway.observation/v1`. Every stored observation carries workspace, run, seq, event_id, kind, producer, clock_domain, monotonic_ns, observed_at and parents. Use strings for nanoseconds and sequence. Bind the run to its engine and manifest pins. Attach epoch, occurrence, attempt, position, ticket reference and source_revision where known. Unknown facts remain absent and disqualify strict pairing. Separate model-call retries from execution attempts. Use stable IDs over retries. Numeric attempt starts at 1.
- Emit run.started, position.started, position.finished or position.failed, file.written, file.removed, check.observed, run.ended and integrity.gap as applicable. Run endings carry finished, held, stopped, failed or interrupted. Reserve route.produced and route.received for independently observed crossings. Store a complete validated atlas.adapter-event/v1 as a nested payload for such a crossing. Keep the strict v1 schema unchanged. Omit raw prompts, replies, API keys, absolute paths, environment variables, tool output and free-form error strings.

**Gate 1** — All five tests pass, plus missing identity, numeric ordering above 2^53, negative sequence, timestamp drift and empty stream cases. No guessed route or attempt.

## 2 · Add the journal before attaching the UI

Create `journal.js` and `project.js`. Use node:sqlite in the main process with an isolated per-run database inside the trusted runs directory, outside the sandbox's writable job folder. Do not change via.db. Enable WAL and synchronous FULL. Use a transaction for sequence allocation, normalized insert and durable head update. Enforce uniqueness of run + event ID and run + sequence. Compare canonical normalized event content on duplicate. Identical retries are no-ops. Conflicts preserve the original, create a durable integrity issue and prevent a complete verdict. Never expose raw database handles to renderers.

Use contiguous durable head H and displayed prefix D. Default lag 2 events, idle bound 100 ms measured with a monotonic clock. Release through max(D,H−2). On idle or clean end release through H. The holdback belongs in one projection only. Reconnect and initial snapshot must not skip ahead of the same frontier. A replayed event never increments throughput. Record rates over a one-second source-time window per clock domain. Label events/s, file effects/s, backlog and last update separately. Do not average across process restarts.

A crash after a commit must allow exact prefix replay. A crash before an effect record is durable can lose attribution. Reconcile surviving files and mark that span unknown. Never give a recovered file a fabricated producer. Bound out-of-order storage and resnapshot when exceeded. Persist terminal state. If the process dies with a running journal, verify the owner is gone before marking interrupted. On journal failure, report degraded coverage independently of the failed store. Never silently claim complete coverage. Do not change the runner outcome or block on a renderer. Measure append latency separately from UI delay.

**Gate 2** — Test duplicate and conflicting IDs across reopen, kill before and after commit, idle flush, missing final sequence, cancellation, late viewer and disconnected viewer. Demonstrate identical IDs and counts after recovery. Refuse a mismatched run cursor. Use fake clocks in unit tests.

## 3 · Observe Loom at the data source

| Existing file under chat/src/main/make | Required seam |
|---|---|
| runs.js · createRuns / start / finish | Open the journal before start. Pass an optional trusted observer through deps. Close exactly once after the runner outcome is known. Existing tell() and state.json remain compatible. |
| job.js · engineMode / handler | Assign an invocation ID before awaiting host(info). Capture safe frame coordinates and result status before onPosition reduces them. Preserve start, completion, stop and thrown error. Record a gap for any unobserved tool path that affects the pilot. |
| host.js · handle / model | Pass invocation context explicitly to code and fill hooks. Use independent model-attempt metadata. Only add a call-completion event if the UI displays token metrics. calls.jsonl at run end is insufficient for live metrics. |
| patrons/files.js · lowerCode.fill | Immediately after each successful writeInside, hash actual saved bytes in the trusted host path namespace. Publish root-relative logical path, digest, generation, invocation and epoch. Capture partial successes on multi-file failure. |
| patrons/files.js · epochJoin / epochQualify | Distinguish listing a file, reading its bytes and verifying it. Attach a digest to the exact content actually checked or mark it unverified. Reconcile additions, changes and removals against the prior inventory. |

Prefer narrow optional observer hooks in Loom-owned host code. Keep Via provider, panel, reader and runner port definitions unchanged. Never grant a sandbox extension filesystem access. Use the host's existing safe path conversions for Windows/WSL, normalize separators, reject absolute paths, traversal, symlinks leaving the run and ambiguous case collisions. Use workspace + run + epoch + logical path for file identity, generation and digest for a version. Record same-content writes without inventing a new content version. A scan identifies the latest state only.

The first trace is the scripted word-frequency build. Show `megistus.lower_code` as a substep of Atlas's code loop. Station `megistus.code` has multiple outgoing routes. A writer returning files cannot by itself establish R012. Only a validated qualified_crossing at S08.O01 → S09.I04 plus an independent matching recipient may light strict R012 flux. Otherwise show a file-to-invocation binding and a visible “Route unverified” label. Do not force the scripted case to traverse R012. Preserve unmatched events.

**Gate 3** — Demonstrate a file digest computed from actual generated bytes, a link back to one invocation and a reverse lookup. Verify refusal has no delivery, stop is terminal, and an exception in a viewer cannot change run outcome. Rerun both proofs and compare outcomes with baseline. Include a negative control that alters only attempt.

## 4 · Mount Atlas without replacing it

Copy the original `throughway/atlas/index.html` to `chat/src/throughway/atlas/index.html` once. Use that copy as the application source. Package its needed resources under chat/src so electron-builder includes them. Add a separate main-process window module and a single-purpose sandbox preload. Keep Python validators as test oracles. Use the baked manifest for live references. If implementing route validation in JS, match adapter.py and adapter.schema.json with shared valid and invalid fixtures. Until equivalent validation exists, keep route claims unbound.

Use a native Loom menu entry **Inspect in Atlas** for the active or last locally authorized run and **Open Atlas recording** for file selection. Show run identity, permission and expiry before attaching. For the pilot use a read-only 15-minute local grant and a separate explicit export choice. Never let the renderer choose arbitrary paths, run IDs or database queries. Keep the Via command registry and src/core/surface.json unchanged. Do not weaken guards or disguise an extension as an existing command. If the pinned repo requires an expanded public surface, leave that portion blocked and deliver the standalone observer proof.

Use a dedicated BrowserWindow with sandbox and contextIsolation on, nodeIntegration off, no remote content, and a separate ephemeral session. Deny navigation, popups and unrelated IPC. Scope every bridge operation to the verified sender, main frame, grant and expiry. Restrict the preexisting global 'via' handler to its proper trusted window before loading a second renderer. Never expose raw ipcRenderer. Bundle local assets only and constrain scripts using CSP. Treat labels and filenames as text. Do not start atlas/server.mjs, expose port 8731, download a model or persist private run state in browser history storage.

Add a single atomic render entry in the Atlas closure containing importReport, composition and fluxPairs. The existing two independent Atlas.report calls create mixed frames. For each checkpoint validate both snapshots, tree and bindings before swapping them together. Refresh the current view once, retaining selection, filters, scroll and zoom. A snapshot uses chiron.atlas.snapshot/v1 with captured_at, sources, records and issues. Never silently replace the current data with built-in samples. Keep the existing 82-pin tree available as **Construction source**. Render **Artifact** from generated folders and files, including an explicit empty state. Preserve source navigation, command box, Copy I/O and CSV. Restrict exports to allowed fields. Disable unavailable or unsafe operations with reasons. Keep case data out of persistent history.

Default to Artifact. Hover or keyboard focus links a file to its path. Selection illuminates its producing operation and relevant checks without changing universes. Selecting a producer highlights all outputs. Compose derives relations from the same checkpoint. Differentiate structural possibilities, correlated claims, confirmed receipts and missing evidence. Preserve legacy sample correlations as labeled candidates only. Apply strictPair to live records. Show the run, state, H, D, event rate, file rate and gaps. Coalesce repaints independently of ingestion.

**Gate 4** — Add an Electron Playwright test under chat/test/e2e modeled on run-window.spec.js. Test live growth, bidirectional selection, camera stability, window close and resume, disabled capabilities, expiry and cross-window IPC denial. Assert visible state and counts, not only screenshots. Test the integrated HTML against the nine Atlas suites using a temporary copy of the reference test folder with its index.html replaced by the integrated file. Keep the reference folder unchanged.

## 5 · Transfer one recording

Implement one UTF-8 JSON file with extension .throughway and schema throughway.recording/v1. A single JSON document avoids a ZIP dependency. Include manifest, visible checkpoint, terminal or partial state, normalized events through that checkpoint, file versions, bindings, gaps and view recipe. Include a SHA-256 digest over canonical payload bytes excluding the digest field. Use recursively sorted object keys and UTF-8 JSON without whitespace. Derive both projections with the same reducer on import. Integrity is not proof of origin.

Save through native file dialogs. Default-deny fields. Exclude raw content, absolute paths, endpoints, credentials, HTML and executable instructions. Limit pilot input to 16 MiB, 50,000 events and 32 levels of nesting. Reject oversize, malformed, unsupported, unsafe path, invalid digest, conflicting IDs and impossible references before changing the current view. Mark deliberately incomplete captures partial. Open offline under **Replay**, with no live subscription, network access or mutation. Show a clear diagnostic if a recording cannot be opened.

**Gate 5** — Reopen the file in a clean profile offline and compare ordered IDs, file digests, reverse links, totals, graph state and gaps. Tamper with one byte and demonstrate rejection. Verify with a second machine before declaring portability. A local profile test alone earns “profile replay verified”.

## 6 · Close out

Add a repeatable test command or script for each new check. Review the staged diff before updating generated artifacts. In chat/ run npm run keys for affected registered parts and npm run lock for intentional test additions. Review exactly what changed. Never regenerate the surface baseline, edit engine pins, remove tests or loosen checks to get green. Update SOURCE.md and regenerate root SHA256SUMS over tracked release files excluding itself using the existing format. Keep fixtures, credentials, runtime data, private reports and duplicate handoff files out of the release.

Run from root after implementation:

~~~text
node throughway/preflight.cjs
node --test chat/test/unit/throughway.test.js
npm --prefix chat run verify
~~~

Inspect chat/report.json. Require zero failures, skips and flakes. Run the two scripted proofs again and the integrated Atlas and replay checks. Package with npm --prefix chat run dist only on a supported target after green verification. Smoke-test the installed viewer offline. Record actual platform, unsigned status and untested platforms. No deployment, push, merge or publishing.

Report a compact table with each gate marked PASS, FAIL or BLOCKED, the command, observed result and evidence path. Include the base commit, changed files, redacted sample recording, positive and refusal screenshots, replay comparison, test report and open risks. Distinguish a scripted model from real inference. Never infer a pass from a process exit code or an absent test. Continue independent work after a blocked gate. Stop short of release for missing authority, a changed pin, lost evidence, false pairing, leaking credentials or failed replay.
