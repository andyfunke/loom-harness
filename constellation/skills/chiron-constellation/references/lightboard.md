# Lightboard on Horus

[Lightboard](https://github.com/andyfunke/lightboard/tree/45be861861aef4468141c56b633dfc451efb2473) owns a separate SQLite journal. Chiron still binds Horus to the registered operator. Inside that call the dispatcher supplies the current ticket, revision and phase to a local Lightboard scope. Native occurrence counts, receipts, retries and completion predicates remain under Horus. A decision may withhold an action before its handler starts.

## Attach

Use a trusted checkout of the linked revision. Set LIGHTBOARD_ROOT to its absolute directory and CONSTELLATION_LIGHTBOARD to an absolute private storage prefix (one database per workspace under PREFIX.d). Run the usual Workshop or host command. Both workers and host must agree on paths within the executing OS. Windows paths and WSL paths differ.

For a local checkout you can instead clone the pinned revision at `runs/lightboard` and create an empty `runs/lightboard.enabled` marker. Each undertaking receives a random root in its private `lightboard.json` and a separate journal in a sibling `.lightboards` directory. Remove the marker to detach. Setting CONSTELLATION_LIGHTBOARD to `off` disables automatic attachment for a process. The loader verifies the bytes of the external Host and Ledger before execution. Changed or missing bytes under an active attachment stop the operation. Detached operation needs no Lightboard install.

## Evidence

The board records each host checkpoint separately from the reply. Workshop validates the reply inside the Lightboard reader. A failed reader leaves a reader_failed event. Check the native audit and draft separately to establish settlement. Do not use the board alone as proof of delivery.

Use python -B skills/chiron-constellation/scripts/lightboard_link.py --work SESSION --audit to inspect an attached session. To export to Atlas replace --audit with a fresh output folder. Historical readers are documented in recovery/history/README.md.
