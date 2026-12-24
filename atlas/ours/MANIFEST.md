# Our side of the Atlas: manifest and adapter configs

Built 2026-12-24 against Chiron 46af56a, Horus e3a68b6, Legis c37508d. Nothing is wired and no repo was changed.
Updated for Chiron bb295b5. The rail text changed in five stations since 268f0c4; ports and routes did not (185 ports, 104 routes). Recordings and derived settings under sources and adapters were made at 268f0c4. The saved runs (`replay/`) and the frontend ledger (`io-ledger/`, also made at 268f0c4) are not included in this copy. Every item of the manifest has a hash key in `io-manifest.keys.json` (see `keys.py`).


## The manifest
At the first build the rail at 46af56a was byte-identical to the Atlas's pin (268f0c4). Now `io-manifest.json` is the reference Atlas built from the bb295b5 rail, and every ID maps to itself (`id-map.json`): 33 stations, 185 ports, 104 routes, 4 type adapters, 6 dynamic routes.

## Files
| File | What it holds |
|---|---|
| `io-manifest.json`, `adapter.schema.json` | The contract, unchanged |
| `overlay.json`, `PORTS.md` | What each port does in the real code |
| `adapters/identity.json`, `A01` to `A04` | Every fixed route, its source record, whether it is ready, what holds it |
| `sources/*.json` | Where each event field comes from: AST store, Horus session, Chiron ledger, Canary, Via log |
| `proposals.json` | Proposed answers for the host decisions. None is decided |
| `slots.json` | 13 outside edges with empty `adapter_instructions` |
| `tools/` | Generator, projector, replay and `validate.py` |

## What is ready to pipe
9 routes are ready, all identity: R001, R014, R019, R024, R036, R050, R060, R064, R103. For each, the runner hands that result to that worker, the pair has only one route, and a replayed run produced an accepted event (R060 and R064 in the real run added below, R024 in the stand-in run).

R051 is close but lost to point 6 below.

The AST store is the source to pipe from. It is the only record I found of which step fed which.

## What has no source
| Field or thing | Today |
|---|---|
| `guard_result` | Nothing evaluates a rail guard, so it is always `unknown` and nothing can be reported as consumed or qualified |
| `caller`, `evidence_revision` | No source. A03 and A04 (12 routes) need them, and nothing produces a convergence frame |
| `record.evidence_refs` | Always empty. Worker evidence is free text, not a revision |
| Per-port `source_revision` | A step records one reply value or a set of files, never one revision per named output |
| Lovelace routes | `ada.checkpoint` writes no AST node |
| Chiron ledger | Its schema exists and the standard runner never writes it |
| Ariadne | No auditor is bound. Her rulings go to `state['mail']` and nothing reads them |
| `directions` | Never sent to workers |

## Routes (104)
| Count | State |
|---|---|
| 17 | the worker's frame names the producer's result |
| 19 | the producer ran earlier in the chain, but its result is not handed over |
| 18 | no captured frame shows the producer at all |
| 39 | the named output is never produced (defect, rivals, convergence_frame) |
| 11 | only on a Lovelace branch decision, which no capture took |

Ports (185): 88 filled, 26 partial, 34 declared and never filled, 37 unknown. An output counts as filled when its station returns a reply, even though the reply is not split by port name.

These come from captured frames of the pinned code driven by stand-in workers, in standard, judged and healing modes. A real model run could reach branches these did not.

## Replay through their adapter
| Run | Events | Accepted | Rejected | Why rejected |
|---|---|---|---|---|
| Stand-in run on current code (fixture replies) | 44 | 24 | 20 | 8 no single `source_revision`, 14 `attempt` 0 (2 have both) |

Accepted means the line is well formed and matches its route. It does not mean the guard passed. R058 and R102 are accepted on a recorded dependency although the worker's frame does not name the result, so they are not on the ready list.

Their own checks pass on a copy: `test_adapter.py` 3 of 3, `build_manifest.js --check` OK. `validate.py` passes on this folder.

## Where the contract does not match our code
1. **Stations are missing.** The runner dispatches 15 operators the rail has no station for: ada.rejoin, examiner.independent, horus.born, horus.run_suite, reader.execute and ten Megistus operators (down, gates, join, lower_code, lower_plan, reader, repair_premise, root, trace_wire, up). Ariadne has none either.
2. **The rail does not drive the runner.** `dispatch.py` hash-checks it, and I found no code that routes on its edges. Horus runs the order Legis compiles.
3. **`attempt` must be 1 or more.** Steps passed by rule are recorded as attempt 0. This is most of the rejections.
4. **One named output per route.** The runner returns one value per step, so two routes between the same pair cannot be told apart.
5. **The adapter cannot spot a wrong output name.** On my first pass it accepted R032 and R075 (defect to settle) although no defect exists, because any revision in the step's outputs satisfies it. My projector now writes no event for such routes.
6. **The AST under-records bundles.** When a step depends on a whole lane, `parents()` links only the lane's last node, so earlier inputs drop out of the history.

## Short read on the Atlas
It does well at stable IDs, visible guards, explicit type adapters, refusing what it cannot bind, and keeping its collector read only. Its rail pin is current. What it lacks is the runner's own steps (point 1), so a live view would skip most of the repair and test work. When its collector read a copy of our stand-in session, it reported 192 undelivered Canary outbox records and found no ledger, journal, diagnostics, matrix or reports.

## Host decisions
`proposals.json` answers the 6 dynamic routes, the 7 outputs nobody consumes, the 42 context-only inputs and the untyped `terminal_node_receipt`. These are proposals. The last one would change the rail.
