# Atlas I/O and adapter contract v1

This contract connects a host that observes rail traffic to the local Atlas inspector. It covers port compatibility, host projections and the transport of evidence. The reference adapter reads an offline batch. It neither invokes actors nor releases successors.

## Files and first run

| File | Purpose |
| --- | --- |
| io-manifest.json | Pinned rail, stations, clades, ports, routes, guards and conversions |
| adapter.schema.json | JSON Schema 2020-12 for one route observation |
| adapter.example.jsonl | Four synthetic producer returns, including two projections of one stalled frame |
| adapter.py | Structural validation, cross-reference checks and snapshot output |
| adapter.snapshot.json | Example output ready for Telemetry |
| build_manifest.js | Rebuild the manifest and embed the event schema in the standalone app |

From the atlas directory, use Python 3.10+ and jsonschema 4.18 or newer.

```sh
python -m pip install 'jsonschema>=4.18,<5'
python adapter.py adapter.example.jsonl > snapshot.json
python test_adapter.py
node build_manifest.js --check
```

Open index.html → Telemetry and select snapshot.json. Expand R082 and choose **Highlight route** to see the connection, or **Inspect R082** to review the source and destination. For the downloads, open **I/O register → I/O manifest & adapter contract**.

## Manifest identity

Use the pair of manifest revision and local ID for lookups. Station names are rail identities. S05 is an ordinal, S05.O03 is its third output and R082 names one directed route. Rebuild the manifest and update the event schema when the pinned rail changes. Ordinals may change between revisions. Keep the revision of the rail separate from the authority revision and the data revision of an individual attempt.

| Collection | Binding rule |
| --- | --- |
| stations | 33 stations with actor, entry, procedure, acceptance, failure and one primary clade |
| ports | 110 inputs and 75 outputs with direction, type, scope, cardinality, context and reverse links |
| routes | 104 fixed edges. Bind source and target IDs, guard, scope and adapter together. Parallel edges remain distinct. |
| adapters | Four allowed directed type projections. Each lists its route IDs. |
| dynamic | Six host-resolved rules. Null endpoints require runtime information. |
| rail | Event vocabulary, guard definitions, hooks, record envelope, recovery and continuation constraints |
| context_only | 42 inputs supplied by context without a declared route |
| unconsumed | Seven outputs lack a declared consumer. A host must decide whether each is terminal or needs wiring. |

Each station has one primary role in Operation, Transformation, Permutation or Interpolation. Routes carry both clades. The four-by-four matrix is a classification of potential links. It conveys no authority to run them. The I/O register exports the full manifest even when a filter is active. Saved drafts use D-prefixed IDs and remain outside the pinned adapter.

## Type adapter contract

The host resolves the route, checks the current scope and guard, and projects a pinned output revision into the declared target type. Preserve the original revision, caller, occurrence, attempt, authority, epoch and evidence. Unresolved identity or missing input data holds the projection. Never manufacture an inverse from a lossy projection. Reverse tracing follows the recorded source revision.

| ID | From → to | Required behavior | Fixed routes |
| --- | --- | --- | --- |
| identity | Equal types | Pass the same typed revision. Respect port cardinality and route scope. | 90 |
| A01 | JanusRuling → Evidence | Retain the pinned ruling as raw evidence. No authority is granted. | 2 |
| A02 | DefectReceipt → TerminalReceipt | Preserve raw terminal evidence from defect settlement. | 0 |
| A03 | ConvergenceFrame → ExecutionFrame | Project the frame for the same stalled occurrence and caller. | 6 |
| A04 | ConvergenceFrame → Evidence | Project current_observations for that same occurrence and caller. | 6 |

The rail defines projection semantics but supplies no complete payload schemas. Host implementations own the actual field projections. The Python adapter validates their reported bindings and retains references. It does not transform payloads or attest that the host performed a projection.

For example, R081 and R082 share megistus.testgen output S05.O03. R081 supplies the execution frame to S14.I01. R082 supplies evidence to S14.I02. Distinct event IDs retain both branches even when their revision and occurrence match.

## Observation protocol

Send one UTF-8 JSON object per line. One event describes one route at one phase. Use the schema for the exact value types and the manifest for the following relational constraints.

1. Set schema to atlas.adapter-event/v1 and revision to the pinned rail revision. The producer assigns a unique event_id within run. Keep the same ID only for a replay of the identical event.
2. Copy route, source_port, target_port, guard and adapter from the selected route. Report guard_result as pass, fail or unknown. A guard name alone does not establish its outcome.
3. Include the full rail envelope in record. Use node_id, module, procedure and actor from the producer station's id, entry, procedure and actor. recipient is the destination station ID. Use nonempty strings for run, epoch, occurrence and authority_revision. attempt is a positive integer in this profile. Use explicit revision arrays, even if empty. source_revision must appear in output_revision_refs.
4. Include caller and evidence_revision for A03 and A04. The evidence revision must occur in evidence_refs. Optional step and ast_ref identify the exact AST attempt. The adapter preserves these fields without inventing AST dependencies.
5. Preserve dispatch, return, consumption and qualification as separate observations with distinct IDs. Consumed and qualified require a passing guard and evidence. Excluded requires a failed guard with evidence. All other statuses use the rail vocabulary. The host independently verifies freshness, recipient, actual consumption, qualification and supporting evidence before releasing work.
6. This profile covers observations with a known source revision. Keep unbound failures, compiler diagnostics, Canary records and other telemetry in the existing collector snapshot format. Never invent a source revision to make a record fit.
7. A consumed or qualified event is refused with the issue attempt mismatch when the same batch holds returned events for the same run, route and occurrence and none of them has the same attempt. A batch that holds only the consumption is not checked; durable pairing across batches belongs to the host.

## Failure and replay

The CLI emits one chiron.atlas.snapshot/v1 document on standard output. Accepted rows have kind atlas.route and retain the input event under record. Invalid lines produce issues with one-based locations. Exit 0 means the batch has no issues. Exit 1 with a snapshot means inspect the issues before using partial results. File or dependency errors may prevent output entirely.

Within one batch the adapter retains the first valid event for each run and event_id, ignores exact replays and flags conflicting reuse. Durable replay protection across batches belongs to the host. Preserve raw evidence separately. Treat imported records as claims until independently verified.

Dynamic routes DY01–DY06 require host resolution. DY03 has a virtual terminal_node_receipt with no declared producer type. Its target is TerminalReceipt. Do not infer the source type or apply A02 without a declared binding. Drafts and unresolved dynamic routes are rejected by this fixed-route profile. Ariadne remains a manual read-only action.
