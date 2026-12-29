# From approved Workshop draft to local delivery

Genesis supplies measurements and counsel to the [shared Governer through Chiron](AdaQualification.md). Keep examiner, repair and ROOT evidence separate.

**Already have a failure or a patch request?** Follow [Healing](../skills/chiron-constellation/references/healing.md) before starting any new construction. A bound examiner rejection can go to Horus through Ada's explicit `heal` decision. Return copies under the live Flash ticket's patch_stage. Preserve the original failing example for independent re-examination.

Use [genesis.py](genesis.py) directly for new local Python tools. It binds the registered Horus host, builds the Legis input, runs the native central report and delivers a directory of modules. An agent supplies the creative work at live tickets. No custom host, fixture or prewritten responses. For a different runtime use [host binding](../skills/chiron-constellation/references/host-binding.md) and disclose any missing binding.

## Bind owner approval

Only after explicit approval and go, create runs/plan.json. Use the actual approval, SHA-256 of draft.md and an ordered object of feature cards. Cover every final Megistus rule ID. Split independently testable features, preserve their real dependencies and include a usable entry point. Example shape only:

~~~json
{"approval":"<actual owner words>","draft":"<64 hex>","cards":{
 "First":{"after":[],"rules":["K1"],"export":"parse(data)"},
 "Second":{"after":["First"],"rules":["K2"],"export":"render(parsed)"}
}}
~~~

Use PascalCase alphanumeric card names with unique lowercase Python module names. Avoid standard library names. Declare earlier cards in after. One named export contract per card may describe multiple functions. Use prose rule values in Workshop. Run in the fresh checkout with runs/package materialized by Workshop. On Windows run construction in WSL Ubuntu. Use Python 3.11+, Git, Node, Pyright and the [prepared False Battery](README.md). Set FALSE_BATTERY_HOME to the pinned checkout at 11dd53b0e8fdacfb362066a3314303fb65ce384b and put runtime/bin on PATH. Reuse a verified local offline battery and runtime if available. Keep jobs serial per battery.

~~~sh
python3 -B recovery/genesis.py runs/workshop-2 runs/plan.json build1
python3 -B -u recovery/genesis.py runs/workshop-2 runs/plan.json build1 --go
~~~

First inspect runs/build1.md and its generated R numbers, modules and edges. The first command only prepares the approved input. The second stays alive. Let it yield while serving requests. Use a new alphanumeric ticket per job.

## Serve the live inbox

At AWAIT read runs/build1/inbox/TICKET.json, its slice, procedure, standing rules and relevant earlier products. Write the answer via atomic rename to inbox/TICKET.answer **inside that run**, JSON {"ticket":"TICKET","value":VALUE}. Never answer in advance. The following describe VALUE.

* hecate.enumerate takes {"title":"suite","children":[{"title":"...","spec":"R01","given":"...","when":"...","then":"..."}]}. Use unique, concrete, nonempty leaves. Number them in order starting at 01. Include a ROOT behavioral test for every crossing and the whole application.
* megistus.testgen and megistus.root_integration_testgen take {"files":["tests/First/test_first.py"]} or {"files":["tests/ROOT/test_root.py"]}. Create the named files in runs/build1/staging/ before replying. Use unittest with exactly one test_p01_description method per sentence in order. For each First to Second crossing include a ROOT method named test_pNN_first_second_description that actually passes the output to the recipient. These methods run early, so import modules inside methods. Feature tests run with only their own module available. Keep dependencies at explicit function boundaries. ROOT receives all module directories on the import path. Test the actual entry point.
* megistus.lower_plan takes {"files":["own/First/plan.md"]}. megistus.lower_code takes {"files":["own/First/first.py"]}. Stage under the same staging directory. Use the actual card name and lowercase module name. Include any local entry point or user guide as additional files in the appropriate card. Never replace an already submitted file. For a command line tool document how to invoke the delivered copy with its sibling modules.
* examiner.independent requires a fresh independent agent. Ask for one from the invoking host if necessary. Give it the ticket, approved input and candidate. It must independently exercise the assembled tool and verify every candidate digest. Return its actual {"ticket":"TICKET","candidate":{...},"checks":"observations","unsatisfied":[],"verdict":"PASS"} inside the envelope only on genuine success. For a failed candidate return the same ticket, candidate and observed checks with verdict FAIL and a nonempty unsatisfied list. Each finding needs name and why, plus epoch when known. Horus checks witness identity separately from the product verdict. A valid rejection supplies findings for healing and bars join and delivery until a newly gated candidate passes independent examination. Preserve the failed run. Other unbound operations require explicit evidence under the live reply contract and remain held if unsupported.

The host runs selected ROOT tests at each crossing and the full ROOT suite against the assembly and delivered files. A full report, independent witness and native battery are required. Inspect delivery.json, delivery/, report/report.md, receipts/records.jsonl and audit.json. Keep all HOLD and FAIL history. The audit checks exchange identity separately from qualification.

## Recovery

After a stopped process use the same command and --go --resume. Never run two writers. The host retries transient checkpoint permissions, binds canonical LF bytes and checks the manifest and owned file hashes. It can reconcile interrupted read-only gate and examiner calls before delivery and requests a new witness. It refuses uncertain side effects or a preexisting delivery directory. Preserve the session and report unresolved work. A semantic defect needs repair and qualification, never a forced pass.

## Ada governs the continuation

The Genesis adapter binds the pinned Horus runner through [governor.py](../skills/chiron-constellation/scripts/governor.py). Horus writes the execution journal, Parallax cast, decision references and native contracts. Clean guards still run by rule. The independent examiner remains separate. After examination expect one more live request at TICKET-ada.json before release. Read the registered Lovelace procedure, approved source, actual result, examiner checks and applicable witnesses. Compare local progress with the owner's objective. Return TICKET-ada.answer with the original ticket in the normal envelope. Its value must contain decision (accept or hold), imminent, epochal, alternative, reason and next_trigger. Explain the concrete effect and any remaining uncertainty. Never give credit to an unobserved recipient. Unknown reliability stays unqualified. Hard stops cannot be overridden by the answer.

For an authorized budget optionally include allowance in the plan with positive integer calls, tokens, input and output. Input and output reserve a maximum per invocation. Unknown usage consumes the reservation. At a settlement the governor protects room for a full select, execute and review plus the native three closing reservations. A stopped run preserves its partial continuation. With no declared budget the native allowance contracts remain HOLD.

The built-in measurements cover returned records, actual crossing tests, report outcomes, examiner identity and delivery. Only comparable measures share history. A missing required effect, a conflict or an exhausted method can withhold admission. Additional measurement adapters can supply comparable point triples, alternative availability, retained population, paired predictions and resource limits. The adapter must own those observations outside the worker. A blocked lane requires new evidence. The host never automatically resends an uncertain effect. Domain-specific followup actions need their own binding.

The Chiron startup check binds the source, admitted cards, installed rules, receipt channel and observer. Code and wiring compare all currently frozen test digests at both ends. The enumeration guard is scoped to the registered call and accepted case list in its lane. Unseen work outside the dispatch interface cannot be certified. The standing instruction bytes are verified. R.rules remains HOLD for semantic compliance. No probability, utility, token use or independent downstream effect is inferred from a successful return.

## Qualification

Run python3 -B recovery/qualify_governor.py freshName with runs/package installed. The ten paired controls exercise actual Horus settlement calls on a bounded pack-and-reader fixture. Each pair uses the same disturbances with and without governance. The test driver reads the stored disposition before selecting a permitted followup. A probe is a finite calculation in this fixture. No additional Patron execution, independent examiner, full build or external publication is claimed by those controls. See runs/freshName/report.json and each session's native records. A product regression is a separate test.

## Read-only Patron consultation during Ada review

If the assembled result leaves a consequential uncertainty, Ada may return decision consult, patron (one of the ticket's consultation_options) and question in the -ada envelope. A trajectory informs the choice. Select the recipient explicitly when requesting a consultation. An exceptional acceptance needs a fresh host observation of the original obligation. Only read-only ROOT trace and observation have this binding. Other unresolved actions hold. Never use this to bypass a hard stop. An allowance-bound run holds for separate child authority.

The same process emits a live Workshop request under consultations/CALLER. Use its .request.json and .reply.json protocol and provide the Patron's required fields plus value.finding. A proposed comparison can trigger Archimedes. Do not edit the product. On return, read the -resolve.json request containing patron_return and answer in -resolve.answer with all normal Ada decision fields plus consumed_ticket naming the last child ticket. Reconsider advancement against that finding. Hold on unresolved owner authority or a needed product change. Only the actual parent review can resume the suspended caller. A child cannot ship.

## Stalled Megistus crossing

On confirmed recurrence at megistus.testgen, return value.stalled with obstruction, history (settled attempts), controls, negative (indispensable negative evidence), imminent, epochal, alternative and any ancestors. Preserve the current ticket. Never use a stall to bypass owner authority. On -govern, act as informed Lovelace using the bound procedure. Return binding unchanged, move (fresh for direct solution, other for an authorized alternative within this crossing, or a listed hold), operand, expected, reason and fallback. On the new -intervene ticket return binding, program and files through the normal staging rules. The fresh request omits spent history. Do not preload replies. A held or interrupted claim needs reconciliation. The receiver checks bytes before the ordinary Born filters. A read alone earns no qualification.

The same stalled envelope applies at megistus.root_integration_testgen, megistus.lower_plan and megistus.lower_code. The latter two project to the plan and code origins. At megistus.gates the wire gate checks the directed multiset against central rows and individual edge readers. A missing observation after an earlier wire attempt permits observe or a hold only. Horus reruns the actual frozen edge tests and rechecks protected neighbors. Negative results cannot be overridden. Separate independent examination remains required.

## Matched recovery controls

Run python3 -B recovery/qualify_recovery.py FreshName against the materialized package. Each arm uses a fresh native session and an identical source and prefix within its pair. The trace arm probes two known inputs against a fixed damaged reader. The alternate arm replaces a spent calculation with a direct computation using only the requested units and pack size. Each has a withheld comparison under the same three-step ceiling. These are deterministic fixture effects. No independent model authorship, field reliability or cost estimate follows. Read report.json alongside each native journal.

## Native recovery handshakes

On both -govern and -intervene replies include ticket again inside value, consumed true after reading the bound request, and evidence naming the observed input, alongside the existing binding and required fields. A reply without these is unbound. Each nested exchange uses the existing Horus receipt ledger with its parent execute ID and exact request and reply references. The audit lists these separately from main AST steps. A passed R.bound checks the reply shape, not independent semantic uptake. Older runs retain parent-only status. Count one R.run per exchange. Contract HOLD rows are not counts of stopped jobs. A rule bypass did not call a worker.

## Luna inbox

With explicit permission to send the approved source, scoped files, procedures and requests to Codex, add
`--luna` to the go command. Install an authenticated `codex` CLI in the running environment.
This includes Ada and any permitted child Workshop. The agent returns text copies only.
The host stages files and retains normal Horus ownership, repair and rollback checks.
Examination uses a fresh temporary copy of own/ with read-only shell access.
Review the actual command transcript in the ticket's .luna/return.json alongside the verdict.
A successful command alone cannot establish coverage. Only use trusted local projects.
An incomplete .luna directory holds that attempt for reconciliation. Never delete it to retry.
