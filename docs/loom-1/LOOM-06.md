# LOOM-06 • Tools skills and addenda

[Scope](README.md) · [Shared rules](Integration.md) · [Examinations](Acceptance.md)

**Deciding question**  Can a newly installed randomly named interface be elected and then refused after replacement?

Inspect substrate.py 164-185 and constellation/application.py 241-260 350-366 and extensions.py 20-39 71-105. Exercise LA09 LA10 LA16. The source locations identify starting points at 9e7b086. Each exercise covers part of the program. Remaining observations require separate tests.

## Required observations

- **L06.01 · executable discovery** — Inventory authorized binaries by resolved identity and version.
- **L06.02 · interface acquisition** — Read the installed operand schema and validate a proposal without executing it.
- **L06.03 · skills** — Distinguish readable guidance from an executable capability.
- **L06.04 · repository acquisition** — Pin the selected repository revision and inspect install actions before admission.
- **L06.05 · local install** — Stage an archive or directory and reject unsafe paths.
- **L06.06 · registration** — Bind the installed identity to its declared callable interface.
- **L06.07 · dependencies** — Resolve required versions and isolate conflicting dependencies.
- **L06.08 · permissions** — Separate inspection, installation, execution and disclosure grants.
- **L06.09 · election** — Elect an eligible interface on an ordinary paraphrased request.
- **L06.10 · invocation** — Pass validated operands once and return the actual observation to the caller.
- **L06.11 · update** — Stage changed instructions and binaries and reopen affected grants.
- **L06.12 · rollback** — Restore the known version and verify its interface with a fresh probe.
- **L06.13 · revocation** — Remove eligibility immediately and reject outstanding stale proposals.
- **L06.14 · removal** — Detach registrations and preserve unrelated project materials.
- **L06.15 · independent extensions** — Install a previously unseen third-party interface without modifying selection logic.

## Workshop decision

Allow automatic election and explicit choice. Bind approval to the actual interface. Verify packaging, isolation, trust and recovery separately before use.

Ask an ordinary question answered by a randomly named installed tool. Observe its actual result and block a substituted binary under the same name.

## Rules and cases

### LOOM-06.R1

Before making an executable, interface, skill, repository, or extension available, discover eligible candidates and obtain their declared interface, dependencies, permissions, and provenance; report unavailable or invalid candidates without invoking them.

**Positive** — A declared interface lists its dependencies, permissions, and provenance; the host checks them and makes the eligible candidate available without invoking it.

**Adverse** — A candidate is unavailable or has invalid interface metadata; the host reports the issue and does not invoke it.

**Invariant** — Eligibility and declared metadata are checked before availability; discovery alone never invokes a candidate.

### LOOM-06.R2

On installation or update, register the item, resolve its declared dependencies, and apply the user’s permission policy; invoke only the interface elected for the request when it remains registered and permitted, reporting refusal or failure when it is unavailable, replaced, revoked, or lacks permission.

**Positive** — The user elects a registered, permitted interface for a request; the host invokes that interface and reports the result.

**Adverse** — The elected interface has been replaced, revoked, or lacks permission; the host refuses invocation and reports why.

**Invariant** — Invocation is limited to the elected interface while it remains registered and permitted; installation or election alone does not imply invocation.

### LOOM-06.R3

On update, rollback, revocation, or removal, apply the change to registration and subsequent invocation, retain enough state to recover or explain the change, and report unresolved dependencies or effects; apply the same discovery, interface, permission, and lifecycle rules to independently supplied extensions.

**Positive** — An update is applied to registration, and a later request uses the updated interface; the host retains enough state to explain or recover the change.

**Adverse** — A rollback, revocation, or removal leaves a dependent item unresolved; the host reports the unresolved effect and does not invoke an unavailable interface.

**Invariant** — Lifecycle changes affect subsequent registration and invocation, with enough retained state to explain or recover the change; independently supplied extensions follow the same rules.

[Audit summary](workshops.json) · Session T06 · Draft SHA-256 `234a0bf514794b063277598eb050f9b42178af2ff98c31eba44a8703ac316d8f`
