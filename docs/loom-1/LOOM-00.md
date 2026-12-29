# LOOM-00 • Root integration

[Scope](README.md) · [Shared rules](Integration.md) · [Examinations](Acceptance.md)

**Deciding question**  Can a stale grant survive a restart between a dependency change and delivery to another machine?

Inspect desktop.py + constellation/application.py + substrate.py + Installer.cs. Exercise LA20. The source locations identify starting points at 9e7b086. Each exercise covers part of the program. Remaining observations require separate tests.

## Required observations

Use [S01–20](Integration.md) throughout LA20. Require project isolation at admission, recorded authority before disclosure and execution, a reconciled write on restart and a working artifact on the recipient machine. Independently repeat with altered authority and a wrong destination.

## Workshop decision

Integrate 01 through 09 under the same undertaking. Recheck each effect and constrain intelligence allocation to authorized unresolved work. A usable result requires an independent observation.

Hold build bytes fixed. Change the destination alone, revoke a grant alone, then replace a dependency across restart. Refuse each invalid transfer. With valid authority verify behavior on the clean recipient.

## Rules and cases

### ROOT-1

For an ordinary request with attachments, establish the selected project and inspect its instructions, materials, permissions, dependencies, and environment; disclose relevant tool and extension availability and permissions, then elect a registered, permitted tool. Bind the undertaking to the request, authority, project and material revisions, tool registration, checkpoints, evidence, and resulting artifact revisions so transitions can be inspected and resumed; report missing or unverified setup before relying on it.

**Positive** — Given an attachment belongs to the selected project and its required tool is registered and permitted, the system inspects the project context and elects that tool, binding the undertaking to the observed revisions and checkpoints.

**Adverse** — Given the attachment belongs to another project or the candidate tool is unregistered or lacks permission, the system reports the mismatch and does not rely on that project’s materials or invoke the tool.

**Invariant** — For the same request, authority, project and material revisions, tool registration, and checkpoint state, resuming the undertaking preserves those bindings and makes the recorded transitions inspectable.

### ROOT-2

When authority, dependencies, or work state changes, or work resumes after interruption, reconcile checkpoints and classify effects as completed, failed, or uncertain; revalidate the elected tool’s registration and permission before invocation and delivery. Reject a wrong recipient, stale or revoked authority, changed dependency, or unresolved effect; preserve evidence, route required supervision through the designated oversight path, and do not replay uncertain effects or infer completion from a plan or build.

**Positive** — Given a dependency changes during an interruption, the system reconciles checkpoints, marks uncertain effects, revalidates current authority and tool permission, then proceeds only with the valid state.

**Adverse** — Given delivery is requested for the wrong recipient after a grant was revoked before restart, the system rejects the stale authority and does not deliver or claim completion.

**Invariant** — A restart does not make an uncertain effect safe to replay; the system preserves its classification and evidence and routes required supervision before continuing.

### ROOT-3

For completed work, verify the artifact and required materials for the intended recipient, provide usable references and portability limits, and claim success only when that recipient can access and use the result. After restart or transfer to another eligible local environment, restore the selected project’s usable context and revisions, revalidate authority and dependencies, and verify delivery again; otherwise report the observed blocker and leave the result unresolved.

**Positive** — Given a verified artifact and required materials are available to the intended recipient, the system provides usable references and portability limits and reports success after recipient access and use are verified.

**Adverse** — Given a build succeeds but the intended recipient cannot access the artifact or a required material is missing, the system reports the blocker and withholds a verified-completion claim.

**Invariant** — After an eligible local transfer, the selected project’s context and revisions remain associated with the undertaking, and authority and dependencies are revalidated before delivery is verified again.

[Audit summary](workshops.json) · Session T00 · Draft SHA-256 `9b6358bcc93281ad8bbec1d2de3819cdbbe74bdca7253db0b20f579e0851872b`
