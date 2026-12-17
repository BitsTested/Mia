# MIA 0.9.5 · Worker to management · Efficiency pass · 17 December 2026

**Decision. Retain the efficiency work. Hold stable publication.** The engineering candidate runs ordinary hosted conversations with materially less prompt processing. Relevance, accuracy under corrections and worst-case latency remain open. No physical 0.9.5 run has taken place in this pass. The target is the white base ASUS ROG Xbox Ally with Ryzen Z2 A, integrated Radeon, 16 GB shared memory and the existing 15 W battery setting. Keep the performance-only freeze.

## Checkpoints

| Item | Exact identifier |
|---|---|
| Repository | [BitsTested/Mia · mia/095-performance-recovery](https://github.com/BitsTested/Mia/tree/mia/095-performance-recovery) |
| Prior comparison source | [177011709e95f71aef0cbd293f74c00b72cb920e](https://github.com/BitsTested/Mia/commit/177011709e95f71aef0cbd293f74c00b72cb920e) |
| Local runtime probes | [432426ccbbebcc95927f17c177a195e933cd2830](https://github.com/BitsTested/Mia/commit/432426ccbbebcc95927f17c177a195e933cd2830) |
| Correction context and reuse | [8f8df4c50d41e9317856f4f00f9e9f0840437e71](https://github.com/BitsTested/Mia/commit/8f8df4c50d41e9317856f4f00f9e9f0840437e71) |
| Direct address and diagnostics | [e3b76f33ba2878448a2c2aee05513d8097c2443d](https://github.com/BitsTested/Mia/commit/e3b76f33ba2878448a2c2aee05513d8097c2443d) |
| Tested application · final follow-up handling | [4dcce571ae508c9ecae470feed5c1192f85b580e](https://github.com/BitsTested/Mia/commit/4dcce571ae508c9ecae470feed5c1192f85b580e) |
| QA evidence | [32690e7a745298be9458a35e831453ced331c8b6](https://github.com/BitsTested/Mia/commit/32690e7a745298be9458a35e831453ced331c8b6) |
| Canonical application / legacy bridge | `314468f868482046b9168d51ac9da11676005558` / `e9d164dc118381f648c8b72eece1edb6fb639255` |

[Validation and reproduction](095_EFFICIENCY_VALIDATION.md) · [Complete questions, answers and grades](095_EFFICIENCY_RESULTS.md) · [Machine-readable results](evidence/095-efficiency/summary.json) · [CI ledger](evidence/095-efficiency/release-ci.json) · [Prior handoff](095_FOLLOWUP_WORKER_TO_MANAGER_HANDOFF.md)

## What changed

1. Fixed a source of long delays on greetings and questions addressed to MIA. Avoid attaching unrelated profile and machine details. Use the same rule for the earlier question when selecting history for a follow-up. The user's original words, personal facts, language, explicit memory and model-generated answer remain intact.
2. Keep the reusable conversation prefix stable on ordinary corrections. Honor closed resource lists by omitting outdated suggestions. When a follow-up removes one more item, preserve the immediate proposal as an assistant message alongside the user's limits. No extra generation, new model, reduced reply cap or scripted answers.
3. Removed unnecessary setup for repeated HTTP-only loopback checks and the cancellable request. Kept fresh ownership and allocation observations, transport safeguards and remote TLS. Added 20 regression tests, startup failure diagnostics and paired timing probes. No change to user storage, speech options, animation assets or updater policy.

## Measured results

| Hosted test | Cold seconds | Warm sample | Warm median / p95 / max seconds | Engineering review, full / partial / failed |
|---|---:|---:|---:|---:|
| Linux CPU, 10 mixed prompts on 1770117 | 22.624 | 9 | 23.874 / 47.198 / 47.198 | 5 / 4 / 1 |
| Linux CPU, same 10 prompts on 4dcce57 | 12.577 | 9 | 13.360 / 21.547 / 21.547 | 6 / 2 / 2 |
| Linux CPU, final four sessions including those 10 | 12.577–16.762 | 26 | 12.843 / 18.159 / 21.547 | 15 / 9 / 6 |
| Windows CPU, 19 prompts on 4dcce57 | 9.369 | 18 | 10.411 / 19.938 / 19.938 | 7 / 6 / 6 |

All ordinary submissions completed within 60 seconds without a timeout. These are complete text times. The matched Linux exchange required 46.4% fewer new input tokens and had a 44.0% lower warm median. Shorter answers contributed. “Hey Mia, what's up?” went from 1,756 to 68 new tokens and 169.976 to 16.762 seconds cold. On Windows the previous median was 17.740 seconds on another host. The paired same-machine test for three local status reads fell from 449.612 to 27.236 ms. The 5–10 second objective remains unmet for most conversations.

- All final Windows native turns used the managed 0.15.6 runtime, pinned Qwen3 4B, four CPU threads and zero of 37 layers offloaded. Vulkan was requested. The runner lacked Radeon discovery, so both GPU comparisons stopped safely. All 18 warm starts reused the model. A separate one-token probe with eight threads requested on four logical CPUs timed out at 80.424 s. Keep the four-thread baseline.
- The separate full evidence suite passed 44/44 mechanical checks on 0.15.6. Its first general Spanish question took 110.540 s cold. With ordinary selection the matched control took 37.647 s. Both explanations contained errors. Preserve that failure alongside the fast results. Model errors also affected low-light advice, unavailable ingredients, heat flow and follow-ups after corrections. A faster answer cannot offset a wrong one.
- Offline SQLite recall took at most 18.353 ms in 192 lookups. Profile, restart, date and holiday checks passed. In the native Linux window the synthetic Spanish audio needed transcript correction. From end of speech to prepared audio took 20.497 s, including 1.554 s transcription, 16.946 s inference and 1.931 s speech preparation. Audible onset is unknown. Four loops crossed their seams during generation. Some forward and rear frames were late on the virtual display. The existing speech suite passed seven required synthetic cases and missed four exploratory cases.
- Local Linux and hosted Linux each passed 696 tests with one historical skip. Windows passed 697/697. The browser core passed 11/11. All ten GitHub workflows completed successfully for this source. Individual stress, transcription and semantic failures remain open. Retain all intermediate failures and rejected alternatives in the [validation report](095_EFFICIENCY_VALIDATION.md#failures-kept-in-the-record).

## Update status

The [review kit](https://github.com/BitsTested/Mia/actions/runs/49989133350/artifacts/17086823125), [updater evidence](https://github.com/BitsTested/Mia/actions/runs/49989133350/artifacts/17086828079) and [runtime evidence](https://github.com/BitsTested/Mia/actions/runs/49989133350/artifacts/17087044386) are time-limited engineering artifacts. The [archive audit](evidence/095-efficiency/delivery/verified-kit-audit.json) confirms identical Windows and Linux packages. The canonical application contains 254 files, 24,740,945 compressed bytes, SHA-256 `e2dec697d2ce8d64cc09e476984e402ca310786bf51a114bedb607246db20ca1`. All 50 sprite files match 0.9.4.

The exact stock 0.9.4 client discovered controlled metadata and completed confirmation, download, integrity checks, restart into 0.9.5, data checks and rollback on both hosted systems. The Windows dependency run separately verified official runtime acquisition, speech preparation and model reuse. The desktop update fixture used a model marker and synthetic profiles. No personal data or existing owner installation was touched.

GitHub stable is v0.9.4. Stock Check for Updates cannot see the unpublished v0.9.5 draft. Draft 485504045 contains an older bridge and payload. Do not promote it or use the documentation head as the update source. Preserve the reviewed archive and matching bridge. If code changes, regenerate both and repeat controlled delivery. No publication, production merge or device installation took place.

## Exact resume point

**Review the contradictory heat-transfer and buoyancy answers, then test whether a general correction also respects excluded resources in fresh bilingual conversations without expanding ordinary prompts.** Use the previous transcripts as regression evidence and fresh English and Spanish variants for independent evaluation. Keep the unmodified saved-memory and structured-output paths. Do not substitute rote answers, lengthen deadlines, force eight threads or lower memory thresholds. Reassess the accuracy and slow-case results before hardware handoff.

After review and authorization, run the [bounded physical comparison](095_FOLLOWUP_VALIDATION.md#bounded-physical-acceptance-after-review) once on the base device. Record unloaded and resident headroom, then compare four-thread CPU, eligible 16-layer hybrid and eligible 37-layer external-power offload. Verify actual device, matching runner generation, layers and GPU bytes. Include 15 W battery use, plugging and unplugging, restarts, microphone review, first audible speech, Stop and replay, typing, animation timing, offline recall and controlled restore. Stop on unsafe allocation, data loss, repeated timeout, contamination or irrelevant answers. Return evidence for the separate publication decision.
