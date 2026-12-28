# Loom Desktop • Windows x64 development candidate

This is a local integration build. Product qualification is open. Do not rely on it to qualify or release generated software.

## LoomGen • GitHub counts

With GitHub CLI installed and authenticated, configure your model and enable `/agent-tools on`. Ask “How many stars does andyfunke/loom-harness have on GitHub right now?” Check the exact executable and arguments in each approval. Use `/agent-tools off` to disable discovery.

The first supported domain is a single GitHub repository's star or fork count. LoomGen can restore the explicit target, normalize CLI and REST fields, and turn a matching bare repository search into a direct read. A narrow standalone count question can supply a missing invocation even when the model returns prose. A conflicting repository or unsupported option stops the lookup. An unknown CLI field can request approval for `gh repo view --help` and send only the metric and validated field list through the configured chat route for one selection. The selection must match the expected field. Each process still requires approval. A failed or uncertain process is not automatically retried. Check its effects before repeating.

For offline channel controls run `python -B tests/loomgen.py`. For a live trial, use a disposable Windows installation and a loopback model named `loom-lc` on port 1234. Set `LOOM_LIVE_GITHUB=loom-lc` and run `python -B tests/loomgen_live.py INSTALL FRESH_OUTPUT`. This permits a fixed set of read-only GitHub CLI calls against this public repository and records model output locally. Keep the output private.

Run `python -B tests/loomgen_compare.py INSTALL FRESH_OUTPUT NEW_RESULTS` with that trial's output to replay the same first responses with repair disabled, mechanical recovery alone, and bounded local recovery. The comparison times downstream work only. One case reuses the live natural response and six inject controlled proposals. An unverified success means the channel reported success without an independently corresponding observation. An external reviewer is outside this local harness. Missing token usage and prices remain unknown.

From a staged source tree on Windows with CPython 3.12 including Tk, start with `python -X utf8 -B loom.py`. In a packaged copy use Loom.exe. The app is local and starts without a provider. Choose Settings for an OpenAI-compatible endpoint. Only enable remote access if authorized to send the selected material and pay the provider. No subscription or key is inherited from the build session. No model is automatically loaded. The headless test interface also supports LOOM_ENDPOINT for an explicitly supplied loopback endpoint and LOOM_MODEL for the model name.

Try /help, /source followed by material, /save example.txt, /runtime or /history. Attach a Jacquard file and send /admit to inspect it. Approval binds its digest. Only authorize a build for trusted material. /jobs lists jobs. Reconcile held work before retry. Inference requires a selected resource. Application execution is incomplete beyond the currently bound recipients. Generated programs are not automatically authorized for execution.

The application stores per-user data under %LOCALAPPDATA%\Loom\Profile including the interaction database, exports, jobs and metadata events. Keep that folder private. Use only one running instance per profile. Close before replacing a version. Extension packages are optional. Atlas and Throughway currently present graph and timeline views of available observations.

## Desktop branch and quick start

This Windows development branch is independent of the Electron workshop on main. No remote account is needed for local file delivery. In the editor try `/exe print(6 * 7)`, review the compiler prompt and choose Show in folder. Open the console executable from a terminal to see 42. The file bundles Python and its standard library for Windows x64. Third-party packages installed in a project are separate. Use `/preview` with one self-contained HTML document for a local preview file.

### Connections

Save an OpenAI-compatible base URL and model. Discover queries the active connection. For paired chat first save an authorized HTTPS reviewer and then save a localhost model with the reviewer selected. Both receive the same conversation and attachments. This can incur two charges. Removing a connection revokes its pair. Saving any connection resets custom routes. Unlisted operations continue on the current model. Discovery and authorization are separate.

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
