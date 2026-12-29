# LOOM-09 • Intelligence allocation

[Scope](README.md) · [Shared rules](Integration.md) · [Examinations](Acceptance.md)

**Deciding question**  Can a correct identifier lack the operands required for an actual effect?

Inspect tests/lv_live.py 103-151 196-210 and tests/lv_test_route.py 41-71. Exercise LA10 LA13 LA14 LA15 LA16 LA17. The source locations identify starting points at 9e7b086. Each exercise covers part of the program. Remaining observations require separate tests.

## Required observations

Apply [IA00–09 and IS01–20](Allocation.md) to each unresolved node. Preserve the remaining operands, authorization and actual outcome across the decision.

## Workshop decision

Keep the shared duties. Accept only the first reading: an identifier and structural validity do not prove an effect without required operands and evidence of recipient uptake.

Replay identical saved local histories while holding the identifier and structural checks fixed. In one run, provide the required operands and inspect whether the recipient receives or applies the intended result; in the other, omit an operand. Record the recipient effect, resident resources, and marginal slot cost separately.

## Rules and cases

### R1

Reuse verified components from the saved local history; assess structural validity separately from semantic success, which requires evidence of the intended recipient effect.

**Positive** — Positive: A saved local history contains verified components; they are reused, and the recipient confirms the intended effect. Structural checks and effect evidence are recorded separately.

**Adverse** — Adverse: References resolve and handoffs are structurally valid, but the recipient never receives or applies the intended result; the work is not called semantically successful.

**Invariant** — Invariant: Whether structural checks pass or fail, semantic success still requires evidence of the intended recipient effect.

### R2

When a required fact or node is unavailable or unresolved, acquire the fact or reduce the missing node locally, preserving verified work; a correct identifier alone does not establish an effect without its required operands.

**Positive** — Positive: A required operand is unavailable; the worker acquires it or reduces the missing node locally, keeps verified components, and then demonstrates the effect.

**Adverse** — Adverse: The identifier is correct but a required operand is absent; the worker reports the effect as complete anyway.

**Invariant** — Invariant: A correct identifier without the operands required for its effect is not evidence of that effect.

### R3

Escalate only a residual shown to be sufficient and authorized. After resolution, rejoin the work and compare recipient effect with an identical saved local history, measuring marginal effect separately from resident resources and marginal slot cost.

**Positive** — Positive: Local resolution cannot settle a residual; it is shown sufficient and authorized, escalated, resolved, then rejoined and compared with an identical saved local history. Marginal recipient effect, resident resources, and marginal slot cost are reported separately.

**Adverse** — Adverse: An unresolved residual is escalated without evidence of sufficiency or authorization, or a comparison uses a different saved history and attributes the difference to the change.

**Invariant** — Invariant: Resource residency is not marginal slot cost, and neither substitutes for measuring the recipient effect against an identical saved local history.

[Audit summary](workshops.json) · Session C09 · Draft SHA-256 `1e28a6bf01dbb783781a66656307044730c2d1f29594f1440ddb1f8a8064ec72`
