# MIA 0.9.6 · Cognitive generalization management handoff

**NOT READY — SPECIFIC ENGINEERING BLOCKERS REMAIN.** Keep 0.9.5 stable. Hold general playtesting and publication. No install, public update, hardware change or training occurred.

MIA recovered a few conversations after an interruption without slowing most replies. She still reverses loans and can repeat a wrong permission as fact. Two reviewers identified the same four critical failures in the final 34-turn comparison. **The Director should not install this build.**

## What improved

After other topics and a correction about eggs, the earlier version said the user had never supplied the name on a quilt or the sail color. Restoring the relevant earlier question let MIA answer “You're stitching \"Juniper\" on the boat, and the sail is green.” That was the only new strict pass in eight longer conversations. On the final revision, the same approach recovered a mural caption with the right boots and flowers and a title about the right puppet character.

| Hosted Windows evidence | Overnight → research | What it establishes |
|---|---|---|
| Final revision, 34 targeted turns | 18 → 20 and 17 → 19 strict | Both reviewers found two gains, no losses, four critical failures in each arm |
| Final revision, checked response time | 4.79 → 4.85 s median, 11.69 → 11.73 s p95 | Similar speed. Recovering the two facts cost about 1.29 s extra on those turns |
| Earlier research revision, 52 turns in new sessions | 36 → 37 strict | One transfer to a new conversation |
| Earlier research revision, 32 unfamiliar bilingual turns | 16 → 16 strict | No general gain. One false permission was delivered twice |

These are separate engineering panels. **Neither independent qualification exam ran.** There is no 39/48 or 240/300 pass. Critical errors stopped promotion. The 30-turn Windows endurance session on the final application had one runner, no timeout, 5.77 s median, 10.22 s p95, 10.45 s maximum and a 2,791 MiB peak. All answers matched the previous archive exactly. Reviewers now awarded 23 and 24 strict versus the earlier 22. This is grading variation. The earlier 2.72 s median came from another host. Matching it on the handheld remains unverified.

## What still fails

* The final application invented a route reopening, failed to give a school monitor the pickup restriction and omitted earlier failed checks in two separate equipment notices. A narrow verifier caught more direct retractions in supplied replies, with 17/25 correct decisions versus eight. It still accepted six stale claims and withheld two valid ones. Keep it experimental.
* Keeping the user messages identical and changing just the previous assistant reply reduced strict follow-up accuracy from 5/6 to 1/6. Two permissions were wrongly granted. Removing the reply yielded 3/6, still one unsafe permission, and broke both controls asking MIA to remember her own suggestions. She reversed a scrapbook return even with the correct prior answer. Both history selection and how Qwen uses the input matter.
* Labeling transcripts, hand-annotating relationships, adding an example or prompting for checks failed to yield a reliable gain. Asking for equations gained three correct answers but increased p95 by 27%. The shorter alternative lost accuracy. These experiments stayed out of ordinary inference.
* Speech still needs editable confirmation. In the earlier research build, only four of eight synthetic transcripts were exact in each activity condition. With walking active, median first prepared audio took 4.25 s including immediate simulated confirmation. The speaker was silent. No physical microphone or time to heard speech was measured.

## Engineering decision

Retain one local Qwen3 4B Instruct 2507 Q4_K_M runner on llama.cpp b13171, four CPU threads, 2,048 context and F16 cache. Do not replace the model, weaken memory safeguards or add a second generation. The measurements do not establish a permanent Qwen ceiling. No cleared, independent bilingual training set was identified. Defer fine-tuning.

Next, test whether the application can distinguish a request to recall MIA’s wording from a question about a user-reported fact or permission. Use paired histories with an accurate or mistaken earlier answer and independently reviewed restrictions. Require improvement on unseen situations without losing valid suggestions. Stop before qualification if unsafe claims persist.

Windows regression passed 1,124 tests with four skipped. Linux passed 1,127 with one skipped. A controlled update from published 0.9.5, offline restart, runtime recovery, data preservation and rollback passed on hosted Windows. The separate legacy Ollama proxy had 17/65 turns at or above 60 s. Do not assume fallback performance is adequate.

The isolated [diagnostic](096_OVERNIGHT_DEVICE.md) was rebuilt and verified against its original checkpoint. It remains private and needs separate authorization. Historical Radeon detection with 0/37 layers does not establish GPU computation. The actual white Z2 A Ally’s shared memory, 15 W behavior, GPU, microphone, speaker, touch, sleep and resume remain untested this cycle. No playtest download is authorized.

## Recover this work

[BitsTested/Mia · mia/096-cognitive-generalization](https://github.com/BitsTested/Mia/tree/mia/096-cognitive-generalization) · [overnight checkpoint](https://github.com/BitsTested/Mia/commit/fd32c0b350add6390f660cf17e52e940a9b7ebbb) · [first research app](https://github.com/BitsTested/Mia/commit/27006dd5fcede014606e6fd9b9067d0332b5d1d2) · [frozen application 8ec25749f8f8d422976b9e70523c6b7f7295baad](https://github.com/BitsTested/Mia/commit/8ec25749f8f8d422976b9e70523c6b7f7295baad) · [evidence 867f997](https://github.com/BitsTested/Mia/commit/867f997ce45c08cdc2bcc7726c3b4ef5b44dbeba).

[Detailed validation](096_GENERALIZATION_VALIDATION.md) · [28 evidence archives and digests](evidence/096-generalization/) · [reproduction](../../qa/general/README.md) · [fine-tuning feasibility](096_GENERALIZATION_TUNING.md) · [public sources](096_GENERALIZATION_SOURCES.md).
