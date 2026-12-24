# Atlas manifest, keyed

This folder holds the Chiron Atlas as rebuilt for the pinned engine (`v3/`) and our adapter package around it (`ours/`). Nothing here is loaded by the app.

- `v3/` is the Atlas reference tree rebuilt for Chiron bb295b5, with one fix: `adapter.py` now pairs each consumed event with the returned event of the same attempt, and `test_adapter.py` has a test for it. It replaces the earlier `v2/` tree, which is not included. `rail.json` is the engine's rail at bb295b5, and `io-manifest.json` is regenerated from it by `node build_manifest.js`.
- `ours/` is our adapter package: `overlay.json`, `id-map.json`, `adapters/`, `slots.json`, `proposals.json`, `sources/`, `tools/`, and `MANIFEST.md` (read it first).
- `ours/io-manifest.keys.json` gives every station, port, route, type adapter, dynamic edge and engine contract a hash key (340 items) and a revision, with one root key. Keys come from `ours/keys.py` and never by hand. Root: `atlas:a3c29fba34878b7164d1`.
- Not included: the saved runs under `ours/replay/` and the frontend ledger under `ours/io-ledger/` with its evidence. They hold recorded run data. The ledger was made at Chiron 268f0c4 and is not rebuilt.

Check everything (Python 3 with `jsonschema`, Node 24), from this folder:

```
(cd v3 && node build_manifest.js --check && python3 -B test_adapter.py && python3 -B test_collect.py && python3 -B test_ast.py && node test_clades.js && node test_patterns.js && node test_permute.js)
(cd ours && python3 -B tools/validate.py . ../v3 && python3 -B test_keys.py && python3 -B keys.py check io-manifest.json overlay.json io-manifest.keys.json)
```

`keys.py check` prints `{"problems": []}` and exits 0 when every key and revision matches the manifest; `keys.py get` returns one item by key.
