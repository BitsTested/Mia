# START HERE — MIA 0.8.2 Ally acceptance

This is the integrated acceptance source package, prepared with the numeric release version required by the existing updater. Physical hardware acceptance remains pending; this is not a standalone installer. Base application commit: `a92714cf481a861b66f2ee474c70b73fadf76632`. Only the acceptance launcher, this guide and CI path configuration are added.

## Launch on the existing Windows Ally

1. Extract the entire archive to a new folder. Keep the previous application folder and shortcut unchanged.
2. Close every running MIA window.
3. Double-click **Launch-MIA-Desktop.cmd**. The launcher uses the existing private voice Python environment when compatible, otherwise 64-bit Python 3.12. It makes verified local SQLite backups before opening the graphical desktop; a backup failure stops the launch. It does not install or download dependencies, stop external Ollama, replace the prior shortcut or erase data.
4. Verify the title says **Project Mia — 0.8.2**, and that the existing profiles are present. The test copy shares the normal local data directory; it is not a sandbox for profile changes. Use a synthetic profile for acceptance tests.

Do not use Start-MIA.cmd for this test: it opens the legacy console. Do not use Update-MIA.cmd to install this pinned candidate; the older updater follows a different development branch. Close the test copy and use the existing shortcut to return to the previous application files. Source rollback does not undo profile edits; database backups are local.

## Included

- Keyboard, GPU/Vulkan controls, progressive text and experimental early speech.
- Dora and Claude voice routing and accent configuration.
- Exact approved 24 side-walk frames; unchanged front/rear, idle and approved workouts.
- Completed avatar activity and local holiday awareness.
- Existing memory, profile, update and rollback code and hardware benchmark tools.

Existing Python, Ollama, Qwen and voice assets are required/reused. Model and voice binary caches are not bundled. Missing optional prerequisites may need separately approved setup. No private user data is shipped.

## Acceptance gates

The base application passed [desktop](https://github.com/BitsTested/Mia/actions/runs/47451734817) and [cognitive software](https://github.com/BitsTested/Mia/actions/runs/47451734820) regression. These do not establish real Radeon acceleration, audible playback or live neural recall quality. Prior live quality failures remain open. The new launcher has not been executed on the owner's device. Run the physical checks in [the handheld engineering guide](docs/gpu-vulkan-0.8.2-dev.md). Start at 15W, record GPU and RAM diagnostics and changed-prompt latency, then verify voice, keyboard, avatar, exercises, memory and stability. Public release requires the repository owner's explicit publication decision; physical acceptance and prior live inference failures remain unresolved.
