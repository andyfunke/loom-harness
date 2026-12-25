# Loom

Loom is a project workshop and construction harness built on the Via desktop host. [Read the workshop guide](../docs/WORKSHOP.md) or inspect the [W1 specification](../docs/Loom-W1-Jacquard.md).

Create a project, open its chat and try **Triple Hecate twice**. Inspect the saved revisions above the composer. Activate **Daedalus** from the project library for architecture work, then use **Jacquard the resultant** to produce a project specification. Run is a separate action. Windows construction uses WSL with Python 3.11+ and bubblewrap. The current runner accepts one Python module. Larger specifications remain exportable.

## Desktop host

- Chats and chat folders, projects (instructions and files) and project folders.
- Attach text, image and PDF files.
- Each message shows its time to the millisecond. Replies show time to first token, tokens per second and token counts, and each chat shows its total.
- Providers: Anthropic, OpenAI, Gemini, or a local OpenAI-style server such as LM Studio.

## Run from source

Needs Node 24.

    npm ci
    npm start

`npm run verify` runs all tests. `npm run dist` builds the installer for the system it runs on.

## Models

In Settings pick a provider, type the model id and, for a cloud provider, an API key. Keys are encrypted by the operating system.

For LM Studio: start its local server, pick `local`, and use `http://127.0.0.1:1234/v1` with the model id the server lists. No key is needed.

## Data

`%APPDATA%\Via\` on Windows, `~/Library/Application Support/Via/` on Mac.

## Unsigned installers

The installers are not signed. Windows: More info, then Run anyway. Mac: open once, then System Settings, Privacy & Security, Open Anyway.

## Extending

Via stays small on purpose. To add a provider, a file reader, your own rails or a panel without editing Via, see [docs/EXTENDING.md](../docs/EXTENDING.md) and the sample in [examples/my-harness](../examples/my-harness/).
