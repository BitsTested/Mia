# MIA engineering and regression policy

Owner directive: regression testing is mandatory for every change. Fix one subsystem at a time and preserve previously working behavior. Never declare a release ready merely because code was committed or one narrow test passed.

## One-click desktop operation (owner requirement)
- Normal use must require only the Project Mia desktop shortcut, never manual PowerShell, Python or Ollama commands. Automatically check and start the available local engine, and recheck after delayed or failed startup before neural inference. Keep explicit recovery controls inside the UI.
- Target a verified managed runtime package under the user data directory, with models and voice assets retained across source updates. Existing installed engines remain a compatibility path. Managed binary discovery alone is not a complete standalone installer; validate distribution, licensing, integrity, offline installation and actual inference on clean Windows before claiming standalone support.
- Missing or damaged prerequisites must be reported accurately; no silent downloads, system changes, or deletion of user memory. Require cold boot and repeated shortcut launches in hardware acceptance.

## Owner-approved exercise animation
- Use the owner-approved, checksum-verified arm atlas for curls, overhead triceps extensions and lateral raises. Use the separate registered atlas for the owner-approved squats and road-bicycle loop. Preserve the reviewed pixels and all offline evidence. Missing or invalid approved artwork falls back to the illustrated gym walks or idle.
- Keep jogging and stationary cycling in offline review. Re-enable an individual exercise only after replacement artwork passes visual review and owner approval. Hardware playback, body scale and loop quality still require owner verification.

## 0.8.1 owner wardrobe quarantine
- Only the original illustrated gym outfit is approved for live display. The other fourteen outfits, wardrobe changes and dependent shower sequence are disabled pending visual replacement and owner approval.
- Keep source art, offline audits and transactional unit tests for review; existing saved outfit preferences remain intact but resolve to gym while quarantined. Block menu, typed/spoken commands and direct desktop transition dispatch. Do not advertise unavailable animations as capabilities.

## 0.8.2 owner hardware feedback: concise cognition and performance
- Answer routine clock, identity, device and saved-memory questions directly and briefly using verified runtime evidence. Do not repeatedly announce offline status, OS-clock provenance, lack of consciousness or other limitations when irrelevant. Retain truthful provenance when requested or materially necessary. Fix natural-language memory recognition and false denial of persistent memory before optimizing speed.
- On the base Xbox Ally Z2 A (16 GB shared RAM) and Steam Deck, benchmark CPU-only, automatic offload and supported Vulkan GPU/hybrid inference under identical model, prompt, power and context conditions. Compare 4/8/automatic CPU threads, safe offload levels and 4096/8192 contexts; monitor RAM pressure, actual backend and GPU-resident model allocation, first-token latency, full response time, prompt/decode rates and speech timings. Verify actual acceleration, not just requested environment variables. Existing externally managed Ollama processes must not be silently stopped or reconfigured; Vulkan launch settings currently apply only to a MIA-started engine in opt-in performance mode. Preserve a working CPU fallback.
- Prefer measured automatic hardware-aware settings, with in-app controls and diagnostics, no manual terminal commands for ordinary use. Consider safe model warmup, concise output budgets and reduced unnecessary prompt context while preserving memory and bilingual response accuracy.
- Owner observed roughly 90–120 seconds for simple spoken responses, about 15 seconds for transcription review (acceptable for now), and reported low available RAM. Prior four-core CPU proxy warm medians were 46–48 seconds, not physical Ally results. Aspirational targets: under one second for deterministic text replies and under 15 seconds for ordinary warm neural text replies. Record cold and warm end-to-end timings separately, including speech. Targets are not measured results.
- Require repeatable physical-device benchmark comparisons and full regression before selecting a new default. Never trade verified recall, language accuracy, speech routing or stability for a faster score.

## 0.8.2 owner request: interruptible speech and direct long-term memory
- Show a Stop talking control while preparing or playing a reply. Stop only the current utterance, preserve the complete written response, stop mouth animation, prevent automatic voice fallback after intentional interruption, and return to input after the current worker finishes. Do not change Auto speak or kill external engines. Verify audible interruption on the actual Ally; cancelling while synthesis is running may suppress playback without cancelling synthesis itself.
- Treat affirmative natural English/Spanish memory requests (including "memorize this", "recuerda esto", "can you place that to hard memory", "can you long-term memorize this") as direct persistent-memory operations. Save the supplied or unambiguously referenced operator statement to the selected private profile database without unnecessary neural inference. If the content is ambiguous, ask one short question. Confirm only after an actual successful write; never save a model reply, an incidental mention or a negated request. Verify after restart. No personal facts in public source or test fixtures.

## 0.8.2 owner keyboard overhaul
- The built-in touch keyboard must support Cut, Copy, Paste and Select all using the operating system text clipboard, with a user-selected clipboard preview. Never persist or automatically execute clipboard contents; pasted commands remain editable until explicitly sent. Keep clipboard polling local and stop it on dismissal.
- Map Xbox XInput LB to one text-cursor step left and RB to one step right, not key-grid navigation. D-pad and stick retain key navigation; Shift remains a visible key. Keep controller input limited to the active keyboard.
- Provide bilingual live prefix suggestions, tolerate modest swipe path errors, preserve intentional typing and offer alternatives rather than guessing arbitrary words. The current bundled vocabulary is bounded; physical finger accuracy, swipe responsiveness and drag behavior require owner testing.
- Reuse MIA's keyboard for new and renamed profile dialogs with Confirm and Cancel, even before profile selection. Respect manual/automatic/always settings and physical keyboard detection. Never shrink the avatar solely because the keyboard opens. Test the actual modal dialog, clipboard round trip, cursor movement, suggestion replacement, touch navigation, overlay dismissal and Windows/Linux display regressions.

## Permanent model independence and upgrade continuity (owner directive)
- MIA is the persistent architecture, not a particular neural checkpoint. Treat the language model and inference backend as replaceable components. Keep identity, personality, canonical history, deterministic skills, action dispatch, artwork, speech, preferences, and profile-scoped persistent memory/knowledge/corrections outside model weights wherever feasible.
- Never reset, overwrite, discard, or reinterpret existing private memory solely because a model or backend changes. Keep stable record IDs, provenance, timestamps, profile isolation, authorization, and correction/deletion semantics. Maintain model-neutral context assembly; model-specific prompts and adapters must not become the sole store of permanent knowledge.
- Before any model migration, create and integrity-check a private backup of every affected database and relevant configuration. Preserve the known-good model and settings until acceptance. No silent model downloads, destructive migrations, or replacement of the user's chosen default without explicit approval.
- Validate a candidate using the same synthetic bilingual identity, long-term recall, corrected facts, profile isolation, deterministic reasoning, intent/action routing, voice and desktop regressions before and after the switch, including restart and rollback. Verify both stored-record preservation and actual answer/behavior quality; identical database bytes alone do not prove effective recall. Record model tag/digest, context limits and measured target-device latency/RAM. Keep private user facts out of public fixtures and logs.
- If a candidate regresses, restore the previous inference configuration without deleting the retained memory or unrelated improvements. Never claim model-specific learned weights, transient chat state, or identical wording transfer automatically. Future model upgrades are separate, explicitly approved development work; do not interrupt the current keyboard acceptance gate.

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

## Owner-approved side walking (2026-12-04)
- The exact 24-frame measured replacement on `tools/art/side-walk-owner-approved.png` supersedes prior side-walk candidates. Preserve those pixels, 12 frames per direction, and all other approved art. Do not use the procedural side gait or redraw approved pixels. Remaining cross-clip scale and physical playback acceptance are separate.

## Owner release naming direction — 2026-12-05
- User-facing releases must use plain numeric versions (0.8.3, 0.8.4, etc.), without a development suffix. Internal branches may identify candidates and test status separately. Never equate a numeric version with passing QA.
- The owner explicitly directed publication of 0.8.3 via the existing in-app update channel and rejected the development suffix. This is a specific early acceptance publication, with unresolved live QA and physical hardware limitations disclosed in release notes. Preserve all regression scoring, backups, pinned tree verification and rollback. Future releases retain mandatory regression and hardware acceptance requirements; do not infer blanket approval to publish unvalidated future builds.


## Permanent roadmap and cross-session recovery (owner directive, 2026-12-05)
- At the start of every recovered or new MIA development task, consult [the permanent main-branch startup index](https://github.com/BitsTested/Mia/blob/main/docs/roadmaps/START_HERE.md), then the active branch's [roadmap startup guide](docs/roadmaps/START_HERE.md) and [current roadmap](docs/roadmaps/CURRENT.md). Read the detailed handoff, verify the branch tip and CI, and generate Codex assignments from the current unresolved milestone, not stale chat history.
- ChatGPT handles architecture, independent review and assignments; Codex implements/tests/commits; the owner approves progression. Maintain roadmap checkpoints, findings, assignments and blockers after each increment. Keep the main startup pointer current when changing branches. Markdown is authoritative for live coordination; retain Word milestone handoffs.
