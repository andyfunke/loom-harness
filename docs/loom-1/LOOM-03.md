# LOOM-03 • Software environments

[Scope](README.md) · [Shared rules](Integration.md) · [Examinations](Acceptance.md)

**Deciding question**  Can an offline restore reject a substituted dependency while preserving a working environment?

Inspect constellation/environment.py 41-97 154-178 and tests/project.py 30-45. Exercise LA02 LA07 LA08 LA16. The source locations identify starting points at 9e7b086. Each exercise covers part of the program. Remaining observations require separate tests.

## Required observations

- **L03.01 · runtime inventory** — List detected versions and architecture with a successful capability probe.
- **L03.02 · requirements** — Resolve a versioned dependency graph and expose conflicts before install.
- **L03.03 · acquisition** — Obtain permission for exact sources, digests and install effects.
- **L03.04 · Python** — Create an isolated interpreter and verify imported versions against the lock.
- **L03.05 · Node** — Restore locked modules in isolation and report lifecycle script permissions.
- **L03.06 · TypeScript** — Compile with pinned configuration and test emitted JavaScript.
- **L03.07 · native compilation** — Record compiler, target ABI and linker inputs and execute a smoke binary.
- **L03.08 · .NET** — Resolve SDK and target runtime and run the published assembly.
- **L03.09 · Rust** — Build with the locked toolchain and test the resulting binary.
- **L03.10 · containers** — Pin image digest, mounts and network limits and probe the service externally.
- **L03.11 · databases** — Use isolated data and compare schema and query results after migration.
- **L03.12 · isolation** — Reject writes outside the agreed roots and observe another project unchanged.
- **L03.13 · reproduction** — Rebuild in a fresh root and compare declared behavioral observations.
- **L03.14 · repair** — Stage a replacement and preserve the prior environment on failed probe.
- **L03.15 · offline operation** — Restore solely from verified cache or name the missing dependency.

## Workshop decision

Retain dependency identity enforcement as an unresolved proof obligation. The named source references are examination pointers, not evidence for either outcome.

Starting from a working environment, substitute one cached dependency while keeping it available and otherwise usable, then attempt offline restore. Observe whether restore rejects the substitution and preserves the working environment or accepts it. Separately record the outcome when a required dependency is unavailable.

## Rules and cases

### LOOM03.R1

Given a software project request, inventory available runtimes, compilers, package managers, databases, and containers with their versions; report what is present, missing, incompatible, or unverified before relying on it. Installation alone does not establish usability; the evidence sufficient to establish inventory status remains an examination obligation.

**Positive** — Positive: Inventory reports Python 3.12 and Rust 1.80 present, a required .NET runtime missing, and a database version unverified before the project uses them.

**Adverse** — Adverse: A package manager exits successfully, but its requested runtime is incompatible; the environment is reported usable anyway.

**Invariant** — Invariant: Repeating inventory against the same unchanged machine and project requirements preserves the same status for each component.

### LOOM03.R2

Given requirements for Python, Node or TypeScript, native compilation, .NET, Rust, a database, or a container, check requirements and compatibility, acquire permitted components, and report success only when the requested environment is usable. On unavailable, incompatible, or failed acquisition, report the blocker and preserve project state. Supported versions, sources, and usability criteria remain examination obligations.

**Positive** — Positive: A TypeScript project requires a compatible Node version and native compiler; permitted components are acquired, compatibility is checked, and success is reported after the requested project environment is usable.

**Adverse** — Adverse: A required container runtime is unavailable; the system reports the blocker and leaves the project state intact instead of reporting success.

**Invariant** — Invariant: Repeating acquisition for the same requirements and available components does not change the project’s declared requirements or report success before usability is checked.

### LOOM03.R3

Given a request to isolate, reproduce, repair, or restore an environment offline, apply its declared isolation and dependency record, verify the result against the request, and report usability only when verified; otherwise identify the discrepancy and do not claim success. On offline restore, reject a substituted dependency while preserving the working environment; distinguish this from a restore blocked by an unavailable dependency and from an already unusable environment. Dependency identity checks, isolation guarantees, and recovery evidence remain examination obligations.

**Positive** — Positive: An offline restore detects that a cached dependency was substituted, rejects it, and preserves the previously working environment; this is distinct from an unavailable dependency blocking restore.

**Adverse** — Adverse: A repair command completes, but verification finds the requested database version missing; the system reports the discrepancy and does not claim repair succeeded.

**Invariant** — Invariant: Reproducing the same declared environment from the same verified dependency record yields the same verification result; a manifest alone does not establish isolation or usability.

[Audit summary](workshops.json) · Session B03 · Draft SHA-256 `d6d302040b62d96c376dc302f7e392d7ac3ee9fce695e0ad57b640df19dccff2`
