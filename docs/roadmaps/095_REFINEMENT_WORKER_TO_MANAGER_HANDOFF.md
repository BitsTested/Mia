# MIA 0.9.5 · Worker to management · December 16, 2026

**Delivery decision.** The owner requested a live 0.9.5 playtest through the in-app updater. GitHub draft **485504045** contains verified asset **892613177**. [Draft staging evidence](evidence/095-refinement/staging.json) · [Authenticated draft for maintainers](https://github.com/BitsTested/Mia/releases/tag/untagged-18770dcbeb365e5eb11c). The owner has authorized the playtest. Separate management clearance or a Director override of that condition is outstanding. No new public tag, official release, production merge, user download or owner installation was performed. The previous public version remains 0.9.4.

The stock 0.9.4 client checks the highest eligible numeric release. It excludes drafts and prereleases. A public playtest on this channel is visible to every stock client. Once authorized, recheck the current release inventory, pinned bridge and verified draft digest. Use the existing draft and bridge target and then verify public metadata, anonymous bridge download, archive integrity and discovery through the untouched 0.9.4 code. Recheck the release status before making any further change. Hold if a different release or tag appears. A temporary GitHub Actions artifact or an extracted source ZIP cannot substitute for the normal updater.

| Item | Exact identity |
|---|---|
| Engineering branch | [mia/095-performance-recovery](https://github.com/BitsTested/Mia/tree/mia/095-performance-recovery) |
| Previous reviewed application | [cfdbfedbd9b5b95c27ff8996d631d9b0b30e71ba](https://github.com/BitsTested/Mia/commit/cfdbfedbd9b5b95c27ff8996d631d9b0b30e71ba) |
| Runtime policy, load, preference collision and frame pacing | [b71581b0d42670a1af047b4f359323c92c34f789](https://github.com/BitsTested/Mia/commit/b71581b0d42670a1af047b4f359323c92c34f789) |
| Bilingual history, constraint handling and pipeline QA | [2abef243e7320837bf8206bb73fbab1626922819](https://github.com/BitsTested/Mia/commit/2abef243e7320837bf8206bb73fbab1626922819) |
| Connective-only matches | [0523c8567ea2ebb560fbefadfdb6e2f0970a3609](https://github.com/BitsTested/Mia/commit/0523c8567ea2ebb560fbefadfdb6e2f0970a3609) |
| Exclude superseded suggestions after further limitations | [fa4c135f301c4d92e199a6cd555678518582360d](https://github.com/BitsTested/Mia/commit/fa4c135f301c4d92e199a6cd555678518582360d) |
| Final application and tests, adverb and subject isolation | [1a6a5d02a9eefea1ac3b3a70cbaa2b231f0ceaee](https://github.com/BitsTested/Mia/commit/1a6a5d02a9eefea1ac3b3a70cbaa2b231f0ceaee) |
| Measured QA checkpoint | [fb51411596305274b0fcc146468cb2445d2022d8](https://github.com/BitsTested/Mia/commit/fb51411596305274b0fcc146468cb2445d2022d8) |
| Canonical projection and compatibility bridge | [ddfe173192e5e863561b9ecb15c4cc2af170bb60](https://github.com/BitsTested/Mia/commit/ddfe173192e5e863561b9ecb15c4cc2af170bb60) and [92b3e5e5815e6d9f8952627ec9a94d05fa521f99](https://github.com/BitsTested/Mia/commit/92b3e5e5815e6d9f8952627ec9a94d05fa521f99) |
| Verified application asset | `application.zip`, 24,734,642 bytes, SHA-256 `a7e41250088bcdb7c4ec026380483b175077c193bc65b03efc38bb2255889795` |
| Draft-only staging | [e6bba715c74b9aac1d7d3e97bd462da30537b3a7](https://github.com/BitsTested/Mia/commit/e6bba715c74b9aac1d7d3e97bd462da30537b3a7) on `delivery/v0.9.5-owner-playtest`, [Actions verification](https://github.com/BitsTested/Mia/actions/runs/49912964640) |

[Full validation](095_REFINEMENT_VALIDATION.md) · [Every reviewed answer](095_REFINEMENT_RESULTS.md) · [CI and artifacts](evidence/095-refinement/ci.json) · [Hardware procedure](095_RECOVERY_ROADMAP.md) · [Previous handoff](095_WORKER_TO_MANAGER_HANDOFF.md)

## What changed

Closed two observed routing errors that inflated ordinary prompts to thousands of new tokens. The independent bicycle question went from 180.033 s to 5.263 s and the Spanish “en voz alta” follow-up went from 180.057 s to 15.122 s. A further limitation no longer automatically restores an obsolete suggestion. The matching turn went from 70.527 s to 31.423 s. These were hosted results on specific questions. Cold latency and bank medians varied. No change to the model, personal database format, timeout, output allowances, voice options or artwork. No answer cache or retry was introduced.

The owned runtime now checks process continuity, distinguishes cancellation and missing model from a GPU fault, withholds ambiguous device attribution and avoids context oscillation on eligible resident runners. Tests cover memory pressure, changes in power and simulated resume. Native frame scheduling bounds catch-up. Both latest Linux desktop runs passed the strict sequence assertions, including the initial observed phase. The earlier failed observation and measured scheduling delays remain in the evidence.

## Results and unresolved risks

- Actual Linux CPU on the final package had two cold answers at 17.785 and 14.172 s. Ten warm replies had 16.490 s median, 32.019 s p95 and maximum. No timeout. Strict review on all 12 responses found 4 passes, 6 partials and 2 failures. No claim of reliable 5–10 s conversation.
- [Windows CPU](evidence/095-refinement/windows/native.json) completed all 19 turns. Cold 8.026 s, warm median 17.313 s, p95 and maximum 35.082 s. Strict review produced 7 passes, 8 partials and 4 failures. Vulkan was requested but no Radeon was found. No layer was offloaded. Windows passed 654/654 regression checks and desktop smoke. Linux passed 653 with one platform skip and the browser passed 11/11.
- Offline memory median was 1.750 ms, p95 2.937 ms and maximum 6.922 ms across 192 real lookups, all without model calls. Separate profile reopens, dates, holidays and identity passed. Live cancellation on the earlier revision returned in 1.187 ms with no retained turn or recorded audio and recovered on the other profile.
- The strict speech job passed 5/7 required and 0/4 exploratory. Noisy Spanish, brief speech, code switching and negations need attention. A hosted native window with a real CPU model and synthesis produced PCM at 25.189 and 28.264 s in two runs. No physical speaker onset was observed. All 50 shipped sprite files match 0.9.4. One speech interval reached 328 ms despite correct phase order.
- Exact 0.9.4 controlled in-app upgrade, automatic restart, two profiles, model marker, preferences and full rollback passed on Linux and Windows. The public codeload tree and the exact asset re-downloaded from the GitHub draft also passed in a separate Linux rehearsal. The release inventory and asset endpoint were simulated in that rehearsal. No personal machine was touched.

## First incomplete engineering objective

Independently review the long-session covered-container failure and the contradictory quiet-activity answers. Preserve the rejected outputs and use an unseen switched-language condition to test a general correction. Do not lengthen the timeout, silently replay, reduce answer quality, hardcode the prompt bank or admit an unverified output. Preserve the profile and speech safeguards. The next speech work should address the short and noisy errors without broad transcription replacement.

Hardware remains essential for Radeon Vulkan discovery and actual layer placement, shared memory while resident, 15 W battery and external power latency, suspend and resume, authentic microphone and speaker timing and applying an authorized update on the real owner system. Follow the bounded procedure in the roadmap. Neither a public playtest nor a passing workflow establishes acceptance.
