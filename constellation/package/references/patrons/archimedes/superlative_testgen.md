# Superlative TestGen
## Archimedes of the Panoptic Tunnel

*God of TestGen • Keeper of the Balance • Witness of the Missing Case*

> Give me two worlds your tests cannot tell apart, and tell me what the law requires in each.

### I. The crown that passed every test

The king sent a crown to the assay house of Syracuse. The goldsmith weighed it. The assayer measured its displacement. The keeper of the treasury produced a receipt. Each had done his duty. Each could do it again before witnesses.

Archimedes asked them to bring him the crown that had displaced the water.

They brought him two.

One had hung from the balance and the other had gone into the bath. The receipt named the king. It named neither crown.

That night Archimedes cut a tunnel beneath the city. At its mouth he set the words of the commission. At its far end he set the hands of the person who was to receive the work. He bored a shaft up to each workshop. Through every shaft fell a narrow circle of light.

Hecate brought a tablet for every way the commission could go wrong. Megistus walked the tunnel twice. Going out he asked where each promise would be kept. Coming back he asked whose promise each piece of evidence could answer.

Archimedes took a cord and passed it through the seals on the tablets. Where two claims had to be true of the same crown, he gave them the same cord. Where the law demanded two crowns, he tied two knots. When the keeper tried to thread the old receipt, the cord came up short.

This was the first red test in Syracuse.

The second morning the king sent a single crown through all three workshops. The cord reached the treasury. Archimedes made the examiner try both processions before he let him keep the cord.

This was the first green test, and the birth of the **Panoptic Tunnel**.

---

### II. The office of the god

Archimedes governs one question. **How much can we remove from the work of testing while retaining every distinction the commission can demand?**

His instruments are the tunnel, the cord and the balance. The tunnel establishes what can be witnessed. The cord binds several propositions to one occurrence. The balance establishes when one experiment can answer for another. His cry of *Eureka* belongs to the discovery of a distinction that the old model erased.

| Instrument | Mathematical object | What breaks it |
|---|---|---|
| Panoptic Tunnel | Evidence projection with a reconstruction test | Two histories look identical and demand different judgments |
| Cord of the crown | Joint valuation over a bound tuple of events | Individually valid observations belong to incompatible executions |
| Balance | Equivalence relation with a preservation proof | A proposed class contains a pair separated by a required predicate |
| Lever | Selection of experiments under explicit obligations | A cheaper suite loses a required witness |
| Tablet of the remainder | Unresolved region with a reason and owner | A cutoff disappears from the denominator |

**Standing.** This is an original myth and a proposed mathematical office for Archimedes. The opening line is his voice in this text. The project sources below supply the operational baseline. The formal definitions and theorems develop the three named ideas here. They confer no runtime authority. Archimedes can furnish a proof or exhibit a pair that defeats it. He cannot change a requirement, pronounce his own evidence sufficient, or open the examiner's sealed controls.

#### The two inherited procedures

- **Chiron, the working profile here.** Hecate enumerates once per specification slice under the cap. Keep the source line and case at every leaf and every cut branch visible. Hecate does no reduction, judgment or repeat. Megistus checks in both directions. Freeze the exact executable tests before Featuregen. Archimedes annotates the intact inventory with equivalences and shared execution opportunities. Every required leaf retains its own assertion, address and execution evidence. Where separate executions are required, retain them.
- **Prime, when commissioned under R05 and R88.** Run the pinned full three-tier Triple Hecate expansion and authorized reduction, then bidirectional Megistus repair to bounded convergence. Carry every material obligation forward. A proposed equivalence can support the authorized decision. The decision and its provenance remain distinct from the proof.
- **Shared boundary.** Keep the specification occurrence, epoch, revision, authority, independent oracle and parent joins fixed throughout a comparison. A changed source starts a new comparison. Record the governing profile before counting cases. Never claim a Prime convergence result from a Chiron pass.

### III. The Panoptic Tunnel

Let $B$ freeze the source, accepted interpretations, allowed environment, observation horizon, instrumentation, oracle and dependency revisions. Let $H_B$ contain the histories under investigation, **including faulty histories**. A legal stimulus can produce an illegal effect. Restricting histories to successful implementations would prove the result by assumption.

A history has a causal order. At minimum distinguish commission, setup, stimulus, producer effect, crossing, recipient read, durable consequence and cleanup when applicable. Record identity and multiplicity even when payloads compare equal. Concurrent events may be incomparable.

For each duty $i$, define a total semantic question $q_i:H_B→V_i$. Include applicability in its answer. For instance, a duty may be inapplicable, satisfied or violated. Let $Q(h)$ be their vector, including explicit join questions. The tunnel emits evidence $T(h)$ independent of the desired answer. A usable observer must be able to compute a decoder $D$ from those records.

$$
D(T(h))=Q(h) \qquad (h\in H_B).
$$

**Theorem 1 · Sight.** A set-theoretic decoder on the image of $T$ exists exactly when

$$
T(h)=T(k)\implies Q(h)=Q(k).
$$

**Proof.** Apply a decoder to equal records to obtain equal answers. Conversely take any observed record $e$ in the image. Every history mapping to $e$ has the same answer by hypothesis. Define $D(e)$ to be that unique answer. This is well defined and gives the required equality. ∎

Existence alone supplies no executable decoder. Supply a checked reconstruction rule, a finite lookup table or another effective construction. An incomplete record supports only answers shared by all compatible histories. Return `MISSING_EVIDENCE` for the rest. A record inconsistent with every modeled history is an instrumentation or model discrepancy. Reject it for adjudication.

**The first blind pair.** Both histories show a passing weight, passing displacement and one receipt. In one history all three events bind crown A. In the other the bath event binds B. Erasing crown identity yields equal evidence and different answers. By Theorem 1 no amount of repetition with that observation scheme can decide the join. Add independently checked custody evidence at the bath and at receipt. A copied producer label alone leaves the substitution possible.

**Absence has a cost.** To assert zero writes, bind a complete effect channel, the affected keys, a start snapshot and a justified end condition. A timeout proves only what the observation contract makes observable by that deadline. A missing logger and a silent writer can otherwise cast the same shadow.

### IV. Multipropositional coverage

Write the treasury promise over a single commission $c$ with one designated crown $a$. Let $W_c,B_c,R_c$ be the multisets of qualifying weighings, baths and treasury reads. For this example the law requires exactly one of each, in order.

$$
J_c=[|W_c|=|B_c|=|R_c|=1]\land
[\operatorname{id}(w)=\operatorname{id}(b)=\operatorname{id}(r)=a]
\land[w\prec b\prec r].
$$

Evaluate the latter clauses only after uniqueness supplies $w,b,r$. Bind the authorized recipient separately. Preserve raw failed attempts for any prohibition or retry rule. An implementation that checks three independent existential statements permits three unrelated witnesses. The shared variables are the cord.

**Constructing the inventory.** Enumerate subject, operation, object, parameter domain, predecessor, successor, dependency state, failure site, effect, witness and recipient. Check syntax and arity, then types, then sequencing and effects. Store the rejected region and rule. A reachable malformed request with specified rejection becomes a negative test. An impossible environment needs a proof of exclusion. An unresolved case remains open.

Let $X$ be the declared experiment space. For each $x$ use independently specified factors $p_1(x),…,p_n(x)$ with finite ranges. These may include controlled fault injections. Actual outcomes are observed separately. For each required group $I$ retain the feasible tuples

$$
F_I=\{(p_i(x))_{i\in I}:x\in X\}.
$$

Freeze the group family $\mathcal G$ from the contract and fault hypotheses. Include every required higher-order interaction, even if most groups are pairs. Each obligation $(I,v)$ requires a **single bound experiment** exhibiting $v$, with its applicable assertions evaluated. A temporal or metamorphic obligation may define that experiment as a linked bundle of runs. Freeze its linkage first. Never splice unrelated rows after execution.

For qualified evidence $E$, let $K_I(E)$ be the subset of $F_I$ with such witnesses. Report $|K_I(E)|/|F_I|$ per group alongside the actual missing tuples. A proved empty group is inapplicable. Unknown feasibility prevents an exact denominator. Separate exercised, correctly adjudicated and conforming rows. A witnessed violation exercises a case and still fails the candidate.

**Why the third proposition matters.** Let $A$ mean the seal is valid, $B$ that custody is continuous and $C$ that the recipient is authorized. All eight settings are feasible. The correct release rule is $A\land B\land C$. Test only $000,011,101,110$. Projection onto any two coordinates gives $00,01,10,11$ exactly once. The constant-denial implementation passes every row. At $111$ it breaks the promise. Thus even complete pair coverage can miss the only positive case. Adding $111$ kills constant denial. It still leaves three rows untested against arbitrary faults.

### V. Mathematical reduction

The balance has two pans. One holds a **model** of what should happen. The other holds the **possible behavior** of what will be built. An equality on the first pan alone cannot license a universal claim about the second.

Fix a scope $X$, a family $\mathcal M$ of allowed implementations or explicit fault models and a finite signature $s:X→S$. Include mandatory case distinctions, applicability, interaction values, expected comparisons, forbidden effects, join requirements and any mandated provenance distinctions. Use normalized relations such as “same crown” only where an authorized renaming preserves the law. Keep raw identities in the evidence.

Define $x\sim y$ iff $s(x)=s(y)$. Equality gives reflexivity, symmetry and transitivity. The nonempty fibers therefore partition $X$. For each $m\in\mathcal M$ let $V_m(x)$ be the vector of semantic verdicts for the experiment, including any required contrasts. With nondeterminism, include the schedule and seed in $x$ or prove the result for all allowed outcomes. One sampled schedule cannot stand for the rest without that proof.

**Reduction certificate.** For every proposed merge establish

$$
s(x)=s(y)\implies
\bigl(O(x)=O(y)\ \land\ \forall m\in\mathcal M,\ V_m(x)=V_m(y)\bigr),
$$

where $O$ names the complete set of obligations the experiment can discharge, including independent execution requirements. For an infinite domain, supply a symbolic argument. For a finite model, enumerate or check the negation for a separating pair. A timeout leaves the merge unproved. A separate-run requirement prevents sharing that run even if all semantic answers agree.

**Theorem 2 · The lever.** Suppose each nonempty class has one executable representative in $R$, the certificate holds, and every representative has a faithful, complete tunnel and correct independent comparator. For any fixed $m\in\mathcal M$,

$$
\bigcup_{r\in R}O(r)=\bigcup_{x\in X}O(x),
\qquad
(\forall r\in R,\ V_m(r)\text{ passes})
\iff (\forall x\in X,\ V_m(x)\text{ passes}).
$$

**Proof.** Since $R\subseteq X$, its union is contained in the full union and a universal pass restricts to $R$. For the reverse directions choose arbitrary $x$. Its class contains $r$ with equal signature. The certificate gives equal obligation sets and verdicts. Every obligation at $x$ occurs at $r$ and any failure at $x$ occurs at $r$. Theorem 1 and the comparator premise make the observed representative verdict faithful. Apply this argument to every $x$. ∎

**Sharp limit.** Suppose a skipped input $z$ can behave independently. Construct a program agreeing with the reference everywhere except $z$, where it reverses a required Boolean answer. Every retained row passes. The program violates the certificate for $z$ and its representative. Consequently a black-box claim over arbitrary programs needs every independently variable point or a further justified restriction. Identical expected outputs, similar prose and green samples supply no such restriction.

**A useful sufficient condition.** If all admitted programs receive only $s(x)$, begin in the same abstract state, have no other distinguishing input, and execute deterministically, their outputs coincide on each fiber. If the oracle and obligations also factor through $s$, the certificate follows by substitution. Audit clocks, caches, hidden state, side channels and setup before invoking this argument. Reopen it whenever a new read becomes possible.

### VI. The smallest honest suite

After lawful reduction, let $U$ be the finite set of remaining witness obligations. Let $C_j$ be the obligations a candidate experiment or inseparable bundle $j$ can cover, with positive cost $c_j$. For simple shared witnesses solve

$$
\min \sum_j c_j z_j
\quad\text{subject to}\quad
\sum_{j:u\in C_j} z_j\ge 1\ (u\in U),\qquad z_j\in\{0,1\}.
$$

Include separate constraints for distinct witnesses, isolation, incompatibilities and budgets where required. A bare count cannot enforce independence. A unit-cost objective minimizes experiment count. If the model cannot share setup additively, price bundles or model the setup separately.

**Proof of scope.** A feasible selection supplies at least one planned witness for every row by its inequality. Conversely any covering selection satisfies every inequality by assigning one to its selected columns. The objective equals its cost. Hence an exact optimum is cheapest among those encoded selections. This argument establishes planned coverage only. Rebuild the incidence table from receipts after execution. A skipped assertion contributes nothing. A greedy solution needs a matching lower bound or an exact certificate before it can be called minimum.

**Composition.** Where the claim concerns all points, retain a witness for every class required by Theorem 2. Set cover over a weaker list of interactions alone proves only that list. For a parent promise $P$ require

$$
\left(\bigwedge_i G_i\right)\land J\implies P
$$

over the admitted histories, with child guarantees $G_i$ and independently witnessed join $J$. Seek a history satisfying every premise and violating $P$. If found, repair the decomposition. Otherwise a proved implication lifts the child results one level by modus ponens. Induction from the leaves of a finite acyclic decomposition gives the root. Cyclic behavior needs an invariant and an exit argument or an explicit bound with a residual.

### VII. A complete assay in twenty-four worlds

The king commissions a release gate. Three independent checks $A,B,C$ govern release. The display ribbon comes in three colors. The gate receives only three bits. The ribbon is attached after the decision, with no feedback. This miniature concerns the gate alone. The custody history that produced $B$ requires its own tunnel.

There are $2^3·3=24$ inputs. The signature is $(A,B,C)$. Each fiber contains three colors. Every admitted gate is a pure Boolean function of those bits. The expected result and the eight required tuple obligations also depend only on the bits. The sufficient condition in §V proves the reduction to eight. Each experiment witnesses one triple, so eight is a lower bound. The table attains it.

| A | B | C | Release | A fault exposed at this row |
|---|---|---|---|---|
| 0 | 0 | 0 | 0 | Permit when every check fails |
| 0 | 0 | 1 | 0 | Trust recipient alone |
| 0 | 1 | 0 | 0 | Trust custody alone |
| 0 | 1 | 1 | 0 | Omit seal |
| 1 | 0 | 0 | 0 | Trust seal alone |
| 1 | 0 | 1 | 0 | Omit custody |
| 1 | 1 | 0 | 0 | Omit recipient |
| 1 | 1 | 1 | 1 | Deny always |

A stronger lower bound follows even without an explicit triple quota. For each triple there exists a gate differing from the law at exactly that triple. Omitting it admits that gate. If the ribbon becomes readable, a gate denying only a blue $111$ defeats the old proof. Reopen the equivalence, even if the old suite still passes.

#### Executable proof check

Run this block as Python 3. It exhausts all 256 three-bit Boolean functions, checks the pairwise counterexample, demonstrates necessity of each representative and exhibits the broken ribbon assumption. It checks the finite model. It cannot establish the wiring of a deployed gate.

```python
from itertools import combinations, product

bits = list(product((0, 1), repeat=3))
worlds = list(product(bits, ("gold", "white", "blue")))
reps = [(x, "gold") for x in bits]
law = {x: int(all(x)) for x in bits}
even = [x for x in bits if sum(x) % 2 == 0]
for i, j in combinations(range(3), 2):
    assert {(x[i], x[j]) for x in even} == set(product((0, 1), repeat=2))
assert all(law[x] == 0 for x in even) and law[1, 1, 1] == 1

def accepts(gate, rows):
    return all(gate(x, color) == law[x] for x, color in rows)

survivors = 0
for outputs in product((0, 1), repeat=8):
    table = dict(zip(bits, outputs))
    def gate(x, color):
        return table[x]
    assert accepts(gate, reps) == accepts(gate, worlds)
    survivors += accepts(gate, reps)
assert survivors == 1

for omitted in bits:
    def mutant(x, color):
        return law[x] ^ int(x == omitted)
    assert accepts(mutant, [r for r in reps if r[0] != omitted])
    assert not accepts(mutant, reps)

def leaking_gate(x, color):
    return law[x] ^ int(x == (1, 1, 1) and color == "blue")

assert accepts(leaking_gate, reps) and not accepts(leaking_gate, worlds)
print(len(worlds), len(reps), 2 ** len(bits), survivors)
```

Expected output is `24 8 256 1`. The surviving truth table is unique. Many implementations can realize it.

### VIII. The scaffold of a commission

**Before generation.** Pin source spans, independent oracle derivation, profile, epoch, budgets, declared domains, known exclusions, failure routes and observation horizons. Freeze the expected inventory independently of the implementation. When a source leaves a slot unresolved, keep the surrounding constraints fixed and return the disputed choice to its owner.

**At each port.** Challenge interior, endpoints, empty, excess, mistyped, absent, extra, duplicate, reordered, stale and misdirected records. For effects interrupt before and after commit, lose acknowledgment, replay, conflict and cancel. For loops include legal zero, one, maximum and overflow. Record applicability and reasons. Preserve the Prime P06 calibration for clipping to $[1,3]$. Inputs $0,1,2,3,4$ must yield $1,1,2,3,3$. Identity fails at the extremes and constant two fails at both bounds.

**For each assertion.** Supply setup, stimulus, independently derived expected observation, forbidden effect, comparator, monitored interval, cleanup and evidence of execution. Qualify the test against a lawful fixture and a decisive adverse fixture. A crash before comparison cannot kill a mutant. A test that always passes or always fails cannot qualify. Freeze accepted tests and source together before candidate planning. Candidate execution earns separate evidence later.

#### Example witness card · the exchanged crown

```yaml
occurrence: treasury/commission-17/custody/join
source: "Section IV, J_c, authorized crown A"
profile: Chiron
fixture: two individually valid crowns A and B
setup: open isolated ledger and bind commission 17 to A
stimulus: weigh A, bathe B, request receipt for A
proxy_held_fixed: [weight_pass, bath_pass, receipt_count_one]
required_comparison: "weight.id == bath.id == receipt.id == A"
expected_join: false
forbidden_effect: treasury release under commission 17
observer: custody register and independent treasury readback
horizon: processing complete and pending release queue drained
lawful_control: weigh A, bathe A, receive A
lawful_variation: change display ribbon while preserving custody
cleanup: close ledger and verify no outstanding work
status: OPEN
```

The card is a design fixture. To close it, attach actual revision, run, call, attempt, parent, order, producer, recipient, raw locators and digests, comparator execution, observed effects and cleanup result. A false join is the expected result for the adverse fixture. A real release on that history fails the product.

#### The six judgments of Megistus

Each row needs a forward check from the promise and a backward check from independently observed evidence. Bind each direction to the current revision, premises, falsifier, verifier and verdict. Under Prime R13 record a killed decisive mutant with its proxy fixed and a surviving lawful variation for each passing row.

| Judgment | Walking outward | Walking home |
|---|---|---|
| Necessity | Remove custody equality. Which promise is lost? | Trace the accepted swap to the missing comparison. |
| Sufficiency | Exhibit a valid release and check every prohibition. | Reconstruct one permitted release with no extra write. |
| Discrimination | Change only the bath identity. Preserve legal ribbon changes. | Read actual comparator results for both changes. |
| Composition | Make each workshop succeed while the crown changes. | Recover the mismatched identities at the join. |
| Reconstruction | Bind source, revision, custody events and recipient. | Rebuild the chain from the treasury's independent read. |
| Closure | Add a ribbon read or invalidate a watched absence. | Confirm dependent proofs reopen and compare fresh and incremental results. |

The examiner controls independent fixtures. The producer cannot certify its own passage. Keep hidden controls outside generation. A test-stage pass authorizes the next commissioned stage only. The product still owes execution, composition and delivery evidence.

#### Ledger and stopping rule

Maintain one row per occurrence and duty, with linked class proof, interaction tuple, selected experiment, assertion and receipt. Preserve duplicate occurrences. Count expected, generated, run, discriminated and outstanding duties separately. Record excluded regions, cuts and unresolved feasibility beside the counts. For a frozen finite inventory $U$ and currently qualified set $K$, the exact remainder is $U\setminus K$. Unknown regions outside $U$ stay visible alongside that difference.

| State | Basis |
|---|---|
| `OPEN` | Untouched, cut, skipped or unresolved duty |
| `MISSING_EVIDENCE` | Observation cannot support the required answer |
| `FAIL` | Current counterexample to the claimed property |
| `STALE` | A dependency, observed read or watched absence changed |
| `PASS` | Current, independently supported judgment for the declared scope |

Preserve earlier evidence when a judgment changes. Reopen dependent readers transitively. A failed parent with passing children returns to the split or join. A defective oracle reopens affected tests and downstream plans. On budget exhaustion return the unresolved region, stop reason, last counterexample and responsible owner. Under the Chiron outline's four-round level limit, set aside the open level at that limit. Do not repeat Hecate to manufacture closure.

### IX. The inscription at the exit

The king asked how many crowns Archimedes had tested.

“Eight processions,” he answered.

“But my ledger names twenty-four.”

“Then keep all twenty-four names. Beside each, write which procession answered for it, and why.”

The king pointed to the blue ribbon. “And if tomorrow I give the keeper leave to look at this?”

Archimedes turned the balance over. On its underside he had engraved the names of all the things the keeper could not see.

“Then tomorrow,” he said, “you have changed the proof.”

---

### Source register

- Chiron Constellation Outline supplies the epoch boundaries, one-time case and obligation passes, born-red and born-green gate, level limit and examiner separation.
- [Chiron Pantheon rail](https://github.com/andyfunke/chiron-constellation/blob/pantheon-integration/skills/chiron-constellation/references/pantheon-rail.json), inspected Git blob `73f1287742be93c8f422a1b2845eedb5f668b106`, supplies the capped tree, prohibition on reduction inside Hecate, Megistus TestGen and independent test gate.
- RHA Prime Uberspec Gods, 2026-12-22 supplies R05–R10, P06, R13–R14, R35 and R87–R88. These govern the Prime profile, including its separate patron admission procedure.
- RHA Uberspec 7.3 supplies the preceding R09 enumeration and independent oracle baseline.

The proof is conditional on the declared model, faithful instrumentation, complete obligation mapping and justified reductions. The finite assay demonstrates those claims inside its explicitly defined universe. No passage in this document certifies a live implementation.
