> Later work is recorded in the [0.9.5 refinement handoff](095_REFINEMENT_WORKER_TO_MANAGER_HANDOFF.md). This page is retained as the earlier review.

# MIA 0.9.5 · Worker to management · December 16, 2026

**Disposition — verified package available for independent engineering review. Hold physical deployment, merge and stable publication.** The feature freeze stays in effect. The latest public version remains 0.9.4. Its physical failure remains the last measured owner result. There is no physical 0.9.5 result.

| Item | Reference |
|---|---|
| Development branch | [mia/095-performance-recovery](https://github.com/BitsTested/Mia/tree/mia/095-performance-recovery) |
| Recovery base | `30d58bbf9fa74e37be6ce1b0a3305decdb5be370` on `integration/mia-092-application` |
| Exact tested application source | [cfdbfedbd9b5b95c27ff8996d631d9b0b30e71ba](https://github.com/BitsTested/Mia/commit/cfdbfedbd9b5b95c27ff8996d631d9b0b30e71ba) |
| Canonical application | `a8a6f323125044475c098dc3c5d5b174275bc359`, SHA-256 `ddc99db6b4c4a5333d2e516be416b7a8ff0a40bae5e78447e4664c7df8bc94bd` |
| Controlled materials | [Rechecked Windows kit](https://github.com/BitsTested/Mia/actions/runs/49818774962/artifacts/17011130554), [component hashes](evidence/095/windows/kit-audit.json), [update verification](evidence/095/windows/update.json) |
| Review evidence | [Mandate](095_PERFORMANCE_RECOVERY_MANDATE.md), [validation](095_VALIDATION.md), [answers and timing](095_CONVERSATION_RESULTS.md), [CI](evidence/095/ci.json), [recovery protocol](095_RECOVERY_ROADMAP.md) |

## Changes and evidence

1. The managed base Windows Ally had Vulkan disabled at launch. The candidate requests discovery before loading and selects safe CPU or eligible partial/full placement using ownership, digest, real discovery, power, headroom, resident context and observed generation. A smaller window saves up to 870 MiB in these measurements. No artificial RAM credit, system power changes, speculative replay or lowered safety threshold.
2. A greeting no longer invokes the learning-objective command. It calls the model once without unrelated retrieval. A Windows cold “How are you?” took 7.999 seconds and returned “I'm doing well, thanks for asking! 😊 How about you?” Ordinary follow-ups keep speaker roles and the latest language. Diagnostic reports preserve route and stage even if the request fails. Local records are unchanged.
3. At matched Windows CPU settings the two ordinary questions went from 21.576 and 23.114 seconds on 0.9.4 to 12.334 and 15.514 seconds. In a separate populated conversation, eight warm turns had median 11.032, p95 and maximum 29.867 seconds. The two Linux sessions had 13 warm turns, median 15.003, p95 and maximum 41.997 seconds. No 180-second timeouts on those candidate sessions. The 0.9.0 and 0.9.3 controls both timed out on one question. Longer legacy configurations and rejected candidates still exceeded 60 seconds. Do not pool these populations.
4. The windows-latest runner requested Vulkan and observed **no Radeon**. The two GPU arms correctly blocked. Only CPU was demonstrated. The pinned real Windows runtime, fresh acquisition and cache reuse, user-interface rollback and cleanup passed. Windows 625/625, Linux 624 plus one Windows skip, browser core 11/11. Eight deterministic Linux lookups across two reopened profiles had maximum 35.604 ms. Native Xvfb verified all walk seams while a model ran. One real synthesized Spanish reply was ready at 30.001 seconds. Speaker onset was unavailable.
5. The [rejected instruction](evidence/095/iterations/consistency-check.json) still gave unreliable advice and mixed an unrelated character into English. Do not ship it. Prior unverified statements still influence follow-ups, and the strict synthetic speech suite missed noisy Spanish and a greeting. Earlier archived suites have failures. See the full validation for exact limits.

## First incomplete objective

**Independently review the wrong or overconfident follow-ups in the saved conversations.** Reproduce the correction failure with new constraints on a different everyday subject. Test one general correction or context change against the same 0.15.6 setup. Keep the 256 allowance and record returned text, actual uncached input, latency and rejection counts. The longest Windows turn still processed 361 remaining tokens to answer an unknown fact. Examine safe removal of off-topic dialogue without losing earlier testimony, pronouns or private evidence. Do not teach the benchmark answers or promote the discarded prompt. Resolve the speech misses and check stream isolation on the approved runtime before recommending playtesting. Keep the evidence from this revision.

The first hardware-only unknown is whether the owned managed listener on the base RC73YA enumerates Radeon Vulkan when requested. After management review, schedule one bounded authorized examination under [the protocol](095_RECOVERY_ROADMAP.md). Require positive verified offload, layer count, free memory and actual full answer times on the 15 W battery and external-power profiles. Skip ineligible arms. Capture keyboard, walking, microphone, playback, offline restart and rollback. Stop on a 60-second miss. No publication before independent review and explicit Director authorization. No conversational model change is recommended on the basis of these CPU proxies.

The [QA and handoff commit](https://github.com/BitsTested/Mia/commit/4870b6b548082b9923ead71ce9bd2a894e7da4c4) preserves the Windows and Linux artifacts and Word update. The last older 0.12.11 comparison completed afterward with slow responses in both arms. Its terminal report is included in this documentation follow-up. All four workflows on the application checkpoint passed.

## Source ledger

The following commits form the package input. The later documentation and evidence commit is intentionally outside the application identity.

- [`52fcb7a5e0719fd766a6f87576bdd5030ef1cc53`](https://github.com/BitsTested/Mia/commit/52fcb7a5e0719fd766a6f87576bdd5030ef1cc53) · Request verified Vulkan discovery on the base Ally and scope ordinary 0.9.5 turns
- [`1c4cab571e3819fb7253b8d8759e9ed89fbe85c4`](https://github.com/BitsTested/Mia/commit/1c4cab571e3819fb7253b8d8759e9ed89fbe85c4) · Measure direct and integrated Qwen replies and rehearse the published 0.9.4 update
- [`86fd5a717f9d6f0644ed0b6a58043291ab468e25`](https://github.com/BitsTested/Mia/commit/86fd5a717f9d6f0644ed0b6a58043291ab468e25) · Keep the active question last and reuse native dialogue for intact exchanges
- [`db306f2ba86758ffdbf66766751c73366cfa9ba1`](https://github.com/BitsTested/Mia/commit/db306f2ba86758ffdbf66766751c73366cfa9ba1) · Measure safe managed CPU, hybrid and full trials with observed placement and bounded dialogue
- [`54d6b8f1e76fb7a47c8e6f71f0065f08057bac59`](https://github.com/BitsTested/Mia/commit/54d6b8f1e76fb7a47c8e6f71f0065f08057bac59) · Verify discovery, stage failures, memory gates, dialogue continuity and CPU allocation
- [`5236bf687a0f2cff60331238b261c7279f648e56`](https://github.com/BitsTested/Mia/commit/5236bf687a0f2cff60331238b261c7279f648e56) · Drain only the private Windows job before runtime cleanup
- [`cdc440a6da18d085b875eccd27807036372b2c8d`](https://github.com/BitsTested/Mia/commit/cdc440a6da18d085b875eccd27807036372b2c8d) · Honor the current language over earlier dialogue on bilingual switches
- [`cfdbfedbd9b5b95c27ff8996d631d9b0b30e71ba`](https://github.com/BitsTested/Mia/commit/cfdbfedbd9b5b95c27ff8996d631d9b0b30e71ba) · Wait on owned Windows runner handles before returning from job shutdown
