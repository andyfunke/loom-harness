# SpecGen

SpecGen carries a rough premise through [Constellation Workshop](https://github.com/andyfunke/constellation/blob/main/skills/chiron-constellation/references/workshop.md) to an owner question or a reviewable draft. The host agent supplies judgment. Horus owns dispatch, instructions, acceptance and receipts. This repository supplies the transition checks and finite comparison procedure loaded by that host.

## Start with one prompt

> Use Constellation Workshop to develop my parking fee calculator. I know when a car arrives and leaves and need to tell the driver what to pay. Ask me when an unresolved policy changes the result.

The agent runs the following in Constellation with the premise saved verbatim. Use fresh directories. Keep the process running while answering live tickets.

~~~sh
python -B skills/chiron-constellation/scripts/workshop.py premise.txt runs/intake
python -B skills/chiron-constellation/scripts/workshop.py owner.txt runs/resumed --answer-to runs/intake
python -B skills/chiron-constellation/scripts/audit_session.py runs/resumed
~~~

The second command applies only after an ask. Its input is the owner's answer. The prior session is audited and its premise, earlier work, final question, ticket and reply digest travel into a new authority. A completed draft is written to draft.md. Construction requires its own authorization and admission.

## What determines the next ticket

1. **Daedalus** tries the direct path from available information to the required effect. Check existing observations first. Work backward one missing attainment when necessary. Return the proposed alteration and a challenge to the join. Hand it to Janus.
2. **Janus** proposes a permissible rival and attempts to falsify the claimed effect. Preserve shared work. Ask the owner if competing outcomes depend on intent. Return an architectural obstruction to Daedalus. Send missing conditions to Hecate.
3. **Hecate** expands a named feature or crossing, then reduces only where protected differences survive. Repeat on a changed question. Send a failed join to Daedalus, disputed equivalence to Janus and retained obligations to Megistus.
4. **Megistus** maps obligations into rule IDs then returns one positive, adverse and invariant example per rule. Challenge those examples again. Repeat for affected features and ROOT. Reuse an ID for a revision of the same obligation.
5. **Archimedes** runs automatically only on a supplied finite comparison. A blind pair reopens Daedalus. Other results return to Janus. A proposed experiment carries no execution credit.
6. **Janus** may conclude with a draft after lowering, with explicit coverage of all rule IDs including ROOT and no unresolved specification choices. A changed architecture or renewed enumeration requires fresh lowering. The host remains responsible for whether the scope is complete and the rules are faithful.

## Worker returns

Every live answer has ticket, value, why and next. Echo the current ticket exactly. Explain what the return changes. For ask supply value.question. For normal steps supply these value fields.

| Operator | Required product |
|---|---|
| daedalus.construct | available, required, recipient, path, challenge. Optional worlds list with world, input and effect for the registered exact-effect collision checker |
| janus.compare | shared, rivals (at least two), witness, decision |
| hecate.sentences | sentences, preserve, residual |
| megistus.rules | rules keyed by stable ID with source correspondence |
| megistus.cases | cases keyed by the same IDs, each a three-element list |
| archimedes.distinguish | Computed by the registered library. No host-written verdict |
| Final janus.compare | Also draft (Markdown including rule IDs), coverage (scope to ID lists, including ROOT), residuals (empty list) |

## Parking and the missing observation

The owner requires the exact billable minutes to reach Fee. At 1,439 minutes, passing 1,439, rounding to 1,440 or clamping to 391 all produce 2,000 cents. Price alone hides those distinctions. Include this comparison inside the Janus value to request a mechanical check. Use next = archimedes.distinguish. Supplying the matrix also activates this route automatically.

~~~json
{
  "models": ["direct", "rounded", "clamped"],
  "probes": {
    "price at 1439": {"predict": {"direct": 2000, "rounded": 2000, "clamped": 2000}}
  }
}
~~~

The result contains one prediction group with three survivors and three blind pairs. Daedalus can reuse the existing call boundary. Change the observation to [received minutes, cents] and compare again.

~~~json
{
  "models": ["direct", "rounded", "clamped"],
  "probes": {
    "transfer at 1439": {"predict": {"direct": [1439,2000], "rounded": [1440,2000], "clamped": [391,2000]}}
  }
}
~~~

Now one probe separates all three. If a probe has qualified evidence, supply observed alongside predict. Only supplied observations eliminate models. Keep policy, predictions and measured effects distinct. A result of one means one behavior group on the supplied probes. Inspect survivors before drawing conclusions.

The search is exact at unit cost for up to 16 probes and 32 distinct model IDs. Only include alternatives whose differences matter. Supply every prediction, keep scope and protected conditions explicit and partition larger questions carefully. Completeness of the model family, real recipient effects and global optimality beyond the supplied inventory remain open.

