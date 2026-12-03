# MIA engineering and regression policy

Owner directive: regression testing is mandatory for every change. Fix one subsystem at a time and preserve previously working behavior. Never declare a release ready merely because code was committed or one narrow test passed.

## Baseline and release gates
- Test Windows Python 3.12 (owner's actual runtime), not just the newest Python. Preserve offline use and existing voice/STT environments and model caches.
- Run the complete cognitive suite, browser core tests, and real native desktop smoke tests. Retain existing tests; add a regression reproducing each discovered bug before declaring its fix verified.
- Preserve memory, profiles, language settings, microphone selection, voice preferences, and local model operation. No destructive update, reinstall, or migration without appropriate backups and owner consent.
- Preserve original Windows voice and its event-driven lip-sync even when adding neural speech.
- Voice changes require real local synthesis validation for Dora English and Spanish and Claude Spanish, plus actual Windows playback on the owner's Ally. A WAV file, mock, or successful synthesis is not evidence of audible speaker playback.
- Preserve sequential interaction: no overlapping prompts, voice playback, wardrobe actions, or updates.
- Validate desktop layout, profile selection, new chat, voice confirmation, full reply playback, and all implemented animations/controls. Use real captured UI evidence, label synthetic model/audio tests accurately.
- Validate version identity, in-place update, rollback, data preservation and desktop shortcut target.
- A failed or pending relevant test is a release blocker. Do not silently weaken tests or remove assertions to obtain green results. Document root cause and any legitimate test correction.
- Keep experimental work on the development branch; identify builds by immutable commit and visible version. Do not publish a stable release until relevant automated gates and owner hardware acceptance pass.
- Report verified results, failures, skipped checks, and unresolved limitations separately. Never invent test output, audio, or screenshots.
- Before beginning a change, inspect affected modules and tests. Afterward, review the exact diff and run focused and full regression suites. Maintain the QA baseline across Windows, Android, and Quest as those platforms become available.

## Voice asset distribution (owner requirement)
- Dora and Claude are permanent supported voice components. Each release must identify the exact neural voice model assets, source revisions, engine requirements and integrity hashes, and provide a compatible voice package or verified setup path.
- Keep large binary models separate from small source updates. Preserve the existing local voice cache during source replacement and rollback; download or import only missing/incompatible assets with explicit consent.
- The voice-model pack builder inventories the actual models following synthesis QA. No user audio, transcripts, memories, or local environments belong in a GitHub package.
- Before publishing model binaries as durable release assets, complete third-party license/notice review, validate bundle installation and offline use on Windows Python 3.12, and verify audible playback on the Ally. An Actions inventory or audition artifact is not a published release package.

## Current owner hardware evidence
December 2, 2026: v0.7.0-dev starts on base ROG Xbox Ally, Python 3.12. Local AI and profile selection work. Microphone recognition succeeded but was intermittent. Windows voice and upper-body lip-sync confirmed audible/visible by owner. Dora playback failed; Claude not hardware-verified. Full-body speaking sprite, replay and exercise loops are pending. The Python 3.12 missing SND_SYNC bug has a regression test; the repair is not yet verified on the owner's device. A desktop smoke-test failure remains a blocker.

## Public release and updater policy
- Public source and release downloads must remain accessible without GitHub credentials. Never store a write token in the application, update manifest, logs, or source archive.
- Contributors may fork and propose pull requests. Only authorized maintainers may modify the upstream repository or publish trusted releases. Do not grant anonymous write access or automatically install contributor commits.
- Validate the exact currently installed owner build (0.7.2-dev, 2abf2ea) using its unmodified updater. The older 0.7.0 migration needs a verified compatibility bridge for two omitted files; report that separately.
- Test stable-release discovery, version checks, commit pinning, no-auth downloads, offline refusal, memory/profile backups, reopen and rollback before publication. Simulated publication is not evidence that a public release exists. Keep all personal profile data and tokens off GitHub.
- Public visibility alone is not an open-source license. Do not assign a license to owner code or redistribute third-party model/artwork without applicable permission and review.

## Mandatory visual reference preflight (owner requirement)

Before creating, modifying, or reviewing any MIA character artwork, sprite, pose, outfit, animation, or 3D model:

- Read [the canonical reference index](assets/reference/README.md) and [visual reconciliation specifications](docs/visual-reconciliation.md).
- Recheck the owner's single ongoing reference discussion at https://github.com/BitsTested/Mia/commit/33561853345604c3509b5fcb31aa3a36b1b74e62 for newly posted image attachments. The original JPEG commit is the designated intake location for future reference additions, including when developing from a different branch or session.
- Inspect the current eligible illustrated references directly, not just filenames, cached descriptions or prior chat memory. Use the commit comments API (GET /repos/BitsTested/Mia/commits/33561853345604c3509b5fcb31aa3a36b1b74e62/comments; follow pagination) or the browser. If a tool cannot open the images, report the limitation; do not claim visual inspection or invent a replacement model.
- The age-35 illustrated baseline and five-angle turnaround are in [the December 3 reference comment](https://github.com/BitsTested/Mia/commit/33561853345604c3509b5fcb31aa3a36b1b74e62#commitcomment-213130240). Preserve the original concept and the 84 approved cleaned illustrated frames. Use appropriate non-explicit, original or licensed references; comment attachments are not automatically licensed or distributable production assets.
- Record new attachment metadata and visual roles in the reference index after verification. New reference uploads are not automatic approvals of changed character proportions or new features; reconcile conflicts with the owner before modifying the master character.
- Preserve the stronger illustrated model; reject downgraded procedural art. Establish one consistent anatomical base before deriving outfits and animations. Obtain owner approval of the master model before bulk frame production. Supply actual contact sheets and runtime screenshots; run required regressions and preserve release gates.
- Apply the same fictional anatomy standard to every art medium. Review the [shared anatomy standard](assets/reference/README.md#shared-anatomy-standard) when drawing or shading the model. Keep the standard in the reference library so future work starts from the approved proportions, landmarks, and palette.
