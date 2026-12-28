# Loom Desktop • Windows x64 development candidate

This is a local integration build. Product qualification is open. Do not rely on it to qualify or release generated software.

From a staged source tree on Windows with CPython 3.12 including Tk, start with `python -X utf8 -B loom.py`. In a packaged copy use Loom.exe. The app is local and starts without a provider. Choose Settings for an OpenAI-compatible endpoint. Only enable remote access if authorized to send the selected material and pay the provider. No subscription or key is inherited from the build session. No model is automatically loaded. The headless test interface also supports LOOM_ENDPOINT for an explicitly supplied loopback endpoint and LOOM_MODEL for the model name.

Try /help, /source followed by material, /save example.txt, /runtime or /history. Attach a Jacquard file and send /admit to inspect it. Approval binds its digest. Only authorize a build for trusted material. /jobs lists jobs. Reconcile held work before retry. Inference requires a selected resource. Application execution is incomplete beyond the currently bound recipients. Generated programs are not automatically authorized for execution.

The application stores per-user data under %LOCALAPPDATA%\Loom\Profile including the interaction database, exports, jobs and metadata events. Keep that folder private. Use only one running instance per profile. Close before replacing a version. Extension packages are optional. Atlas and Throughway currently present graph and timeline views of available observations.

## Development

Close Loom and run these commands from a clean LoomDesktop checkout with Python 3.12 and Git.

- `python -B stage.py --update` downloads current main from andyfunke/constellation on GitHub and runs that revision's recovery/materialize.py. Use this only when you trust upstream. Each repository and file follows constellation-lock.json, including file-specific revisions.
- `python -B stage.py --restore` repeats the download at the commit recorded in constellation/revision.txt.
- `python -B stage.py --verify` checks the local package offline. To stage offline from the recorded checkout and an already materialized package, run `python -B stage.py CONSTELLATION_CHECKOUT MATERIALIZED_PACKAGE`.

The updater checks the candidate before replacing skills, package, recovery and revision.txt. It refuses local changes in these paths. Review and commit the resulting changes together. If an interrupted swap leaves .previous-constellation, reconcile the backup before retrying. Rebuild to include the new files in an installer. Startup needs no GitHub connection.
 Use `python -X utf8 -B build.py NEW_OUTPUT_DIRECTORY` with Windows Framework64 C# compiler and standard CPython 3.12 on Windows x64. The setup program embeds the runtime. For isolated evaluation run LoomSetup-DEV.exe --extract NEW_DIRECTORY. This mode creates no shortcuts. Run runtime\python.exe -E -s -X utf8 -B loom.py --headless --data NEW_PROFILE from the extracted directory. Each JSON line supplies a distinct id and an op such as status, input, history, cancel or quit. For input include thread, text, and attachments as an array of selected absolute file paths. Test evidence is stored separately from application state.

To remove an extracted development copy, close it and remove its version folder. Retain the profile unless intentionally clearing it. Managed uninstall and repair verification remain pending.
