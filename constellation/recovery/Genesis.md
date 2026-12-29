# From approved Workshop draft to local delivery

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
* examiner.independent requires a fresh independent agent. Ask for one from the invoking host if necessary. Give it the ticket, approved input and candidate. It must independently exercise the assembled tool and verify every candidate digest. Return its actual {"ticket":"TICKET","candidate":{...},"checks":"observations","unsatisfied":[],"verdict":"PASS"} inside the envelope only on genuine success. Preserve any failure. Other unbound operations require explicit evidence under the live reply contract and remain held if unsupported.

The host runs selected ROOT tests at each crossing and the full ROOT suite against the assembly and delivered files. A full report, independent witness and native battery are required. Inspect delivery.json, delivery/, report/report.md, receipts/records.jsonl and audit.json. Keep all HOLD and FAIL history. The audit checks exchange identity separately from qualification.

## Recovery

After a stopped process use the same command and --go --resume. Never run two writers. The host retries transient checkpoint permissions, binds canonical LF bytes and checks the manifest and owned file hashes. It can reconcile interrupted read-only gate and examiner calls before delivery and requests a new witness. It refuses uncertain side effects or a preexisting delivery directory. Preserve the session and report unresolved work. A semantic defect needs repair and qualification, never a forced pass.
