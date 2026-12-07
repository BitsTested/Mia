# MIA 0.9.2 — director-approved recovery roadmap

December 7, 2026 | Official product designation 0.9.2; canonical runtime version 0.9.2. The proposed 0.9.1 animation-only release is superseded, not a released build. The director chose 0.9.2 to reflect two substantial workstreams (performance recovery and four-direction walk reconciliation); functional in-app updates are an additional mandatory acceptance gate. Preserve historical names and records.

## Physical evidence and scope

Owner screenshots show Project Mia 0.9.0 on the white Xbox Ally Z2 A (16 GB): transcription 6.2 s / reply 120.3 s; transcription 2.0 s / reply 135.4 s. Origin/persona recall worked, but a greeting included an unsolicited birthday reference. Actual installation tree, backups, backend and matched 0.8.4 comparison not independently verified. Responsiveness fails; no physical acceptance or stable publication. Preserve immutable 0.9 candidate 14fe24cec741d90cbcc8287147a38636b91f7b3c and PR22 review 7474127154.

## Priority 1 - Performance recovery

Profile actual prompt prefill, decode, load, retrieval, ASR, synthesis and playback; collect /timings, actual backend and allocation on target. Compare matched baseline and candidate at same power/model/settings. Remove redundant prompt/context only with evidence; preserve memory, privacy, identity, bilingual reasoning, single-wait and cancellation. Verify CPU/GPU/Vulkan and safe fallback, no forced offload or external runtime disruption. Target deterministic <1 s, ordinary warm neural <15 s; ASR <3 s aspirational. Retain Qwen3-4B-Instruct-2507 Q4_K_M and Whisper Base unless separately authorized; Lean experimental. No hardcoded answers or weakened gates. Report cold/warm distributions and actual resource use, not proxy claims.

## Priority 2 - Additive four-direction walking reconciliation

Use approved lateral shoulder raise GIF as master appearance benchmark and the four approved walking sources as motion references. Preserve original frames and add missing intermediate frames for front, rear, left and right walking. Both arms travel forward and back past torso naturally opposite the legs, with clean final-to-first transitions; no stutter, skipping, standing pause, mirror head flip, wholesale redraw or deleted approved frame. Match face, anatomy, shading, outfit, size and proportions. Frame-by-frame comparison and four GIF previews required. Every exercise animation is out of scope and must remain byte-identical; no new outfits or exercises.

## Mandatory gate - In-app GitHub updates

Repair existing updater: detect installed version, check approved GitHub releases, notify and confirm, verify exact archive/tree/version, install transactionally and restart. Preserve memory/profiles/preferences/models/artwork, reject wrong/corrupt/downgrade packages and recover interruptions; verify rollback. Test controlled fixtures, then physical Ally end-to-end; never publish merely to test. Manual installation of 0.9.2 may still be required; future 1.0 in-app update is a target, not a promise.

## Management and recovery

Reuse prior Codex worker if usable; otherwise recover from main docs/roadmaps/START_HERE.md and this handoff. Work in isolated 0.9.2 branch from verified 0.9 history; record branch/PR/checkpoint and push coherent tested increments. Independent management review required; no merge/release or 1.0 work without director approval. Preserve prior speech, semantic and latency failures and all previous acceptance criteria. Report actual benchmarks, limitations, verified package and four GIFs; send report to director only via authorized email capability. Do not commit private email, transcripts or backups. The 1.0-1.5 roadmap remains a separate proposal.


## MIA 0.9.2 — Milestone 1A engineering checkpoint (2026-12-07)
Director authorized diagnostic-only performance recovery. Active isolated branch `mia/092-performance-recovery`, parent `5ec0c5810178f619f4ca3db846934be054fa3b9f` (historical docs-only descendant of immutable 0.9.0 `14fe24cec741d90cbcc8287147a38636b91f7b3c`). No visible remote 0.9.2 Codex branch/PR; unpushed work unknown. [Detailed source diagnosis and corrective assignments](092_1A_PERFORMANCE_DIAGNOSIS.md). Physical replies 44.1/67.7/120.3/135.4 s, uncontrolled median 94.0 s; natural recall failed after acknowledged save. Source verifies narrow identity matching, broad generic context, possible separate neural ASR repair, opt-in preload/Vulkan/early audio. Prior hosted CPU matched-text prefill share 94.52%, zero gate wait; resource job cold 134.624 s, warm median 53.264 s, zero GPU. Actual Ally backend/load/prefill unknown. Fresh source predicates 15/15, not executable regression; direct checkout DNS failed. No production code or version changes. Word history preserved with CRC-checked checkpoint, visual layout not verified. Propose 1B measured runtime/backend/residency/thread investigation, 1C intent/memory/context and 1D speech/single-wait architecture. All earlier failed gates and acceptance criteria retained; Lean experimental, same Qwen and Whisper Base. Independent review required; no 1B, animation, updater, model replacement, merge or publication authorized by this checkpoint.
