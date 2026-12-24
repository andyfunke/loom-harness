# Chiron Atlas telemetry

Open index.html locally. Choose Telemetry and load the JSON output of the collector. The snapshot remains in the tab. Search by ticket, source, run, failure disposition or actor. Expand a record to see its source and original fields. Locate on map is available for matching station IDs. Escape returns to Overview.

Run Python 3.10+ from this directory. Keep the output outside the session and private. It may contain sensitive operator data. No dependencies or network access are required.

```
python collect.py /path/to/session --output atlas-snapshot.json
python collect.py /path/to/session --output atlas-snapshot.json --watch 5
python test_collect.py
```

Watch rewrites the latest snapshot atomically. Reload the file in Telemetry to see updates. This is a read-only collector with no emitter installation or automatic browser streaming. Source databases remain authoritative. Reading multiple sources is not a single coordinated transaction.

## Sources relative to one session

| Input | Parsed records |
|---|---|
| CanaryBox.json | Horus invocation ledger, history, active workers, spend, gate failures, retries, repairs, findings, AST references and other state keys |
| .chiron/ledgers.sqlite | Session, event payloads, revisions, conflicts and relations. All kinds retained |
| canary.sqlite, canary/canary.sqlite or .chiron/canary/canary.sqlite | Registry context, placement revisions, attempts, expected placements, reads, qualifications, conflicts and delivery outbox |
| events.jsonl | One object per line with kind, type or event |
| report-canary-matrix.json | Placement array or rows, including missing and transport-only observations |
| .chiron/reports/*.json | Derived report objects, including observer coverage where supplied |

## Interpretation

The JSON envelope uses chiron.atlas.snapshot/v1. Each record has a source, path, location, kind, run, node, phase, status, observed_at and record. Unknown fields remain null or absent. Preserve source distinctions. An invocation, report and raw event may refer to the same work. Never sum them as independent executions. Raw binary evidence stays at its origin. Other Supergit object bodies, separate receipt directories and arbitrary external telemetry providers are not ingested.

The inspector lists missing, empty and unreadable inputs, detected conflicts, pending delivery, malformed rows and unseen event names. A seen name can have invalid fields. A missing event can reflect a branch that never ran. A read source does not prove completeness or qualification. Inference counters describe field availability per record, not unique calls. Unmapped nodes use exact IDs plus explicit Canary stage associations. They are not inferred from names alone.

The full rail contract in rail.json matches the prototype's bb295b5 metadata and chiron-constellation c5a3496. Tested with fixture records produced by Horus chiron-ledgers 1456ee6 and Canary 7a5ff87, plus synthetic host, journal and matrix cases. No production evidence is bundled.

## Production acceptance still required

Run a known commission through its real host. Compare independent dispatch and observer counts with each source by run, authority revision, epoch, occurrence, attempt and recipient. Require a producer mapping and a parseable sample for each applicable event and measurement. Account separately for unknowns, excluded branches with evidence, malformed rows, conflicts and undelivered records. Reconcile expected, actual and independently qualified reads with the matrix and trace failures to source receipts before claiming complete coverage.

## Visual I/O pipeline

Select a station in the atlas and choose I/O net. The default is canary.settle. The view draws the selected station, incoming and outgoing routes and context inputs directly from the embedded rail. Select a card to inspect its guard, type adapter, source JSON and endpoints. Choose either endpoint in the inspector to navigate. On small screens swipe the graph horizontally.

Choose an output to draft a connection. Targets are restricted to identical types or declared adapters. Guard choice, scope, multiplicity and safe execution still require review. White dashed lines preview drafts on the atlas. Undo removes the last addition. Save app creates another standalone copy containing the draft. Export JSON combines the original rail and draft connections. Refreshing an unsaved page loses drafts. The original circular diagram is pre-rendered and draft lines are generated separately. Editing source stations or executing a workflow is outside this version.

Run `python audit_net.py atlas-rail.json` on exported rails. The included net-audit.json covers the original rail. Review warnings, context-only inputs and outputs without a declared consumer. Feedback groups are sets of mutually reachable nodes, not proof that the guards allow any particular runtime loop.

## Numbered I/O

Use I/O register from Overview or the inspector menu. Search for a station, port ID, signal name, type or route. Select a port to trace its fixed links, check context and dynamic rules, then open the wiring diagram. Select I/O net from a station for its local diagram.

The register in io.json enumerates the reference revision. ports.csv and routes.csv flatten the port and fixed route lists. S13.I03 is the third input on station 13. S12.O01 is the first output on station 12. R018 connects those two ports within the same cut. DY01 through DY06 describe dynamic rules. D001 and later numbers identify local drafts.

IDs follow the one-based station, port and edge order of this revision. Preserve the node ID, port name, direction and revision when joining across releases. Context availability does not guarantee consumption. A port with no declared consumer can be a final output. Export I/O JSON from the register to include draft routes.

## Pattern scan and bidirectional tracing

Open Telemetry and choose **Try sample trace**. The sample is synthetic. Loading a collector snapshot or an inference report starts a local scan. Select **Trace both directions** or **Trace inference through AST** to inspect evidence. Reduced-motion mode uses stationary highlights.

The circular map projects execution steps onto their station IDs. A station can represent several distinct steps. Open the step records in the inspector for the four coordinates used here.

1. Execution step and operator
2. Versioned input or output artifact
3. Run and attempt or occurrence
4. Diagnostic file, line and column or Canary producer, consumer and site

The trace follows explicit parent references and unique writers of exact artifact revisions in both directions. It visits each step once per starting point per direction, including cycles. Coral identifies direct matches. Gold indicates common ancestors, common descendants or steps reachable in both directions. Solid paths indicate a unique possible rail connection. Dashed paths represent AST links without a unique fixed route. The graph does not prove that a particular guard fired or a common ancestor caused the fault.

### Record requirements

The collector resolves CanaryBox.json ast entries from ast/objects using the pinned Legis text revision format. It flags missing or altered nodes. The host AST records execution steps, not the language compiler's syntax tree. Include compiler diagnostics in diagnostics.jsonl, one JSON object per line, or use compiler.diagnostic events. Example:

```json
{"run":"r1","step":"r1/build#2","code":"TS2322","file":"src/reader.ts","line":41,"column":9,"message":"Type mismatch"}
```

Link an inference call or observation with step or ast_ref. A Canary consumer matching a step, or a recorded ticket with one unambiguous address and attempt, can also resolve it. Use the same run ID and explicit call_id or occurrence_key when linking a Canary observation to an inference. No matching by timestamp proximity. A published matrix takes precedence. Without one the read-only registry adapter uses the pinned Canary matrix rules with default state and latest attempts. External worker decisions may be absent. The adapter is derived from andyfunke/canary at 7a5ff87.

### Review thresholds

* Two distinct coordinates with the same compiler code or Canary disposition in a run form a recurring finding. Single observations remain unexplained. Repeated three-step operator sequences and multi-parent combinations are candidates for inspection.
* Three calls sharing a six-word sequence or ordered pair of tools trigger an inference suggestion. Optional externally recorded input_text, output_text, prompt, response and tool_calls are supported. Ordinary ledgers may supply counters only. Omitted content cannot be analyzed.
* Per run, compare stage, model, provider, side and generation phase. Flag two or more failures at an elevated rate, two or more linked Canary discrepancies or a median at least twice the remainder with at least three measured calls on each side. Report calls are secondary to direct ledger records. Conflicting terminal observations are excluded. These are exploratory comparisons without controls for workload or multiple comparisons.
* Suggestions are local, deterministic and advisory. They never authorize repair or modify the graph. No remote model is invoked.

Run `node test_patterns.js` and `python test_ast.py` from this folder for regression checks.

### Permute and Ariadne

Open Telemetry → Try sample trace → Permute on the compiler finding, or select an atlas station with recorded attempts. Pick an attempt and set the related flag, shared path and direction filters.

* Janus compares the target with related flags.
* Hecate ↑ expands the selected upstream and downstream paths.
* Hecate ↓ reduces the graph by one pass, retaining ordered intermediate coordinates.
* Megistus >< repeats reduction to a fixed point. Permute runs the full sequence.

Module download requires matching forward and reverse links on the selected graph and no unresolved graph references. The JavaScript module exposes verify, walk and project. The caller supplies station handlers. Link verification does not prove source code equivalence.

Ariadne runs only on a manual click for a selected attempt. It shows local witnesses and upstream references and exports an audit request. No host actor is called, no ruling is issued and no code is changed. The sample is synthetic.

Run the graph tests with `node atlas/test_permute.js` from the parent directory.

### Four clades

The opening view uses four primary station roles. Red Operation runs or checks a step. Yellow Transformation builds or changes an artifact. Green Permutation selects or redirects work. Blue Interpolation connects evidence. These assignments are an Atlas presentation choice. The rail and its execution contracts are unchanged.

Select a card to follow routes, inspect port mappings, reorder routes by receiver, or enumerate two-step paths. The Permutation card changes list order. The separate Permute operator analyzes a recorded graph. Interpolation joins links at a shared station without evaluating guards. A path in the grid does not establish runtime execution.

Choose a row for the source, a column for the destination, or a cell for both. Click again to remove a filter. The matrix counts paths before the row and column filters. Pin a station or choose a god to restrict paths to those touching it. The I/O register opens on participating stations. Telemetry record filtering uses resolved station coordinates and keeps unassigned records available under All clades. The audit and recommendation engines retain the full snapshot.

Run `node atlas/test_clades.js` from the parent directory to check the station partition and route coverage.

### I/O manifest and host adapter

See [ADAPTER.md](ADAPTER.md) for the versioned manifest, host projection rules, sample JSONL and offline route adapter. Load adapter.snapshot.json in Telemetry for a ready-made synthetic example. Run node build_manifest.js to regenerate the manifest and embedded schema and node build_manifest.js --check to check for drift.
