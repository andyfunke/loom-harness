# Canvas Compose and local inference

Launch the full app from the unpacked directory with Node 22+ and npm.

```
node atlas/start.mjs
```

Open http://127.0.0.1:8731/ in a browser on that machine. First launch downloads the node-llama-cpp CPU runtime and a [Qwen3-1.7B Q4_K_M model](https://huggingface.co/unsloth/Qwen3-1.7B-GGUF) (1.11 GB, Apache 2.0). Allow about 2 GB for the installation plus package caches. Files are stored in .atlas-model beside atlas. The launcher checks the downloaded model checksum. Set ATLAS_MODEL to use an existing compatible Qwen3 GGUF. Use ATLAS_PORT to change the loopback port. For the API alone run node atlas/server.mjs. Opening the HTML by itself supports built-in graph rules and file import. It labels fallback mode explicitly.

## Ask Atlas

Type a question or request in the freeform box. Enter submits. Shift+Enter inserts a newline. Try “Which input has the most competing producers?” and “Narrow this overlay to routes touching horus.settle”. Review the proposed steps, then choose Apply change. Switching away or dismissing does not apply the proposal. Left and right traverse the resulting states.

The model receives the request, active filters, current layer instructions, aggregate counts, selected patterns, matching route examples and neighbor IDs. It sees a limited context. Atlas computes direct neighbors and the largest collision from current routes, validates proposed operations and previews changes. Model answers can be wrong. No returned text is evaluated as code. When local inference is unavailable, recognition is limited to built-in requests. An embedding application may set window.AtlasInference to an async function accepting {question, context, commands, options} and returning {answer, steps}. Steps are strings from options.

## Layers

Artifact and Construction retain their own selections. Compose starts with the current Construction routes intersected with routes that have two known artifact owners. The installer boundary has no artifact owner. Source ownership is a structural projection. The replay supplies no runtime evidence.

Janus adds a canvas downstream of the selected one. Change its base to any earlier universe, then ask for ordered operations. Acyclic references keep evaluation finite. Jumble changes the order and adds an operation when fewer than two exist. Station labels on the ring add filters. The outer ring shows Construction coverage, the inner ring Artifact coverage. The colored lines show resulting routes. Select a pattern to highlight its members and open a route to inspect its contract.

- A collision groups distinct producers feeding one target port. Guards can keep them mutually exclusive.
- An idiom repeats an output/input name pair across at least two directed station pairs.
- A trope repeats a source-to-target clade transition across at least three producer stations.

Capture stores the current recipe, layer route IDs, output routes, pattern groups, highlighted group and matched event IDs. Export JSON to preserve the record independently. Exploit captures first and opens a downstream canvas restricted to that group's route IDs. It performs no external mutation. Changing upstream filters recomputes downstream canvases. Captures remain frozen. History with imported evidence stays in tab memory. Exported files may include sensitive identifiers.

## Analytics API

The companion listens on loopback only. Any local process can access this unauthenticated service. Do not expose the port to a network. POST accepts application/json up to 16 MiB. The service holds only the latest item per endpoint in memory until stopped.

| Path | Methods | Content |
|---|---|---|
| /api/v1/manifest | GET | Pinned I/O manifest |
| /api/v1/rha | POST, GET | Construction snapshot |
| /api/v1/artifact | POST, GET | Artifact snapshot |
| /api/v1/capture | POST, GET | Explicitly shared atlas.compose/v1 capture |
| /api/v1/infer | POST | Model request using the Ask Atlas interface above |

Send two chiron.atlas.snapshot/v1 reports, then choose Compose → Flux reports → Pull API reports. Alternatively use the two file inputs. The RHA input shares the Telemetry session. Use Matched flux only to restrict results. For a saved capture choose API ↑ to share it, then retrieve it with GET. Capturing alone keeps it in the page.

```
curl -H 'Content-Type: application/json' --data-binary @rha.json http://127.0.0.1:8731/api/v1/rha
curl -H 'Content-Type: application/json' --data-binary @artifact.json http://127.0.0.1:8731/api/v1/artifact
curl http://127.0.0.1:8731/api/v1/capture
```

Flux matching uses bound atlas.route rows from both reports. They must agree on manifest route, run, epoch and source revision, with distinct event IDs. Unbound routes and unmatched events are excluded. Each matching pair counts separately. A timestamp delta is Artifact minus RHA in milliseconds where both observations have zoned timestamps. This measures correlation only. Two reports of the same event are not independent evidence. Different artifact architectures require an adapter to map their ports to the Atlas manifest.

The in-page JavaScript API exposes Atlas.manifest(), Atlas.report('rha' or 'artifact', snapshot), Atlas.layers() and Atlas.capture(). The manifest includes current drafts. Atlas.capture() returns a detached JSON-compatible snapshot. Use JSON.stringify to serialize it.

### Direct input

For exact control, type instructions into the same box, separated by semicolons or newlines. For example, `Overlay Artifact; Station horus.settle` merges the current Artifact selection into the canvas and narrows the result to one station. Direct instructions work offline. Numbered layers start at 0 for Construction and 1 for Artifact. The preview names the operand before anything changes.
