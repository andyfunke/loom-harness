# LOOM-04 • Artifact delivery

[Scope](README.md) · [Shared rules](Integration.md) · [Examinations](Acceptance.md)

**Deciding question**  Does a relocated executable still load its nonstandard dependency after removal of the build environment?

Inspect constellation/environment.py 143-151 181-216 and tests/export.py 28-45. Exercise LA01 LA02 LA03 LA06 LA08. The source locations identify starting points at 9e7b086. Each exercise covers part of the program. Remaining observations require separate tests.

## Required observations

- **L04.01 · source** — Open the exported sources separately and follow their entry instructions.
- **L04.02 · executable** — Run the relocated binary on the target with the agreed inputs and compare exit and output.
- **L04.03 · desktop application** — Launch a clean profile, exercise a control and reopen saved state.
- **L04.04 · dependencies** — Resolve runtime imports from the delivered bundle or declared prerequisites.
- **L04.05 · website** — Compare preview and deployed browser interactions without build paths.
- **L04.06 · library** — Import the published package from a separate consumer and call its public API.
- **L04.07 · documents** — Reopen the document in the target reader and inspect required content and layout.
- **L04.08 · spreadsheets** — Recalculate formulas in a separate reader and compare totals with source data.
- **L04.09 · archives** — Safely extract to a new directory and compare the member manifest.
- **L04.10 · databases** — Restore a copy and verify schema constraints and representative queries.
- **L04.11 · services** — Observe readiness from a client, exercise the endpoint and confirm shutdown.
- **L04.12 · verification** — Require an independent witness for each promised behavior and record failures.
- **L04.13 · presentation** — Supply a working open or save action with target, limitations and digest.
- **L04.14 · reproduction** — Rebuild from delivered inputs and compare effects under the declared tolerance.

## Workshop decision

Retain AD-01 through AD-03. Keep relocation behavior as an E7 examination obligation and make no verified reproduction claim until observed.

Remove the build environment, relocate the executable to the intended recipient environment, and observe whether it loads the nonstandard dependency and runs. Record the dependency location and conditions; the cited references are pointers and do not establish either result.

## Rules and cases

### AD-01

For each authorized source, executable, desktop application, dependency set, website, library, document, spreadsheet, archive, database, or service deliverable, prepare and provide the artifact and materials needed for the intended recipient to obtain and use it; record unverified preparation or delivery behavior as an examination obligation.

**Positive** — An authorized delivery includes the requested artifact and the materials the recipient needs to obtain and use it.

**Adverse** — The artifact or required materials are missing, so the recipient cannot obtain or use the deliverable; record the gap as an examination obligation.

**Invariant** — Providing the authorized artifact and required materials to the intended recipient supports obtaining and using it; preparation alone does not establish delivery.

### AD-02

Before claiming a deliverable works or is complete, provide artifact-appropriate verification evidence and present the result and required materials to the recipient; identify missing evidence or materials and withhold a verified-completion claim until they are supplied.

**Positive** — The recipient receives the result and required materials with artifact-appropriate verification evidence before completion is claimed.

**Adverse** — Verification evidence or required materials are missing; identify the gap and withhold a verified-completion claim.

**Invariant** — Evidence supports the stated verification claim, and presentation makes the result and materials available to the recipient; a claim alone is not evidence.

### AD-03

For a recipient who needs to reproduce or continue using a deliverable, provide the required materials, dependency and environment information, and instructions; keep unresolved reproduction behavior open for examination, including whether a relocated executable still loads its nonstandard dependency after the build environment is removed.

**Positive** — The recipient receives reproduction materials, dependency and environment information, and instructions, with the relocation dependency question examined.

**Adverse** — After the build environment is removed, the relocated executable fails to load its nonstandard dependency; reproduction remains unresolved and must not be claimed as verified.

**Invariant** — The supplied information supports reproducing or continuing to use the deliverable, while the relocated-executable dependency outcome remains open until examined and verified.

[Audit summary](workshops.json) · Session D04 · Draft SHA-256 `fcfeecf605f0898fb0d8d2bc8a0881ecfc28eb96014cb20713da4a9f533c7396`
