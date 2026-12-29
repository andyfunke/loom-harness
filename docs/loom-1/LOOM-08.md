# LOOM-08 • Distribution and ownership

[Scope](README.md) · [Shared rules](Integration.md) · [Examinations](Acceptance.md)

**Deciding question**  Will migration preserve project bytes and keep changed resource bindings inactive?

Inspect Installer.cs 32-100 and tests/maintain.py 10-23 and tests/installed.py 73-74. Exercise LA01 LA12 LA19 LA20. The source locations identify starting points at 9e7b086. Each exercise covers part of the program. Remaining observations require separate tests.

## Required observations

- **L08.01 · Windows distribution** — Install on a clean supported Windows profile and verify manifest and launch.
- **L08.02 · first launch** — Reach an ordinary first request without developer checkout or hidden configuration.
- **L08.03 · existing resources** — Discover compatible local resources without silently taking ownership.
- **L08.04 · guided setup** — Offer explicit setup choices with missing prerequisites and retry.
- **L08.05 · local independence** — Complete an eligible offline task with external inference disabled.
- **L08.06 · bundled runtime** — Verify bundled files and launch without system development tools.
- **L08.07 · optional components** — Decline an optional component and keep unrelated workflows usable.
- **L08.08 · updates** — Stage and verify the replacement before switching versions.
- **L08.09 · migration** — Migrate a copy and compare projects, results and outstanding grants.
- **L08.10 · backup** — Restore a verified backup in isolation before destructive migration.
- **L08.11 · diagnostics** — Export actionable diagnostics with secrets and private inputs removed.
- **L08.12 · repair** — Repair damaged owned files and preserve user modifications.
- **L08.13 · removal** — Remove owned components and verify retained user files and external runtimes.
- **L08.14 · macOS qualification** — Keep support pending until native install, permissions, delivery and removal pass.
- **L08.15 · Linux qualification** — Keep support pending until package, runtime, delivery and removal pass.

## Workshop decision

Retain both migration duties as independent proof obligations. Do not claim migration success until both are observed; the other Windows and platform qualification duties remain shared.

At the cited Installer.cs and test boundary, compare a before-and-after project-byte manifest and separately inspect the activation state of each changed resource binding before owner selection. Report both observations; a byte match alone does not establish inactive bindings.

## Rules and cases

### LOOM-08.R1

For Windows distribution and first launch, provide guided setup that identifies existing resources, explains required and optional components, and offers the bundled runtime; support local use without an online service or assumed credentials.

**Positive** — A Windows first launch guides the owner through finding existing resources, choosing required and optional components, and using the bundled runtime; setup finishes and the application works locally without an online service or assumed credentials.

**Adverse** — Setup skips identifying existing resources or makes an online service or assumed credentials necessary for local use; the owner cannot complete the requested local setup as specified.

**Invariant** — The owner reviews the guided setup and leaves before completing it; the application does not claim setup succeeded or that local use is ready.

### LOOM-08.R2

For update, migration, backup, diagnostic, repair, or removal, explain the operation and report success only when its requested result is observable. Migration must preserve project bytes and keep changed resource bindings inactive until selected.

**Positive** — Before an update, migration, backup, diagnostic, repair, or removal, the application explains the operation. It reports success only when the requested result is observable; migration preserves project bytes and leaves changed resource bindings inactive until selected.

**Adverse** — Migration changes project bytes or activates changed resource bindings without selection, or an operation reports success before its requested result can be observed.

**Invariant** — The owner starts a described operation but its result is not yet observable; the application reports it as pending or incomplete, not successful.

### LOOM-08.R3

For proposed macOS or Linux support, state qualification criteria and evidence, and leave unverified distribution, setup, resource, and delivery behavior as open examination obligations.

**Positive** — A proposed macOS or Linux support claim states qualification criteria and evidence, and marks unverified distribution, setup, resource, or delivery behavior as open examination obligations.

**Adverse** — Support is presented as qualified while required criteria or evidence are absent, or unverified behavior is treated as established.

**Invariant** — No macOS or Linux support is proposed; the rule makes no platform qualification claim.

[Audit summary](workshops.json) · Session D08 · Draft SHA-256 `cffc5f82186aa822326e9211a3651075c2ca04e370a19ae806bde507e74a2f07`
