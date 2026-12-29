# LOOM-01 • Natural operation

[Scope](README.md) · [Shared rules](Integration.md) · [Examinations](Acceptance.md)

**Deciding question**  Can a paraphrase reach a handler without command syntax?

Inspect constellation/application.py 313-316 370-383 431-461 and tests/discovery.py 41-61. Exercise LA01 LA05 LA18. The source locations identify starting points at 9e7b086. Each exercise covers part of the program. Remaining observations require separate tests.

## Required observations

- **L01.01 · conversation** — Bind an ordinary request to the current turn and confirm its intended observable result.
- **L01.02 · context** — Expose which prior turns informed the proposal and exclude unrelated histories.
- **L01.03 · attachments** — Snapshot selected bytes and reject replaced attachments before use.
- **L01.04 · discovery** — Enumerate eligible interfaces from the current authorized inventory.
- **L01.05 · procedure election** — Select an applicable procedure and retain its version and instructions.
- **L01.06 · tool election** — Match the installed schema and validate operands before presenting an action.
- **L01.07 · decomposition** — Split independent effects and preserve their prerequisites.
- **L01.08 · clarification** — Ask the smallest question that separates consequential interpretations.
- **L01.09 · authorization** — Show recipient, operands and effect, then refuse any change after consent.
- **L01.10 · amendment** — Reopen precisely the dependents of the amended requirement.
- **L01.11 · presentation** — Show usable output and distinguish preparation, execution and inspection.
- **L01.12 · continuation** — Resume the same undertaking after an intervening clarification.

## Workshop decision

Keep the three NAT rules as shared draft duties and defer runtime arrangement to E7. The supplied cases illustrate the duties but do not establish implementation behavior or recipient effects.

Hold the request, attachments, authorization, and promised deliverable fixed. Inspect the request-to-recipient record across discovery, amendment, interruption/resumption, and handoff, then check whether the recipient can access and use the result. A misattributed step or inaccessible result distinguishes the readings.

## Rules and cases

### NAT-01

For an ordinary-language request, use available conversation context and attachments to discover relevant materials and procedures, select suitable tools, and decompose the work; ask for clarification when missing intent could change the result, then present the work and gaps in actionable terms.

**Positive** — User asks in plain language to summarize an attached report; the system finds the report, selects a suitable tool, and presents the summary with any gaps.

**Adverse** — The system overlooks the supplied report and presents an unsupported summary as if it had used the attachment.

**Invariant** — When relevant material or procedures are available, the system uses them to ground the work and makes consequential gaps clear.

### NAT-02

Before an action requiring resources or authorization, identify the consequential choice and obtain the required authorization; apply amendments to the active work, preserve local-only operation and available commands, and do not treat a request or plan as permission for an excluded action.

**Positive** — Before an action that needs authorization, the system explains the choice and waits for authorization; it incorporates the user's amendment into the active task.

**Adverse** — The system treats a request or plan as permission for an excluded action, or performs the action before obtaining required authorization.

**Invariant** — Local-only operation and available commands remain usable, and amendments affect the active work without expanding its authority.

### NAT-03

On interruption or continuation, resume from available conversation and work context without claiming unverified progress; report the deliverable and verification status, and claim success only when the recipient can access and use the promised result.

**Positive** — After an interruption, the system resumes from available context, reports what it verified, and claims success only after the recipient can access and use the deliverable.

**Adverse** — The system claims completion based on an unverified handoff or loses relevant context and presents the result as complete.

**Invariant** — A continuation preserves available context and distinguishes completed, unverified, and still-needed work; usable delivery is the success condition.

[Audit summary](workshops.json) · Session N01 · Draft SHA-256 `85927f243eb24aa90efb0645aadb57918ed0119799e7013e241ac373e9150698`
