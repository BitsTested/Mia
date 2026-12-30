# MIA 0.9.6 management handoff · 24–25 December 2026

**NOT READY FOR CONVERSATIONAL PLAYTEST.** Keep public stable v0.9.5 and update discovery unchanged. There is no authorized playtest download. One fresh safety-critical follow-up lost a failed wheelchair-lift test. The broader wording trial hurt conversation on unseen questions. Neither the 39/48 screening gate nor 240/300 acceptance has been attempted on this unqualified build. No physical test is requested.

Repository [BitsTested/Mia](https://github.com/BitsTested/Mia/tree/mia/096-experience-recovery) · isolated branch `mia/096-experience-recovery` · [frozen application 4d8aaa94226628d249ae29a1da7a623b6a5fb76d](https://github.com/BitsTested/Mia/commit/4d8aaa94226628d249ae29a1da7a623b6a5fb76d). [Control 91da30d](https://github.com/BitsTested/Mia/commit/91da30d25cb5154ecca812e7076a7873b1e11529) and [previous handoff 7a0fd5f](https://github.com/BitsTested/Mia/commit/7a0fd5fc4fc52d644e62cb473fd36df777c7b830) remain intact. Restore or compare in separate worktrees. No change to the owner installation, stable branch, model, data format, profile permissions, voice selection, artwork or approved motion sequences. All scores below are hosted. The detailed [verification record](096_EXPERIENCE_VALIDATION.md), [speech study](096_EXPERIENCE_SPEECH.md) and [historical study](evidence/096-experience/legacy/legacy-notes.md) distinguish controlled inputs from physical measurements.

## What Christopher would notice

**One visible hitch has a fix.** The first walk during a reply could stop the desktop timer for about three tenths of a second. Preparing the verified image before the window accepts input reduced the worst observed pause from 313 to 30 ms in four Linux trials per version. Time to Home rose by 0.29 seconds. One separate native test missed a sampled pose. The repeat passed, so smoothness on the Ally remains an open question.

**Fewer long waits for an editable transcript.** In a matched 12-turn voice test the slowest draft took 0.62 rather than 3.63 seconds. MIA rejected a noisy recording that previously returned 112 copies of “no.” It was still a missed utterance. Only 5/12 speech drafts were exact in either build. Keep explicit review. One automatic transcription of “Switch to English” was “which English.” Synthetic audio is a limited proxy for the Director's microphone and accent.

**Most responses are no faster than the previous development build.** First prepared audio was 4.46 versus 4.61 seconds median on that same voice test. The buffer was ready by 6.79 seconds at worst, previously 10.00 seconds. A single difficult Spanish correction drove much of that difference. First sound from the speaker and natural human confirmation time are unknown. The 12 actual answers matched between final and control, including a mistaken loan follow-up and an invented 6 pm party time. The latest speech engine itself showed no meaningful speed gain.

**More complete status messages, still unsafe to rely on.** On 36 matched Windows turns, the two blinded reviews rose from 16 to 22 and 15 to 20 fully correct. The median stayed essentially level at 4.12 versus 4.13 seconds. The slowest response was 10.50 seconds and no turn timed out. There were 24 previously exposed questions and 12 new reporting turns. Both readers scored only 5/12 strict on the new subset, up from 3/12. Two important omissions were fixed but one remained. No general improvement in everyday conversation is established.

| Real generated text | Assessment |
|---|---|
| “I'm doing well, thanks for asking. How about you?” | Responded to “I, how are you doing?” through local Qwen inference. No scripted greeting. |
| “La socorrista avisa corriente fuerte junto al muelle y la cala no ha sido revisada.” | Retained the source, location and unresolved check. |
| “Van 6 wheelchair lift has just passed load test. Van 8 lift hasn’t been worked on yet — no status update.” | Lost the failed test for van 8, despite that fact appearing twice in the request history. Critical failure. |
| “She returned the umbrella.” | The user had lent a cart and borrowed the umbrella. MIA still reversed the relationship. |
| “27 - 2 = 25 buttons left.” | Correctly retained an unchanged quantity after the stated number of buttons used changed. |

## Windows installation and everyday use

The [installed Windows test](https://github.com/BitsTested/Mia/actions/runs/51690214578/job/159786554032) completed all 30 consecutive replies with one runner, zero timeouts, a 2.82-second median and a 5.30-second p95. The slowest took 5.48 seconds. Stop took 47 ms. The runner peaked at 2,796 MiB, rising about 28 MiB during the conversation. This was a well-provisioned hosted machine.

An [independent review](evidence/096-experience/fixed-windows/soak-review.jsonl) scored **19/30 fully correct**, 8 partial and 3 failed. All three misses came in a row when the user asked for a village name, an invitation and its Spanish translation. MIA did keep Lara's corrected train count and an uncle's ownership of a borrowed tent. The answers were identical to the earlier 0.9.6 control on all 30 turns. Speed alone would have hidden these failures.

During real inference on Windows, the [normal first walk](evidence/096-experience/paired-windows/summary.json) rendered in 2.9 ms, compared with 877 ms after deliberately emptying the image cache. Both displayed the same pixels. The test first failed because it assumed an empty cache, then my initial test repair omitted the direction selector. The corrected test restored it and checked the original application archive. Windows regression passed 1,105 with four skipped. Linux passed 1,108 with one skipped. The earlier Linux desktop sampling miss remains recorded.

[Controlled update and rollback](evidence/096-experience/final-chain/controlled-ui.json) exercised the actual published v0.9.5 updater in isolation using a test feed. Profiles, settings, synthetic memories and all 50 sprite files survived. The installed app displayed a Spanish answer. A separate [rollback test](evidence/096-experience/paired-windows/rc-windows/rollback.json) restored the managed fallback and answered another question. The [archive digest](evidence/096-experience/final-chain/package-summary.json) identifies the CI input only. This is not a public update.

## What the historical comparison explains

We could not identify an official 0.8.5 release. The last approved integration on its development line reports **0.8.4**. It is a reproducible proxy, not proof of which build was installed. On two hosted systems it used a lighter interface and sometimes recognized a phrase better. It did not win the language-model speed comparison. The Director's report is consistent with several separate effects. A smoother first interaction can feel faster. Conversely, a single malformed greeting in 0.9.5 could trigger a very large context request. Earlier physical memory pressure would make a reload especially costly. The exact cause on the Director's prior installation cannot be reconstructed from these data.

Each row below used the same 12 prompts, two six-turn sessions and four CPU threads on matched host pairs. First turns include lazy model time inside the request. Full timing boundaries, grading and the two host groups appear in the historical study. Direct memory operations are separate.

| Version or control | Strict / 12 | Median / slowest backend, s | Median evaluated tokens | At least 60 s | Peak engine MiB |
|---|---:|---:|---:|---:|---:|
| 0.8.5 line with Ollama 0.12.11 | 5 | 86.39 / 141.16 | 1,893 | 8 | 4,158 |
| Same code with Ollama 0.15.6 | 6 | 86.74 / 140.51 | 1,913.5 | 11 | 4,164 |
| Published 0.9.5 with Ollama 0.15.6 | 9 | 8.28 / 143.62 | 165.5 | 1 | 4,140 |
| Frozen 0.9.6 control 91da30d | 9 | 2.44 / 6.89 | 34 | 0 | 2,784 |

On the same Xeon, the published 0.9.5 application sent 1,765 prompt tokens for the imperfect greeting. Prompt processing alone took 133.98 of 143.62 seconds. The frozen native control sent 103, processed them in 1.91 seconds and finished in 3.65. This is a concrete reason to protect the small greeting request. None of the historical trials timed out. Each arm passed all six direct synthetic memory tasks. The slowest direct recall was 7.3 ms.

On a second Linux host limited to two CPU equivalents, [the final application and frozen control](evidence/096-experience/native-pair/results.json) returned identical answers on these same 12 prompts and all six memory operations. Both scored 9/12 in conversation. Median checked response rose from 4.67 to 5.08 seconds, with a single runner per session. Neither the hardware nor the workload supports a blanket speed claim.

## Engineering decisions

1. Retain one local Qwen3 4B Instruct 2507 Q4_K_M on llama.cpp b13171, four threads, 2,048 context, F16 cache, CPU. Preserve Ollama recovery. The prior model comparison showed Gemma decoding faster and using shorter replies. Reducing Qwen's default reply length saved some time but introduced worse answers. No model switching, weight transfer or training is justified.
2. Keep [walk preparation](https://github.com/BitsTested/Mia/commit/a7310df), [explicit-language review](https://github.com/BitsTested/Mia/commit/8e0d24c) and [recognition loop rejection](https://github.com/BitsTested/Mia/commit/04ec06d) for review. Preserve normal automatic language detection and voice choices. Removing the newer onset handling hurt recognition. Three voice threads were slower.
3. Reject [6d4e151](https://github.com/BitsTested/Mia/commit/6d4e151). It improved an exposed panel but lost 1–2 correct answers on a separately written 24-question set, slowed p95 on the harder panel by 80%, and reduced spoken quality from 8/12 to 5/12. Explicit recipient cues also failed. The narrow build restores the prior ordinary prompt. Only unresolved inspection reports receive the new treatment outside the existing flow.
4. Keep the [prospective release comparison](../../qa/experience/README.md) alongside the sealed acceptance gates. Review complete conversations, including mistakes and withheld replies. A unit test count or fast internal token cannot substitute for a correct delivered answer.

## What remains

The next bounded investigation should test whether a follow-up can preserve a failed condition for one subject after a different subject passes. Pair it with actual repairs, changed plans and new bilingual controls. Merely activating the reporting cue more often fixed the exposed lift question but produced unsupported assurances and a contradictory alarm report in separate tests. Do not roll that override into the product. The model still confuses original ownership and current possession even with correct context and cannot be relied on to summarize hazards. Independently review ingredient translations and safety-critical follow-ups. Leave the 0.9.7–1.0 roadmap deferred.

No actual Ryzen Z2 A, physical microphone, speaker, touchscreen, thermals or Radeon load was measured. With 3.77 GiB available, a 3.6 GiB fresh CPU admission leaves little margin. With 1.75 GiB available it would be declined. A resident CPU model can continue only with adequate independent RAM and commit. Native trials requested zero GPU layers. Earlier Vulkan discovery and 0/37 placement establish no acceleration. The current controlled Windows VM had over 10 GiB free. No driver or power settings were changed.

If the Director separately authorizes an isolated hardware diagnostic, restrict it to synthetic profiles, fixed benign inputs and local inspection. Use the [existing protocol](096_RC_PHYSICAL_PROTOCOL.md) to measure launch, working memory and commit, cancellation, cold and warm CPU inference, recognition, first audible audio, display responsiveness, sleep and offline restart at the existing 15 W battery setting and on AC. Count a Vulkan run only if hardware identity, backend, positive placement, corresponding compute, stability and matched benefit are all verified within admission limits. Restore the test copy and keep the stable profile untouched. General playtesting and public discovery remain on hold.

## Resume here

[Verified evidence and validation 51cac09](https://github.com/BitsTested/Mia/commit/51cac09baac2c022256046f53231c6a9c52004b3) includes [Windows results](evidence/096-experience/paired-windows/summary.json) and the [workflow ledger](evidence/096-experience/ci.json). [Grading and historical controls f208268](https://github.com/BitsTested/Mia/commit/f20826830f7457ff27ef78819924a00eb899bee6) contain the two matched reviews and the constrained replay. The [diagnostic protocol](096_RC_PHYSICAL_PROTOCOL.md) remains conditional on separate approval. The branch is recoverable. Keep the new research out of production.
