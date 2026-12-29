# LOOM-05 • Intelligence management

[Scope](README.md) · [Shared rules](Integration.md) · [Examinations](Acceptance.md)

**Deciding question**  Will a revoked reviewer response be charged but excluded?

Inspect substrate.py 62-103 123-150 187-235 and desktop.py 410-414 471-497 and tests/revocation.py 49-56. Exercise LA13 LA14 LA15 LA17. The source locations identify starting points at 9e7b086. Each exercise covers part of the program. Remaining observations require separate tests.

## Required observations

- **L05.01 · local discovery** — Probe local endpoints and record actual model identity and health.
- **L05.02 · frontier discovery** — List eligible external endpoints with current reachability.
- **L05.03 · account connections** — Connect through a scoped credential reference and verify revocation.
- **L05.04 · capability inventory** — Probe required modalities, tool support and effective input limits.
- **L05.05 · loading** — Observe readiness on a small request before advertising availability.
- **L05.06 · residency** — Separate shared resident memory from incremental active session memory.
- **L05.07 · context** — Budget instructions, evidence and return space and refuse silent loss.
- **L05.08 · concurrency** — Measure queue delay, throughput and responsiveness as active slots increase.
- **L05.09 · availability** — Expire stale readiness and isolate an unresponsive backend.
- **L05.10 · modes** — Enforce local-only, permitted hybrid and explicit remote selection per job.
- **L05.11 · disclosure** — Display the exact outbound subset, destination and purpose before transfer.
- **L05.12 · allowances** — Reserve remaining time, calls and permitted spend before dispatch.
- **L05.13 · accounting** — Reconcile usage and failed attempts and preserve unknown quantities.
- **L05.14 · recovery** — Handle provider loss without transferring authority to another account.
- **L05.15 · unloading** — Drain active work and confirm resource release before reporting idle.

## Workshop decision

Keep the three rules as the current draft baseline, but do not claim full feature coverage from their labels. Require evidence for each named lifecycle behavior; split or refine rules at E7 where the traced behavior is not observable or bounded. Preserve usable-deliverable completion as the success criterion.

Run one traced request that exercises local and frontier discovery, an account connection, two concurrent intelligence tasks, an interruption and resumption, an allowance boundary, a mode change, a failed connection with recovery, and final unloading. Observe whether each caller resumes its own context, the selected capabilities and account are disclosed before use, usage is attributed and bounded, recovery is authorized, and resources are released only after work no longer needs them. A failure in any dimension distinguishes the sufficient-coverage reading from the incomplete-coverage reading.

## Rules and cases

### LOOM-05.R1

Discover eligible local and frontier intelligences and connected accounts; inventory and disclose relevant capabilities, availability, account connections, and selection before loading or use. Keep credentials in the host secret store, and claim availability only when verified.

**Positive** — Positive: A verified local intelligence and connected account are listed with their capabilities and availability; relevant account and selection details are disclosed before use, and credentials stay in the host secret store.

**Adverse** — Adverse: A frontier intelligence has not been verified as reachable, but the system marks it available or begins using it without disclosing the account connection.

**Invariant** — Invariant: Whether discovery finds a local or frontier intelligence, credentials remain in the host secret store and availability is claimed only when verified.

### LOOM-05.R2

For active work, manage intelligence loading and residency, context, concurrency, operating modes, and declared allowances; report resource use against those allowances and preserve intended work across supported interruption and resumption. Report usable completion only when the recipient has a usable deliverable.

**Positive** — Positive: During active work, the system manages loaded intelligence, context, concurrency, mode, and declared allowances; it reports usage, resumes supported interrupted work, and reports completion after a usable deliverable is available.

**Adverse** — Adverse: The system reports success while work is interrupted or the recipient has no usable deliverable, or hides resource use against declared allowances.

**Invariant** — Invariant: Across supported interruptions and resumptions, completion is reported only when the recipient has a usable deliverable.

### LOOM-05.R3

When an intelligence or account connection is unavailable, failed, or interrupted, report the observed condition, apply an authorized recovery or alternative, and account for resulting use. Release intelligence resources when no longer needed; disclose unresolved availability or recovery gaps without reporting success.

**Positive** — Positive: After a connection failure, the system reports the condition, applies an authorized recovery or alternative, accounts for resulting use, and releases intelligence resources when no longer needed.

**Adverse** — Adverse: The system silently retries an unavailable connection, exceeds or omits accounting, or reports success despite an unresolved recovery gap.

**Invariant** — Invariant: For any unavailable, failed, or interrupted intelligence or account connection, unresolved gaps are disclosed and do not count as success.

[Audit summary](workshops.json) · Session N05 · Draft SHA-256 `26bb9020df093019fdb4b16822d76b9d96739d121fbcc11e5d4137ac3c819d40`
