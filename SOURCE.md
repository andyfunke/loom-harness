# Source

The base of this tree is a snapshot of `chat/`, `docs/`, `examples/` and `.github/` of the private repository `andyfunke/via-harness`, `main` at commit `54eb64db8cb02c6dc936598316480ccf558b039a` (2026-12-24), copied without history. Loom's own work sits on top of it.

Loom's own files and changes:

- `test-grammar/`: the test grammar, kept here.
- Run in the window: `chat/src/main/make/runs.js` (one run at a time, its folder, state and report), `runview.js` (the report as plain data), `redact.js` (a saved key never leaves the run manager), `chat/src/core/commands/runs.js`, `chat/src/ui/run.js` and the Run view in `index.html`.
- Engine hooks in `chat/src/main/make/job.js` and `host.js`: each position is reported as it is answered, a run can take its caller's connection, and thinking is dropped where an endpoint cannot control it.
- `chat/scripts/pin-engine.js` (pins the engine to a commit and writes `engine-lock.json`) and `chat/scripts/prove-wiring.js` (drives the pinned engine once against a scripted stand-in model).
- `chat/test/fixtures/scripted-model.js`: a scripted stand-in for a model and its judges. It is a script, not a real judgment.
- New tests beside the base ones: `run-*.test.js`, `pin-engine.test.js` and `test/e2e/run-window.spec.js`.
- Throughway inspection: `chat/src/main/throughway/` (observation contract, journal, projection, recording), Atlas window files under `chat/src/throughway/atlas/`, observer hooks in `runs.js`, `job.js`, `host.js` and `patrons/files.js`, and tests `throughway*.test.js` plus `test/e2e/throughway-atlas.spec.js`. The model used in those proofs is a scripted stand-in, not a real judgment.

`SHA256SUMS` lists the sha256 of every tracked file except itself (`sha256sum -c SHA256SUMS` checks it).
