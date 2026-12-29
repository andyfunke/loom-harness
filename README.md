# Loom Desktop • Windows x64 development candidate

This is a local integration build. Product qualification is open. Do not rely on it to qualify or release generated software.

## Native Workshop and Genesis

Ask Loom to create software or use `/workshop` followed by the premise. Use `/answer` for an owner question. Review the resulting draft and approve its displayed digest. Only `/build` requests construction. An altered draft requires new approval.

For local Python projects, point `LOOM_GENESIS_HOME` at the prepared Ubuntu directory containing `battery` and `runtime`. Set `LOOM_GENESIS_WORKERS` before launching Loom to elect a positive number of Horus worker slots. The default is one. The process approval displays the count. Horus schedules independent work up to that limit. Inference requests still pass through the caller's authorized channel and may be served sequentially. Generated Python and tests run with your Ubuntu permissions. Use only a trusted, prepared environment.

A verified delivery produces a project ZIP. The existing `/exe` command can separately package a self-contained Python source file after compiler approval. Multi-module projects need their sibling modules preserved.

## LoomGen • Bounded intelligence

Workshop review is opt-in. Save a local primary and an authorized reviewer, then enable automatic Workshop review. If a local reply fails ticket or structural validation, the reviewer can receive that full request once, including the premise, prior work and instructions. This can incur charges. Chat, build and tool grants are separate. Native Workshop judges the selected reply. This setting does not authorize construction.

Discovery-enabled chat starts on a local provider. General chat comparison grants do not authorize exporting a tool request. A host can grant `loomgen.tool` and `loomgen.argument` independently in the pair's routes. Choose `adaptive` for local first, `local` to keep the operation local, `reviewer` for direct scoped review or `compare` for two observations. Conflicting candidates stop. The ordinary desktop does not inherit the active ChatGPT session or create an external connection automatically.

External review requires an explicitly configured HTTPS recipient with input and output prices and a host implementation of `approve_residual(packet)`. The desktop provides an inline, one-request approval panel. Headless integrations withhold by default. Approve only the displayed identifier-selection packet, provider, model and maximum exposure. Identifier names can themselves disclose private information. Only enable this transport for providers whose input tokenization, framing, price bounds and output limits you have verified. The host uses a UTF-8 byte estimate plus framing allowance. A provider overrun cannot be undone. A local timeout stops waiting and rejects late results, but it cannot cancel billing by an external service.

The parent allowance in the local profile admits at most three local inferences and one reviewer inference across the proposal, tool and argument boundaries. The reviewer allowance is 1,024 input tokens, 128 output tokens and 30 seconds. Missing usage stays fully reserved. Inspect `inference_budget` in the host database and the parent-linked events for actual attempts. Provider grants never authorize a process. The local process gate still applies after rejoining.

### Reproduce the examination

Run `python -B -m unittest discover -s tests -p "lv_test*.py"` on Windows. This includes simulated providers. Use a fresh private directory for each campaign and retain generated inputs separately from the runtime.

* `python -B tests/lv_deck.py CAMPAIGN` writes the pinned queue and independent state.
* `python -B tests/lv_trials.py CAMPAIGN RESULTS INSTALL` checks six isolated recipient fixtures, then compares controlled proposals. The projection pass uses captured data. A matching proposal alone cannot establish a delivered effect.
* `python -B tests/lv_trials.py --controls CAMPAIGN RESULTS INSTALL` uses the installed Channel against clean and damaged operands with a test-only allowlist. Use a trusted disposable directory and the same installation.
* `python -B tests/lv_review.py REVIEW INSTALL` emits synthetic questions. Save an independent review keyed by request ID as `replies.json`. Append `forced` to replay controlled local failures or `local` to invoke a separately started loopback model named `loom-lc` on port 1234. Both modes simulate HTTPS from the recorded replies. They cannot measure live external service latency or price.
* The opt-in `tests/lv_holdout.py INSTALL OUTPUT SEAL` requires `LOOM_LIVE_DISCOVERY=loom-lc` and a private JSON seal containing a `pins` mapping from installation-relative paths to SHA-256 digests. It compiles disposable executables and approves only those binaries. Keep model output, profiles and receipts private.

## LoomGen • Installed tools

Enable `/agent-tools on` once per thread and ask your question normally. On a standalone first question with at least two matching name tokens, Loom first asks the model to choose from the matching executables. Otherwise, or if it makes no selection, the general tool prompt lists all eligible executable names. The normal process gate still applies to each individual invocation. Container runtimes retain their existing separate authorization boundary. Turn discovery off with `/agent-tools off`.

When the model asks for context or reports an inability, Loom may ask once more using only executable names that share a word with the request. The model can select a name alone for a default invocation or propose arguments. A name match alone never runs a process. Review the exact executable, its default behavior and every argument before approving. There is no guarantee that a model will identify the appropriate capability or know its syntax.

LoomGen accepts ordinary structured tool requests. It can restore a damaged literal with a single question-mark gap when two anchors identify one unique operand in the request. A model may also request inspection of an identifier argument by supplying an `inspect` object with help arguments, the zero-based argument index and the name of a help section. Only a help switch after a matching command prefix is eligible. Inspect each approval carefully, since even help switches can have effects. Loom checks the executable binding both times.

For a supported indented identifier list, Loom preserves exact matches, normalizes unique spelling variants or asks the configured chat route to select one of the observed identifiers. This can expose the candidate names and the proposed identifier to the configured model. Free-form diagnostics and other command output stay local. A listed identifier can still be semantically wrong. Review the proposed command. Inspected JSON projections check the requested property and basic count shape. Other results return local output directly. Failed commands are never automatically replayed.

Run `python -B tests/loomgen.py` on Windows for the randomized executable and projection controls. The tests simulate inference. The optional `tests/loomgen_live.py` and `tests/loomgen_compare.py` are GitHub-specific evaluation fixtures only. For the live fixture, set `LOOM_LIVE_GITHUB=loom-lc` with your local test model running on port 1234 and run `python -B tests/loomgen_live.py INSTALL FRESH_OUTPUT`. It performs scoped read-only GitHub calls and records model output locally. Use `python -B tests/loomgen_compare.py INSTALL FRESH_OUTPUT NEW_RESULTS` to compare the same captured inputs. Do not reuse receipts from the earlier specialized implementation. A missing or inappropriate proposal may fail these tests.

From a staged source tree on Windows with CPython 3.12 including Tk, start with `python -X utf8 -B loom.py`. In a packaged copy use Loom.exe. The app is local and starts without a provider. Choose Settings for an OpenAI-compatible endpoint. Only enable remote access if authorized to send the selected material and pay the provider. No subscription or key is inherited from the build session. No model is automatically loaded. The headless test interface also supports LOOM_ENDPOINT for an explicitly supplied loopback endpoint and LOOM_MODEL for the model name.

Try /help, /source followed by material, /save example.txt, /runtime or /history. Attach a Jacquard file and send /admit to inspect it. Approval binds its digest. Only authorize a build for trusted material. /jobs lists jobs. Reconcile held work before retry. Inference requires a selected resource. Application execution is incomplete beyond the currently bound recipients. Generated programs are not automatically authorized for execution.

The application stores per-user data under %LOCALAPPDATA%\Loom\Profile including the interaction database, exports, jobs and metadata events. Keep that folder private. Use only one running instance per profile. Close before replacing a version. Extension packages are optional. Atlas and Throughway currently present graph and timeline views of available observations.

## Desktop branch and quick start

This Windows development branch is independent of the Electron workshop on main. No remote account is needed for local file delivery. In the editor try `/exe print(6 * 7)`, review the compiler prompt and choose Show in folder. Open the console executable from a terminal to see 42. The file bundles Python and its standard library for Windows x64. Third-party packages installed in a project are separate. Use `/preview` with one self-contained HTML document for a local preview file.

### Connections

Save an OpenAI-compatible base URL and model. Discover queries the active connection. In Settings first save the authorized HTTPS reviewer, named model and verified input and output rates in USD per million tokens. Then save a localhost model with that reviewer selected. Enable Review tool names or Review arguments to request a bounded identifier review when the local answer fails. Read the destination, model, exact packet and maximum USD in the inline panel before approving once. Full chat comparison requires its own Share full chat and files grant. Both receive the same conversation and attachments. This can incur two charges. Removing a connection revokes its pair. Saving any connection resets custom routes. Unlisted operations continue on the current model. Discovery and authorization are separate.

The JSON-lines settings operation accepts `check_with` as a saved reviewer URL and an optional `routes` map. Routes include chat, hecate.enumerate, megistus.testgen, megistus.root_integration_testgen, megistus.lower_plan and megistus.lower_code. Modes local and reviewer use one model. Compare checks both and picks the reviewer on disagreement when both pass the format check. Adaptive requests review only on an observable format failure. Structured construction requires a nonempty JSON object. This does not verify semantic correctness. Explicit construction grants can transmit project data, instructions, tests and generated files. Timeouts do not trigger automatic retries. The optional capabilities object accepts context, tools, structured, usd_per_million_input and usd_per_million_output. Prices are estimates and unavailable usage stays unknown.

### GitHub access

Loom discovers Git and GitHub CLI through the normal executable catalog. For the standard Windows installation of gh.exe, the process prompt shows the existing GitHub CLI profile directory. Check the executable, account and requested arguments before authorizing a command. The approved command can use your signed-in account. No token is copied into model messages or injected from the parent environment. Other installations retain the normal restricted process environment.

To check a repository explicitly, try `/tool {"tool":"gh","arguments":["repo","view","andyfunke/loom-harness","--json","nameWithOwner"]}`. Enabling agent tools lets the model propose the same operation. The output is returned locally. No process runs without its existing approval.

### Code and environments

Use `/help` for commands. Python environments are per project and thread. They isolate dependencies only. Approved processes run as your Windows user and can access your files and network. Read the complete command and inspect any selected scripts, tests and packages before approval. Prefer trusted projects. The optional container command requires an installed Docker or Podman engine and an existing local image. Discovery reads native .exe files in absolute local PATH directories without launching them. The bundled Python and Windows compiler take priority. Docker and Podman retain their separate container boundary. Scripts such as .cmd files require an appropriate approved interpreter. Enabling discovery supplies tool names to the configured inference recipients. Paths and process output stay local. Model tool proposals are off by default. Use `/agent-tools on` once per thread to expose tool names and require local approval before invocation. Tool output stays local. Text skills are thread-specific and carry no executable privileges.

Offline dependency setup expects exact pins and selected matching wheel files including dependencies. Export and restore cover registered wheels for the same Python minor version. Only restore trusted archives into a fresh thread. For `/repair-project` the selected ZIP must contain flat Python files including test_*.py and no secrets. Source and tests go to the configured provider. The model can replace existing application files. A test pass is evidence from the supplied project, never an independent security check.

For host integrations send a service operation with an occurrence ID and text containing a JSON tool and arguments array. Use processes to list states and cancel with target set to the occurrence ID. Service requests expire after one hour and require a host process approver. The default headless CLI has no process approver.

## Development

Close Loom and run these commands from a clean LoomDesktop checkout with Python 3.12 and Git.

- `python -B stage.py --update` downloads current main from andyfunke/constellation on GitHub and runs that revision's recovery/materialize.py. Use this only when you trust upstream. Each repository and file follows constellation-lock.json, including file-specific revisions.
- `python -B stage.py --restore` repeats the download at the commit recorded in constellation/revision.txt.
- `python -B stage.py --verify` checks the local package offline. To stage offline from the recorded checkout and an already materialized package, run `python -B stage.py CONSTELLATION_CHECKOUT MATERIALIZED_PACKAGE`.

The updater checks the candidate before replacing skills, package, recovery and revision.txt. It refuses local changes in these paths. Review and commit the resulting changes together. If an interrupted swap leaves .previous-constellation, reconcile the backup before retrying. Rebuild to include the new files in an installer. Startup needs no GitHub connection.
 Use `python -X utf8 -B build.py NEW_OUTPUT_DIRECTORY` with Windows Framework64 C# compiler and standard CPython 3.12 on Windows x64. The setup program embeds the runtime. For isolated evaluation run LoomSetup-DEV.exe --extract NEW_DIRECTORY. This mode creates no shortcuts. Run runtime\python.exe -E -s -X utf8 -B loom.py --headless --data NEW_PROFILE from the extracted directory. Each JSON line supplies a distinct id and an op such as status, input, history, cancel or quit. For input include thread, text, and attachments as an array of selected absolute file paths. Test evidence is stored separately from application state.

To remove an extracted development copy, close it and remove its version folder. Retain the profile unless intentionally clearing it. See the local maintenance section for installer options.

## Local maintenance and process access

Close Loom and rerun the same setup program to verify and repair a version or uninstall it. Keep each setup program. A different build installs alongside the earlier version and points the Start shortcut at the new one. Rerun the earlier installer and choose repair to switch back. Profiles are shared. Back up your profile before changing versions. Uninstall retains it by default. Confirm permanent removal only if no version needs the data.

For disposable installations use the same installer with --extract DIRECTORY, --repair DIRECTORY or --uninstall DIRECTORY. These modes leave the profile and Start menu alone. Repair requires a matching FILES.sha256 and restores changed or missing bundled files. Uninstall refuses modified files or extra content. Preserve anything you need before repair. If the manifest is damaged, extract to a new directory.

The bundled runtime version check is built in. Other process requests require one-time approval in the desktop. They run as your Windows account with its normal access, including potential network access. Only approve trusted programs, arguments, environment and input sources. A job object bounds child lifetime. It is not a security sandbox. Headless mode denies custom programs by default.

The process capability takes argv beginning with an absolute .exe path, cwd inside exports, optional env (string pairs), stdin (base64), and timeout (seconds, default 60, maximum 3600). Output includes pid, exit, stdout and stderr (base64), cancelled, timed_out and elapsed_ms. Output is buffered in memory. The payload determines when to request a tool.

For regression checks run python -B tests/check.py . NEW_DIRECTORY from this source tree. For the installer run python -B tests/maintain.py PATH_TO_SETUP NEW_DIRECTORY. Use disposable directories.

Run python -B tests/matrix.py . NEW_DIRECTORY to exercise channel admission for live, closing and restarted profiles. See matrix.jsonl for individual effects and exclusions.
