# Throughway 01 (imported, not wired)

This folder holds the Throughway 01 inspection work (Atlas viewer, offline replay, observation journal) as it came out of its first build, brought in without touching any existing Loom file.

Layout:

- `atlas/`, `acceptance/`, `preflight.cjs`, `inputs.json`, `baseline.txt`, `START.txt`, `CURSOR.md`: the original handoff bundle and Atlas files, same paths as in the source tree.
- `chat-overlay/chat/...`: the new files that belong under `chat/`, at the paths they will take once wired. They are kept here, not under `chat/`, so the existing unit test glob does not pick them up and Loom behaves exactly as before.
- `chat-overlay/hooks-on-existing-files.patch`: the edits the source tree made to ten existing files (hooks and a test lock). It applies cleanly to the main this folder was branched from and has not been applied.
- `IMPORTED-SHA256.txt`: sha256 of every imported file as it was in the source tree. From the repository root, `sha256sum -c throughway/IMPORTED-SHA256.txt` checks every imported file at its path in this repository.

Nothing here is loaded by the app. Connecting it is a separate, planned step.
