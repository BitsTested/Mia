# MIA 0.8.3 — update candidate, 2026-12-05

Status: **development candidate, not certified or published as a stable update**.
Integration source: 1fe11235941eaaa9e04d742ffc12905b947ec9ef. Version marker on this candidate: 0.8.3-dev. The stable release and existing installations remain unchanged. Feature freeze remains in force.

## Included
- Owner-approved illustrated avatar and facial consistency correction, arm exercises, squats, road cycling, and idle Exercise / Next exercise / Stop controls.
- Keyboard swipe routing, B backspace, X space, controller slot handling and automatic keyboard behavior.
- Both owner-approved Dora and Claude Venezuelan voice profiles, including accented English.
- Persistent private-profile and GENERAL memory, natural-language saving, bilingual preference recall, corrections, and model-independent storage. Preserve authorization, database paths and backups.
- No unapproved wardrobe, stationary cycling, jogging, new kettlebell routine or 0.8.4 speed work.

## Verified on integration source
- [Cognitive regression](https://github.com/BitsTested/Mia/actions/runs/47485317123): 299 passed, one skipped in each of two 300-test Python runs; 11 browser checks passed.
- [Desktop](https://github.com/BitsTested/Mia/actions/runs/47485317100) and [face QA](https://github.com/BitsTested/Mia/actions/runs/47485317103): passed. Managed runtime job skipped; physical Ally not tested here.
- [Memory stress](https://github.com/BitsTested/Mia/actions/runs/47485318585): offline stress passed; actual model compact 15/16 and lean 12/16, both failed acceptance.
- [Handheld](https://github.com/BitsTested/Mia/actions/runs/47485317094): both operating-system proxy jobs passed; all four live model configurations failed quality gates.
- [Neural synthesis](https://github.com/BitsTested/Mia/actions/runs/47485791424) passed on the isolated speech retry branch, which preserves voice synthesis implementation; this is not proof of physical audible playback.

## Reconciled corrective candidates — not promoted
- Recall grounding 2b9d2f6cfb32fa44ae24613f4cff0d172eafdfe9: cognitive suite passed, live recall/handheld pending at checkpoint. Windows synthetic desktop job timed out waiting for runtime event; rerun requested. Keep isolated until validated.
- Speech retry 1b4e5fd0c2b294747f936729ae475c4beec024ba: required baseline still failed, do not promote.
- [Speech comparison](https://github.com/BitsTested/Mia/actions/runs/47486884657), 924d47c27b2d18400f067975a6dc4e45cc920c95: existing Base passed 5/7 required cases; Small passed 7/7. Both failed all four exploratory mixed-language/regional slang cases. Small is a tested candidate, not a new default. No silent downloads, model switch or installation. Physical memory/latency and owner consent required before changing speech model.

## Release handoff
1. Reconcile only corrective commits whose relevant mandatory checks pass; retain the original scoring.
2. Verify versioned source, Windows desktop shortcut, updater/rollback and private database preservation.
3. Obtain physical Ally acceptance: cold boot/shortcut, swipe/B/X, avatar loops, actual voice playback, memory save/restart/recall, and recognition.
4. Publish stable v0.8.3 only after mandatory gates and owner hardware approval. Do not expose this development candidate through the stable automatic updater.

This checkpoint packages the known feature set for development QA, not a claim that all tests pass. No release tag, release upload, installation or data migration has occurred.

## Owner-directed preview publication
Owner requested release publication and self-update. Publish as an explicitly labelled GitHub prerelease, not the stable latest release; unresolved mandatory live tests and physical acceptance remain. Preview installations automatically check the published stable/preview list at startup, choose the newest valid version, and require confirmation before verified in-place installation, backup and relaunch. Stable 0.8.2 does not automatically enroll. For one-time opt-in, close MIA, download Install-0.8.3-Preview.cmd from the prerelease assets into the existing extracted application folder, and double-click it. It uses the existing trusted local maintenance module and the published tag's verified Git tree; confirm the explicit preview warning. Do not install over a Git checkout. No private data or model binaries are uploaded. The existing stable update remains available; preview-to-stable promotion returns to stable-only discovery.
