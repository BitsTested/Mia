# MIA 0.9.5 · Worker to management · 17 December 2026

**Decision. Keep the feature freeze. Review this build before any change to the public channel.** The owner has requested an in-app playtest. The engineering improvements are real on hosted CPU, and the final application has outstanding accuracy and physical acceptance gaps. The existing unpublished draft is the older package. Do not publish that draft as the current build.

## Recovery

| Record | Exact identity |
|---|---|
| Repository and branch | [BitsTested/Mia · mia/095-performance-recovery](https://github.com/BitsTested/Mia/tree/mia/095-performance-recovery) |
| Earlier staged application | [1a6a5d02a9eefea1ac3b3a70cbaa2b231f0ceaee](https://github.com/BitsTested/Mia/commit/1a6a5d02a9eefea1ac3b3a70cbaa2b231f0ceaee) |
| Context selection | [92dcafb9b10351d4f162bd77a0b8263f5263deb5](https://github.com/BitsTested/Mia/commit/92dcafb9b10351d4f162bd77a0b8263f5263deb5) |
| Speech onset | [783ed90e3414480cce8883ff7800645da437ae8f](https://github.com/BitsTested/Mia/commit/783ed90e3414480cce8883ff7800645da437ae8f) |
| Corrected materials and comparative follow-ups | [3ebf32cdea2a0915a773a8f07d285c9119db58d7](https://github.com/BitsTested/Mia/commit/3ebf32cdea2a0915a773a8f07d285c9119db58d7) |
| Final application, greeting and topic handling | [177011709e95f71aef0cbd293f74c00b72cb920e](https://github.com/BitsTested/Mia/commit/177011709e95f71aef0cbd293f74c00b72cb920e) |
| Validation and recorded QA | [7fb7fffb74626e36eae2572c1b8610dca2a8b8b7](https://github.com/BitsTested/Mia/commit/7fb7fffb74626e36eae2572c1b8610dca2a8b8b7) |
| Application projection / delivery bridge | `f68d3d43430e2c4748a0fc04a1d71bae3a041b48` / `805fd2a9640c7058c5cf490e4943805638a0fa93` |
| Application ZIP | 24,738,790 bytes · SHA-256 `c122acb845b33646e5e705ececa857664b38fc7827f7d7fdd8beaacd7a06a84c` |

[Validation](095_FOLLOWUP_VALIDATION.md) · [Generated answers, timing and semantic decisions](095_FOLLOWUP_RESULTS.md) · [CI ledger](evidence/095-followup/release-ci.json) · [Windows job](https://github.com/BitsTested/Mia/actions/runs/49960942512) · [Controlled review kit](https://github.com/BitsTested/Mia/actions/runs/49960942512/artifacts/17074585830) · [Previous handoff](095_REFINEMENT_WORKER_TO_MANAGER_HANDOFF.md)

## Results

- Two previously unanswered questions about another person's property completed in 3.354 and 9.897 seconds without invented colors. On the nine-turn comparison against the earlier 0.9.5 draft, warm median fell from 29.326 to 10.603 seconds and p95/max from 180.022 to 29.323. Uncached runner input fell from 5,434 tokens to 719. The model and reply limits were unchanged.
- Across four final hosted Linux conversations, 24 warm replies completed, median 15.263 seconds, p95 29.485 and maximum 37.355. Twelve took under 15 seconds. The 28 total replies earned 13 passes, 10 partial and five failures in the engineering review. The reserved session's warm median was 21.904 seconds. No deterministic recall counts as neural speed.
- The actual Tk desktop greeting “Hola, ¿cómo te sientes hoy?” dropped from 155.739 seconds in the first correction to 17.721 seconds on the final package. A separate spoken explanation became more accurate but took 34.467 seconds from the end of simulated input to prepared speech. Actual audible latency was not observed. All approved walking directions completed a loop under load. The rear loop still showed some late intervals.
- On hosted Windows the final 19-turn exchange had a cold 8.017 s, warm median 17.740 s and p95/max 34.933 s, with no timeouts. The previous draft's warm median was 17.313 s. This comparison showed no sustained Windows speed gain. Seven replies passed semantic review, seven were partial and five failed. Windows requested Vulkan and used verified CPU fallback with 0/37 GPU layers.
- Linux passed 676 tests with one historical skip on each of two CI runs. Windows passed 677. The browser core passed 11/11. All 192 synthetic offline recall operations completed below 41 ms. Cancelled generation left no pending answer or speech, and the next profile recovered. With insufficient RAM the hosted runtime refused nine attempts in under one second each. Memory refusal is a failure to answer.
- The seven required synthetic speech cases now pass, up from five. Four exploratory dialect and code-switching cases still fail. Review of uncertain text is essential. No change to character artwork, model weights, speech choices or personal data.
- Windows and Linux verified controlled 0.9.4 update, restart, profile preservation and rollback. The canonical application and compatibility ZIPs match byte for byte across platforms. The 50 sprite files match 0.9.4. Physical owner data, real audio devices, Radeon execution and actual public delivery remain unexamined.

## First incomplete objective

Address multi-turn constraint violations and contradictory explanations on the pinned model. Begin with the marked failures in the [reply log](095_FOLLOWUP_RESULTS.md), especially the difference between a floating object at rest and a submerged object after release, and the omission of withdrawn resources. The alternate force-balance instruction worsened a Spanish follow-up and is excluded. Avoid tuning to the exact evaluation questions. Preserve the independently successful short greeting route. Keep transcript review active. Recheck only affected routes against fresh bilingual tasks and require a semantic improvement alongside the latency limits.

The [bounded hardware protocol](095_FOLLOWUP_VALIDATION.md#bounded-physical-acceptance-after-review) covers the real base Ally at 15 W and on external power, cold and resident memory headroom, CPU control and eligible hybrid and full offload. The owner should only need the regular Check for Updates path after a separate release decision. GitHub draft 485504045 still holds the previous asset, SHA-256 `a7e41250088bcdb7c4ec026380483b175077c193bc65b03efc38bb2255889795`. The current tested source is on the engineering branch. Its generated projection and bridge were verified locally and in the review kit and have no new public release ref. Verify both identities again before superseding any prior draft. A public numeric release would reach every eligible 0.9.4 client. Separate management disposition and the owner release condition remain open. No publication, merge or physical installation has occurred.
