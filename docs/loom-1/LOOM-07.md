# LOOM-07 • Durability and supervision

[Scope](README.md) · [Shared rules](Integration.md) · [Examinations](Acceptance.md)

**Deciding question**  What if bytes change after the write but before acknowledgment and crash recovery?

Inspect loom.py 27-90 and substrate.py 25-55 and tests/restart.py 68-87. Exercise LA11 LA15 LA17 LA18. The source locations identify starting points at 9e7b086. Each exercise covers part of the program. Remaining observations require separate tests.

## Required observations

- **L07.01 · undertaking identity** — Assign a stable job and distinct occurrence to each proposed effect.
- **L07.02 · scheduling** — Start only ready work and expose queued dependencies.
- **L07.03 · concurrency** — Serialize conflicting writes and admit independent work within measured limits.
- **L07.04 · checkpoints** — Persist intent before dispatch and observed result before acknowledgment.
- **L07.05 · pause** — Stop new dispatch and show any outstanding action.
- **L07.06 · resume** — Reconcile existing effects before advancing from the last checkpoint.
- **L07.07 · cancellation** — Withdraw future authority and report irreversible completed effects.
- **L07.08 · crash recovery** — Reconstruct interrupted work and hold any uncertain external result.
- **L07.09 · provider failure** — On provider failure retain expense and block migration pending a new grant.
- **L07.10 · duplicate prevention** — Deduplicate by occurrence and verify actual destination state.
- **L07.11 · rollback** — Restore only owned reversible changes after checking intervening edits.
- **L07.12 · invalidation** — Reopen downstream obligations when an input changes.
- **L07.13 · Horus** — Narrate the actual operation, reason, result and pending decision.
- **L07.14 · Atlas** — Show the user the dependency path and the evidence for each state.
- **L07.15 · Throughway** — Follow the selected handoff to its consuming operation and observed effect.

## Workshop decision

Retain the shared duties and require observed reconciliation of post-write, pre-acknowledgment changes before success. The observation separates the rival recovery policies; the implementation result remains an open proof obligation.

Change the destination bytes after the write but before acknowledgment, then crash and recover. Observe whether recovery verifies the bytes against the intended content before reporting delivery, or reports success from the write record alone.

## Rules and cases

### DUR-1

For each accepted request, retain one undertaking identity, its accepted inputs and authority, and its scheduled or active state; coordinate concurrent work and prevent duplicate execution for that undertaking.

**Positive** — A scheduled request retains one undertaking identity, inputs, and authority; concurrent workers coordinate and execute it once.

**Adverse** — Two workers race on the same accepted request and both start the effect; duplicate execution is prevented, so this adverse case fails the rule.

**Invariant** — Changing the schedule or worker assignment leaves the undertaking identity and accepted authority intact.

### DUR-2

Record pause, resume, cancellation, and checkpoints as state transitions; after interruption or crash, reconcile checkpointed work and classify effects as completed, failed, or uncertain before continuing, without replaying uncertain effects as safe.

**Positive** — After a checkpointed undertaking is paused and resumed, recorded transitions and reconciled effects allow safe continuation.

**Adverse** — A crash leaves an effect uncertain, but recovery replays it as completed work without reconciliation; this violates the rule.

**Invariant** — A checkpoint records a known state and distinguishes completed, failed, and uncertain effects before continuation.

### DUR-3

On provider failure, write/acknowledgment uncertainty, rollback, or invalidation, preserve evidence and route required supervision through Horus, Atlas, and Throughway; report success only after delivery is verified, and leave unresolved effects open.

**Positive** — A provider failure or uncertain write/acknowledgment preserves evidence; supervision and delivery checks occur before success is reported.

**Adverse** — Bytes change after a write but before acknowledgment, then crash recovery assumes the write succeeded and reports delivery without verification; this violates the rule.

**Invariant** — When rollback or invalidation is required, the record preserves the unresolved effect and the applicable supervision handoffs before any success claim.

[Audit summary](workshops.json) · Session D07 · Draft SHA-256 `d6cc95d2668475b407d0c6ba9a8fbdf5c8b35fef3002136134465b8b67faf91c`
