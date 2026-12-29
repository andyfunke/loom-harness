# LOOM-02 • Project environment

[Scope](README.md) · [Shared rules](Integration.md) · [Examinations](Acceptance.md)

**Deciding question**  Does a second thread recover the selected project while another project sharing the thread label sees nothing?

Inspect desktop.py 60-61 151-158 and constellation/application.py 101-129 and tests/journey.py 29-41. Exercise LA12 LA19. The source locations identify starting points at 9e7b086. Each exercise covers part of the program. Remaining observations require separate tests.

## Required observations

- **L02.01 · creation** — Allocate a stable project identity and initial revision before the first turn.
- **L02.02 · directory admission** — Canonicalize the chosen directory and reject escape through links.
- **L02.03 · conversations** — Attach multiple threads to one project with separate private histories.
- **L02.04 · materials** — Index admitted files by content and record missing members.
- **L02.05 · instructions** — Version project instructions and expose conflicts with owner constraints.
- **L02.06 · environment** — Record a restorable resource manifest without account secrets.
- **L02.07 · permissions** — Bind each grant to the project and invalidate it on scope change.
- **L02.08 · revision** — Compare the base revision before applying edits and surface conflicts.
- **L02.09 · repository** — Identify checkout, branch and dirty paths and preserve unrelated changes.
- **L02.10 · deliverables** — Index each result by producing revision and recipient.
- **L02.11 · portability** — Restore selected materials in a new root with fresh resource checks.
- **L02.12 · resumption** — Reopen the selected snapshot and reconcile outstanding writes.

## Workshop decision

Use stable project identity and check authority again after relocation.

Open a second thread on the same project and repeat the label in another project. Only the former recovers the selected deliverable.

## Rules and cases

### LOOM-02.1

Given a request to start or resume a project, admit a directory only under explicit, observable rules; establish and identify the selected project’s context, conversations, materials, instructions, environment, and permissions; report what was admitted and unresolved setup without implying unverified setup succeeded.

**Positive** — Request a project from a directory; the runtime identifies the admitted project, lists its context and permissions, and flags unresolved setup.

**Adverse** — A directory fails an admission rule; the runtime reports the failure and does not claim the project or its setup was admitted.

**Invariant** — The admitted directory and selected project identity remain the same across repeated inspection; unrelated project context is not substituted.

### LOOM-02.2

Given project materials or instructions are added, revised, or shared with a repository, associate them with the selected project, preserve revisions and relevant relationships, and make changes and repository state inspectable; do not silently overwrite, cross-contaminate projects, or claim a repository operation completed without evidence.

**Positive** — Add and revise project instructions and materials, then inspect their revisions and repository state for the selected project.

**Adverse** — A repository operation fails or lacks evidence; the runtime reports it unresolved and does not overwrite materials or claim completion.

**Invariant** — Repeated inspection preserves the recorded revisions and project associations; another project’s materials remain unchanged.

### LOOM-02.3

Given a project is resumed, deliverables are requested, or it moves to another eligible local environment, restore the selected project’s usable context and expose requested deliverables with references and portability limits; do not treat a conversation label as project identity or claim delivery succeeded before the recipient can use the result.

**Positive** — Resume the selected project in a second thread and retrieve a requested deliverable with its reference and portability limits.

**Adverse** — A different project sharing the thread label remains invisible; the label alone does not recover it or establish identity.

**Invariant** — After interruption or movement to an eligible local environment, the selected project’s usable context and deliverable references remain associated with that project; delivery is reported complete only when the recipient can use the result.

[Audit summary](workshops.json) · Session T02 · Draft SHA-256 `654b7a77cad34160186d24d29f091bc2ff725a6c9ed9603e86c0056f555b69f0`
