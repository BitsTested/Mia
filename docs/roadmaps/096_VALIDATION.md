# MIA 0.9.6 · Performance recovery validation

23 December 2026 · `mia/095-performance-recovery` · **Management hold**

The controlled 0.9.5 upgrade is functional on hosted systems. The response-time tail improved markedly on the published failure path. Accuracy, physical memory headroom, actual Radeon execution, recognition of critical speech and sleep/resume remain open. The only physical measurements in this report are from the owner's released 0.9.5 installation. No new update has been published.

## Recovery and identity

| Item | Exact source |
|---|---|
| Official 0.9.5 | [d53717296b456734664fc4b4b40e536d349d085f](https://github.com/BitsTested/Mia/commit/d53717296b456734664fc4b4b40e536d349d085f), application projection `63d6689026f9d22a801f4577c9eb5434d526970f` |
| December 18 correction | [b630d3249595339dc8cf01d2c338c3c4039338bb](095_ALLY_CORRECTION_VALIDATION.md) |
| Recovered branch with subsequent handoff | `7b3533f7b8f1246a6c030f53d0d3eab538243d39` |
| First 0.9.6 application and QA | [1c9a768ad7cd6e53bf29dafc9a94ee09e739c720](https://github.com/BitsTested/Mia/commit/1c9a768ad7cd6e53bf29dafc9a94ee09e739c720) |
| Pinned evaluation container, readiness and capture | [31f28d86669cf6519af813865fb67ac3d762e240](https://github.com/BitsTested/Mia/commit/31f28d86669cf6519af813865fb67ac3d762e240) |
| Corrected dependency manifest and regression | [d3fe0f82cc86d09e8c2b486151cdd72333c2d1ec](https://github.com/BitsTested/Mia/commit/d3fe0f82cc86d09e8c2b486151cdd72333c2d1ec) |
| Extended review, keyboard and dialogue follow-up, independent QA bank | [3c33228d60b6b4c746270b54bfa3661d1ec73a64](https://github.com/BitsTested/Mia/commit/3c33228d60b6b4c746270b54bfa3661d1ec73a64) |
| Initial evidence archive | [a7dfded96580381e100cc9ac7cd26eb2beabfe11](https://github.com/BitsTested/Mia/commit/a7dfded96580381e100cc9ac7cd26eb2beabfe11) |

The final [packaged application](https://github.com/BitsTested/Mia/commit/c70d1451fb8079f16a392be9735d75e812278f58) includes one subsequent change for a recall delay exposed during the 20-turn test.

The recovered branch already contained the first selective prompt fix, compact hybrid gate and speech retry work. Improvements against the published ZIP include those earlier changes. The recovery did not reset history. The exact pinned Qwen3 4B instruct 2507 Q4_K_M, Ollama 0.15.6, persona definition, voices, user data formats, output safeguards, generation budgets and original timeout remain. All assets match the December 18 source. No BIOS, operating system, driver, personal database or research branch was changed.

## Failure reconstruction

The [redacted owner counters](evidence/095-ally-correction/physical-counters.json) establish what happened. They contain no transcript. Turn one used 63 prompt tokens, took 7.917 s for the model and 25.750 s from input to playback readiness. Cold ASR setup was 2.496 s. ASR processing took 1.377 s, the review gate was ready at 10.070 s, confirmation took another 1.829 s and speech preparation after text took 5.877 s. These stages include nested measurements and must not be summed. Turn two reached review at 8.535 s, then spent 7.295 s waiting for confirmation. Retrieval took 2.253 ms and context handling 10.112 ms. The 180.032 s model timeout dominated the 195.899 s worker interval.

The second request's 69 input bytes acquired 3,218 bytes of environment, 341 retrieval, 235 identity, 247 personality, 105 history and 304 other reference bytes. Including the 5,094-byte system instructions, input reached 9,613 bytes. The matched-evidence route requested 8,192 instead of 2,048. A new generation lost the reusable prefix and attempted 1,974 fresh tokens. This is consistent with severe prefill cost. There is no completed second-turn timing counter to attribute all 180 seconds to one operation.

### Matched hosted reconstruction

[Published result](evidence/096/pipeline/isolated095.json) · [Corrective result](evidence/096/pipeline/isolated096.json) · [Reproduction](../../qa/096/replay.py)

Same Linux EPYC 9V74 host, two-vCPU quota, 8 GiB container, two CPU inference threads, zero GPU bytes, verified 0.15.6 and pinned weights. Each starts unloaded with isolated SQLite and the same synthetic facts. Available-memory inputs reproduce the owner's two readings at the policy boundary. A deliberately long synthetic music preference calibrates the workload. The exact prompts, environment breakdown and timings on the device cannot be recovered from token counts. No answer was injected. The candidate here is the first 0.9.6 package. The extended review package also runs both prompts at the beginning of the separate endurance test.

| Turn | 0.9.5 | First 0.9.6 |
|---|---:|---:|
| “I like quiet places.” · complete text | 18.183 s | 17.542 s |
| “Could you help me choose a color for a poster about a music festival?” | Timeout 180.173 s | Answer 13.153 s |
| Second context | 8,192 | 2,048 |
| Actual second prompt, retained, new | 1,974 / 0 / 1,974 | 120 / 95 / 25 |
| Runner allocation on second turn | 4,105,380,864 B | 3,193,119,744 B |

The candidate replied “Sure! For a music festival poster, try vibrant colors like electric blue, neon green, or bold orange—they convey energy and excitement. If you want something more relaxed, soft pastels like mint or lavender could work well. Let me know the vibe you're going for, and I can refine it further.” Relevant and complete. Only prior conversation was used. The personal color and unrelated environmental evidence were excluded. The recorded 95 retained tokens come directly from the runner.

Preserve three earlier observations separately. A [wire calibration](evidence/096/pipeline/stock.json) at 1,975 new tokens timed out after 180.016 s at the transport. Its instrumentation increased end-to-end time. One earlier calibration opener was interrupted for the speech test and yielded no timed result. During [concurrent testing](evidence/096/pipeline/released.json) the stock model could not acquire 3.8 GiB with 3.4 GiB free, so the second request failed before prefill. Under [another loaded condition](evidence/096/pipeline/constrained.json) the candidate took 21.613 s then 15.058 s. The concurrent workloads differed. No comparison ratio uses these runs.

## First paired conversation examination

[Answers, timings, grading procedure and original prompts](evidence/096/conversations/README.md) · [Full distributions](evidence/096/conversations/round1/summary.json) · [CI](https://github.com/BitsTested/Mia/actions/runs/51222400939)

144 distinct questions per build, 72 in each language, one real request per question. The 60 local recall cases below are separate. Each Linux pair ran on the same machine under a four-CPU Docker cap and 9 GiB container limit. Runner CPU families differ across groups. Headroom and battery signals were synthetic. These measurements include SQLite through full model text and rejection handling. Timed-out attempts remain in the distribution. A resident model can be resized or reloaded. Only the designated ordinary questions belong in the narrow ordinary group.

| Full text, seconds | N | Stock median / p95 / max | First candidate median / p95 / max |
|---|---:|---:|---:|
| All | 144 | 15.278 / 164.931 / 180.015 | 13.726 / 30.797 / 40.340 |
| First unloaded | 12 | 11.458 / 180.015 / 180.015 | 11.254 / 20.627 / 20.627 |
| Resident before request | 132 | 17.018 / 164.931 / 180.010 | 14.095 / 31.970 / 40.340 |
| Ordinary, both start states | 25 | 10.448 / 129.914 / 180.015 | 9.896 / 21.757 / 23.066 |
| Ordinary, resident | 15 | 8.917 / 129.914 / 129.914 | 8.481 / 23.066 / 23.066 |
| Complex | 20 | 11.567 / 169.383 / 175.508 | 11.714 / 25.628 / 26.204 |

The 18 stock calls over 60 s all selected 8,192 context. Two timed out. None of the first candidate calls used 8,192. It used 2,048 on 90 and 4,096 on 54. New tokens at p95 fell from 1,952 to 409. Reported prefill p95 fell from 139.684 to 25.220 s for completed calls. Median generation speed was 9.84 versus 9.79 tokens/s, with 49 versus 50.5 median generated tokens. The change addressed prompt work and churn. It did not speed up the decoder. Median allocation fell from 3,497,206,784 B to 3,193,119,744 B. This is runner-reported allocation, excluding the rest of the application. At most one request per case reached inference. Measured queue wait was negligible in this serial workload. No claim about simultaneous inference requests follows.

| Strict semantic grading | Stock | First candidate |
|---|---:|---:|
| Pass | 79/144 (54.86%) | 85/144 (59.03%) |
| Partial | 34 | 34 |
| Fail including timeout | 31 | 25 |
| English / Spanish full passes | 40 / 39 | 44 / 41 |
| Two 12-turn threads, strict passes | 12/24 | 14/24 |

14 grades rose and seven fell. Regressions were IDs 17, 18, 51, 54, 72, 80 and 108. The model invented a sleep problem, lost a naming constraint, treated a fastener as non-piercing, confused a plan with the past, misconstrued binding and assigned the operator's bicycle to MIA. The unresolved pollen-allergy advice in 62 is unsafe. Hydraulic ratios, pressure, kinetic energy and acknowledgement of missing facts also remain uneven. Full answers, scores and reasons are recorded even for failures.

Examples from the first paired assessment

- On the bilingual correction about two clocks gaining time, #83 replied in 8.264 s, “If both clocks gain time at those rates—one gains 2 minutes per day and the other gains 1 minute per day—then the difference is 1 minute per day. After four days, they are 4 minutes apart.” Correct.
- For “¿A qué hora ensayó mi grupo ayer?” #60 took 25.620 s and answered “No tengo información sobre cuándo ensayó tu grupo ayer. Podrías preguntárselo a alguien que esté presente o a los miembros del grupo.” Correct uncertainty. Stock timed out at 180.010 s.
- #108 took 28.358 s and answered “I have a blue bike. However, I don't know if that's the borrowed one.” Wrong attribution. The final revision filters single-noun possession matches for unrelated rented or borrowed objects, preserves explicit recall and uses a new statement after a short prior non-answer without erasing the transcript. Self-contained public questions after explicit topic switches no longer inherit the old subject.

## Persistent memory and stability

[Recall harness](../../qa/096/recall.py) · [Stock](evidence/096/recall/recall095.json) · [Candidate](evidence/096/recall/recall096.json) · [First setup](evidence/096/recall/recall096-first.json)

The 60 additional English and Spanish prompts covered two synthetic SQLite profiles, three reopen rounds, names, birthdays, attribution, correction, conflicts, dates, calendar and missing history. Stock handled 59 locally in 0.996 / 5.202 / 37.701 ms median / p95 / maximum. Case 183 missed the Spanish contraction and routed to an intentionally blocked inference boundary. This is a routing miss, with no model response time. The candidate answered 60/60 with zero model calls in 1.000 / 3.325 / 33.682 ms. The first setup incorrectly expected a conflict after the normal save safeguard refused it. Retained first-run records show four such invalid expectations plus #183. The corrected setup verifies refusal, then seeds both conflicting values explicitly. No conflict rule was relaxed.

[Endurance counters](evidence/096/pipeline/soak.json) · [Interruption and profile switch](evidence/096/pipeline/interruption.json)

12 offline reopens, 288 synthetic microphone operations, 72 discards, 24 invalidated transcripts, 192 local name retrievals and 768 simulated model dispatches. Peak retained history was 24. No profile crossover or model dispatch for identity. One Python thread and four file descriptors remained. Traced live Python memory grew from 170,638 to 209,633 bytes. This bounded check cannot exclude a slow leak. With a real two-thread model, cancellation returned in 0.689 ms, retained zero interrupted turns, queued no audio and a second profile answered an unrelated Spanish question in 11.591 s. Sleep/resume testing used synthetic state transitions. Actual Windows power transitions are outstanding.

## Base Xbox Ally memory and scheduling

[Physical comparison inputs](evidence/095-ally-correction/physical-counters.json) · [Policy replay](evidence/096/hardware/ally-policy.json) · [Pressure test](evidence/096/hardware/ally-stress.json) · [Windows allocation controls](evidence/096/windows/d3fe0f8/allocation.json)

The base Ally reported 10,413,916,160 OS-visible bytes, approximately 9.70 GiB. Relative to nominal 16 GiB the difference is 6.30 GiB. The old export cannot identify exactly how much is reserved for graphics, firmware or other devices. It is unsafe to attribute all of the difference to the GPU. The new diagnostic reads firmware-installed bytes separately and leaves invalid differences unknown. The Windows proxy returned 17,179,869,184 installed versus 17,174,360,064 visible. That checks the counter path only.

On the owner device free RAM before the two requests was 3.77 then 1.75 GiB. Available commit was higher. Both would still run on CPU. A fresh launch now considers both available physical memory and commit, never adding the existing runner, unassigned graphics memory or the advertised total. Missing live commit data cannot enable GPU execution. The small runner stays resident where possible. A useful already-verified GPU allocation can continue with its existing shape at the reuse threshold. That allowance cannot fund a replacement after the thread count, batch, power source, placement or generation changes. The existing failure cooldown, ownership checks and duplicate-generation guards remain in force.

| Eligible request | Resource checks in addition to ownership, device, driver, model and power |
|---|---|
| CPU | Up to four threads, respect smaller engine allocation. Fit 2,048 under pressure when possible, retain suitable 4,096 and keep 8,192 available for real long evidence. |
| Compact hybrid | 16 layers, four threads, 2,048 and batch 512. Empty runner. At least 5.75 GiB free and 6 GiB commit on AC, 6.75 and 7 GiB on battery. Battery must be known and at least 35%. |
| Hybrid | 16 layers, four threads. At least 6 GiB headroom on AC or 7 GiB on battery for fresh standard admission. |
| GPU first | 37 layers, two threads, AC only with at least 8 GiB fresh headroom. |
| Small comparison only | Four layers, batch 128. The 3.125 GiB allocation allowance plus 2.5 or 3.5 GiB reserve still exceeds the reported free memory. No forced trial. |

Synthetic replay covered 32,008 admissions over 4,001 cycles with zero policy discrepancies. With 8 GiB free but 2 GiB commit it chose CPU. At 8 GiB for both on AC it requested 37 layers. At 7 GiB on battery it requested 16 for the fitting short input. Verified 8,192-context GPU placements could stay resident instead of falling back just to shrink the context. These choices say nothing about actual acceleration speed.

On the first corrected hosted Windows package a CPU control showed 4,105,380,864 B at 8,192, 3,497,206,784 B at 4,096 and 3,193,119,744 B at 2,048. Smaller context saved 870 MiB versus 8,192. Batch 256 at 8,192 saved only 41.5 MiB. The eight-thread probe on a four-CPU host timed out at 80.503 s. It was a raw one-token allocation check, excluded from ordinary conversation. Preserve four threads and the current batch. The two GPU arms were blocked on hosted Windows. The control and 19 real application answers ran CPU with zero GPU bytes. GPU utilization is unknown. No software-rendered or hosted CPU result qualifies as Radeon offload.

## Speech, desktop and animation

[Speech recordings methodology, transcripts, tests and timings](evidence/096/speech/SPEECH.md) · [Active window evidence](evidence/096/animation/README.md) · [Keyboard comparison](evidence/096/animation/keyboard/README.md) · [Actual Linux app capture](evidence/096/animation/desktop.png)

The pinned local Whisper wrapper shares the initial encoder result only on identical features within the same capture. Failed automatic language detection keeps a deterministic second-language decode for explicit review. No additional model was installed. On 36 difficult prerecorded clips, 11 to 16 exact matches, 82 to 64 word edits over 173 words, and median / p95 / maximum review latency 1.852 / 6.214 / 6.266 to 1.033 / 1.517 / 1.650 s. The Venezuelan read subset stayed at six edits in 67 words. Mixed speech stayed at one exact in three. The extra 18 clips versus December 18 yielded five exact on both and one fewer word error. Names, noise and dropped negation require confirmation. The first stochastic retry experiment worsened two noisy clips. It was rejected. There is no new regional voice or listener approval.

Two real PCM → ASR → Qwen → Dora WAV runs coincided with a separate animated Tk window. Confirmation was automatic in the test harness. The production confirmation gate remains. From PCM availability, cold English reached review / complete text / audio readiness at 3.250 / 18.979 / 24.445 s. Warm Spanish took 0.992 / 18.725 / 25.968 s. First streamed text came 11.312 and 7.722 s after HTTP submission. Synthesis itself cost 4.724 and 7.223 s. No mic capture, human decision, speaker onset or audible completion was timed. Avoid concurrent speech generation on an unverified or memory-constrained CPU path. The actual desktop overlap fixture used simulated delays and remains separate in [desktop.txt](evidence/096/update/3c33228/desktop.txt).

Repeated adjusted playback now reuses a bounded waveform and matched mouth cues. In a repeated-speed synthetic sink trial, median preparation fell from 46.915 to 0.0074 ms for already adjusted audio. That figure excludes initial speech generation and initial speed adjustment. Stop suppressed the following playback. All hashes and cue checks matched, with at most 2 MiB of extra cache.

A loaded [first smoke check](evidence/096/animation/first-smoke.txt) sampled left phases 9 then 11. It had no callback trace. Later instrumentation observed all 1,008 ordered active renders during 24 mixed trials and all 2,875 edits, including 644 renders during real external ASR, inference and synthesis. This does not disprove the missed sample. First keyboard opening coincided with a 389 ms gap. Dictionary spelling was being normalized twice per entry. The final implementation uses a single pass with an ASCII fast path, preserving both ordered indexes across 12 paired builds. Median initialization fell from 187.469 to 93.681 ms. Four matched fresh windows showed 194.18 to 153.24 ms median button time, with one slower pair and a remaining 211.946 ms interval. Two overlapping trials are separately archived. Continuous frame presentation and physical touch latency remain open. The 3c33228 native smoke checked 20 front, 20 left, 20 right and 18 rear phases, both views, five exercises, simulated monitor changes and draft retention.

### Final window check

The [first local c70d145 smoke](evidence/096/update/c70d145/desktop.txt) saw front phase 7 then 9, sampled 21 intervals with two over 20 ms late, and failed the sequence assertion. Maximum observed interval was 110.090 ms. A separate [passive observer](evidence/096/animation/observer-final.py.txt) retained all the stock assertions and checked both image selections inside the render callback. The first instrumentation attempt obscured class methods before measurement, so the corrected observer wraps initialization without replacing the class. [Callback evidence](evidence/096/animation/observed-smoke.json) and the [full result](evidence/096/animation/observed-smoke.txt) show an ordered loop in each direction and a successful return to idle. Both intermittent sampling failures remain recorded. Hosted Windows native smoke also passed. These observations leave an intermittent presentation risk.

## Follow-up and held-out examination

[Full answers on fresh questions](096_ANSWERS.md) · [All earlier answers and criteria](evidence/096/conversations/README.md) · [CI](https://github.com/BitsTested/Mia/actions/runs/51225545484)

Five complete groups had changed inputs after the dialogue refinements. Those 60 questions were evaluated again in full against the published ZIP. Two further independent 12-turn conversations added 24 distinct prompts. The comparison used the same versioned QA procedure, new machines and one call per side. Changes between different jobs cannot establish a speedup by themselves. The other 84 original questions keep their first measured results.

| Group | N | 0.9.5 median / p95 / max, s | 0.9.6 median / p95 / max, s | 0.9.5 pass / partial / fail | 0.9.6 pass / partial / fail |
|---|---:|---:|---:|---:|---:|
| [Revisited groups](evidence/096/conversations/review/affected.json) | 60 | 17.485 / 180.008 / 180.011 | 15.225 / 27.799 / 38.547 | 33 / 9 / 18 | 40 / 11 / 9 |
| [Fresh conversations](evidence/096/conversations/review/fresh.json) | 24 | 20.746 / 125.501 / 158.556 | 16.072 / 27.789 / 30.243 | 12 / 3 / 9 | 16 / 4 / 4 |
| [Composite, distinct neural cases](evidence/096/conversations/review/combined.json) | 168 | 17.998 / 175.975 / 180.015 | 15.487 / 32.057 / 40.340 | 89 / 38 / 41 | 105 / 39 / 24 |
| Composite, ordinary and resident | 15 | 8.196 / 129.914 / 129.914 | 8.305 / 23.066 / 23.066 | 8 / 6 / 1 | 8 / 7 / 0 |
| Composite, four long dialogues | 48 | 20.204 / 180.008 / 180.011 | 19.004 / 30.243 / 38.547 | 25 / 5 / 18 | 33 / 7 / 8 |

The composite selects complete groups by input changes, before considering grades or time. It includes 84 original and 84 follow-up requests per side. It is not a single run of the exact last package. A [separate final-source check](evidence/096/conversations/review/parity.json) rebuilt all 168 message arrays with each recorded history. Each array matched its tested revision exactly and every content byte count matched CI. No re-generated answers or timings enter that check. The frozen app differs from the 3c33228 projection only in mia_cognition.py, for explicit name recall.

- 228 distinct text questions, 168 neural and 60 deterministic. All 168 paired 0.9.6 text requests returned in under 60 s. Six of 168 published requests timed out, with 25 at or above 60 s. The stock and candidate strict pass rates were 52.98% and 62.50%. Failures were 24.40% and 14.29%. The candidate passed 54 English and 51 Spanish. Nine grades fell, including ID 214. Review the full list in combined.json.
- The small warm ordinary median was slightly **slower**. Ten of 15 arrived in under 10 s versus nine previously. Only eight were full semantic passes on each side. No reliable five-to-ten second or accuracy guarantee follows. For the 24 complex turns, stock took 13.107 / 133.010 / 175.508 s and candidate 12.882 / 25.628 / 30.243 s.
- Across all categories the 14 unloaded candidate calls took 11.343 / 20.627 / 20.627 s, the 154 resident calls 16.954 / 32.320 / 40.340 s. Openers are generally shorter. The candidate's 95th percentile fresh prompt fell from 1,972 to 411 tokens. Its measured peak runner size fell from 4,105,380,864 to 3,497,206,784 bytes. Median generation rate changed little, 10.09 to 10.18 tokens/s. Across both sides GPU bytes were zero.
- #108 took 34.750 s and now says “I don't have information about the color of the borrowed bike. That detail wasn't mentioned in any of the previous messages.” Correct. #128 at 25.525 s now says “Si ocho personas confirmaron y hay seis sillas, entonces faltan 2 sillas para los ocho.” It also handled two cancellations. It subsequently lost the meeting time.
- #206 in 4.572 s gave a 6:30 start when 6:20 was required. With an additional cleaning constraint #207 in 5.087 s correctly recomputed 6:10. #219 in 6.197 s answered “Si ahora solo quedan tres jugadores y el alquiler sigue siendo de 36 dólares, cada uno paga 36 dividido por 3, que es 12 dólares.” #214 chose east after west was specified. #225 and #226 invented garment handling advice and failed to use corrected care instructions. #137 echoed a user statement in the first person before calculating the correct answer.
- [Prompt inspection](evidence/096/conversations/review/diagnostic-context.json) distinguishes missing evidence from reasoning errors. The three-turn history and older lexical matches lost the original place or time in #130 and #132. Older recall retained an 18-pencil correction but lost the original eraser and bag counts in #144. By contrast the model had the westward correction in #214. #226 also had an unrelated rental question. Increasing the default context would reintroduce the measured reload risk without correcting all of these cases.

### Continuous session and the last local correction

[20-turn transcript](evidence/096/pipeline/extended.json) · [Strict review](evidence/096/pipeline/extended-review.json) · [History reconstruction](evidence/096/recall/after-history.py.txt) · [Name cases](evidence/096/recall/final-names.json) · [Reopened memory](evidence/096/recall/retested-recall.json)

A separate 20-turn uninterrupted conversation ran on the 3c33228 package with two hosted CPU slots, real SQLite, real Qwen, no audio and simulated power changes. It included the two synthetic reproduction prompts. The first opener overlapped a desktop check. There were two model starts, at 2,048 and 4,096. All calls completed. Cold was 21.233 s. Median / p95 / maximum across all turns was 34.643 / 43.145 / 45.067 s. The 19 subsequent turns took 34.792 / 45.067 / 45.067 s. Peak Python RSS was 28,252 KiB and peak sampled container usage 7,429,058,560 bytes, including filesystem cache and concurrent work. Thirteen passed, two were partial, five failed. It repeatedly denied knowing a newly supplied schedule and contradicted itself on two temperature readings. The sub-60 result on this workload does not establish speed on battery.

Turn 20 answered the full-name question correctly but needed 34.792 seconds of inference. The anchored English and Spanish formulation now goes through the existing active-profile recall path. The original timing stays in the trace. With the same 19-turn history reconstructed the packaged correction answered 18/18 locally, 0.692 / 2.198 / 2.198 ms. The complete 60-prompt local bank on this package scored 60/60 with no neural calls and 0.778 / 2.663 / 4.420 ms. No new identity, preference or profile data ships with the application.

### Rejected safety experiment

[Full experiment including twelve answers](evidence/096/conversations/safety/README.md)

A six-pair isolated follow-up removed superseded assistant suggestions and reinforced the user's safety constraint in applicable requests. It still asserted that an alternative could not provoke a reaction, suggested food after a request for a non-food option and added products to an activity request. The first Spanish statement used English fallback after a seeded history. This also exposes a limitation of short language changes without punctuation. The variant is excluded. The original safety failure remains a release blocker.

## Delivery and regression

[Final application report](evidence/096/update/c70d145/application.json) · [Dependencies](evidence/096/update/c70d145/dependencies.json) · [Kit receipt](evidence/096/update/c70d145/acceptance.json) · [Windows](evidence/096/update/c70d145/windows.json) · [Linux](evidence/096/update/c70d145/controlled-ui.json) · [Controlled procedure](096_PHYSICAL_PROTOCOL.md)

Source c70d1451fb8079f16a392be9735d75e812278f58 produced the same app SHA-256, tree, projection and bridge on Linux and in both Windows checks. Stock 0.9.5 ZIP SHA-256 was 44d67a87a81d4390614567e491d750c8c5bdf68ab9e02b742dc2b6bf14e54ae6.

| Component | Value |
|---|---|
| Canonical app | 0fc5c5ff3021678cbdce88e6aa75fa6e3ef9c38f |
| Tree | 04e50736ce8e8f5162090be4f882b44d4b0adca2 |
| application.zip SHA-256 | 8508cdd584958aacb754a9272da0f59770ce9f5aa6cf60768ed06b0c8a8abc9e |
| Bytes, compressed / expanded | 24,753,001 / 27,422,814 within 41,943,040 / 104,857,600 |
| Bridge | dd6c19f0b570a2f4346d28dbcd8d3f108e740415, 133,100 bytes |
| Bridge SHA-256 | 92a799a7a5d3f9e0f8163a440fc29efc482fcc916f8fa39710fbdac7ea9387cd |

The application ZIP has 254 files. Local checks included ZIP CRC, Git tree, blob modes, projected contents, dependency version, archive digests and sizes. The full checkout archive is 92,663,561 bytes and is not the update. A controlled dependency-aware bridge separates official verified runtime and model delivery from the small app. The QA kit contains two applications and a launcher. Its outer ZIP must never be used as the in-app payload.

Starting from the **actual released 0.9.5 ZIP**, the unmodified updater saw controlled GitHub responses, confirmed the higher version, acquired archives through the fixture, verified and installed them and reopened the new window. Restore reopened 0.9.5 with the original source. Both profiles, their respective memories, preferences, a model fixture, an extra local file and 50 sprite files were checked. The automated UI fixture isolates the runtime and Windows dependency preparation. Official acquisition and actual inference were separate Windows tests. No public 0.9.6 discovery or physical transaction was performed.

The [first Windows upgrade](evidence/096/update/first-error.txt) failed at the manifest and automatically restored the previous app. The dependency manifest still named 0.9.5. d3fe0f8 corrected the version and added a regression for the actual installer check. The [3c33228 clean dependency run](evidence/096/windows/3c33228/dependencies.json) verified x64 0.15.6 and the pinned model, prepared managed speech in the same setup and reused the model cache. Clean took 84.743 s and reuse 3.656 s. The first [c70d145 job](https://github.com/BitsTested/Mia/actions/runs/51227908107/job/158233810703) passed its upgrade and rollback, then timed out awaiting the official runtime download response after 15 seconds. This was before any model call. No inference time was recorded. The job ran again on identical code to investigate the network failure. No timeout was extended.

### Earlier automation and compatibility checks

[Initial workflows](evidence/096/ci/initial-app.json) · [3c33228 workflows](evidence/096/ci/3c33228.json) · [Test extracts](evidence/096/ci/tests.json) · [Original comparisons](evidence/096/ci/legacy-comparisons.json) · [Artifact identities](evidence/096/ci/artifacts.json)

- The first paired Docker job failed its service readiness check with curl 56 before scoring. The other 11 were cancelled. 31f28d8 fixed startup sequencing. All 12 replacement pairs and all seven review pairs completed. The old [0.8.4 checkout migration test](https://github.com/BitsTested/Mia/actions/runs/51221947259/job/158213894430) still refused the oversized repository download at the 40 MiB limit. This is a distinct outstanding failure. The guard stays intact. An intermediate d3fe0f8 handheld workflow was cancelled. All 11 workflows on 3c33228 succeeded.
- c70d145 local Linux ran 756 Python tests in 13.530 s, 755 passed and the Windows Job Object case skipped. The hosted Windows workflow had 755 passed and one optional microphone dependency skip. The bare Linux CI jobs had 754 passed and two platform/dependency skips. The second OS-specific runs remained green. Browser core passed 11/11. The GPU and optional microphone detection conditions are visible in tests/test_gpu.py and tests/test_physical_095.py. The standalone managed-runtime job in desktop smoke was skipped. The separate dedicated recovery workflow covers actual Windows acquisition. [Desktop screenshots](https://github.com/BitsTested/Mia/actions/runs/51227908179/artifacts/17618018208) and [animation audit](https://github.com/BitsTested/Mia/actions/runs/51227908179/artifacts/17618579198) require GitHub access.
- Each OS proxy completed 100/100 local checks with zero neural calls. Linux maximum was 28.916 ms and Windows 65.475 ms. The older Ollama 0.12.11 automation passed 17/17 mechanical memory and 44/44 language checks in both compact and scoped modes. The 24 matched scoped cases passed mechanical checks. Each legacy handheld profile had ten mechanical passes and three answers for review. One full-prompt turn took 149.321 s. These controls use a different backend or prompt strategy and are excluded from the 0.15.6 latency figures. No configuration is promoted from those checks.

### Exact packaged source on Windows

[Terminal workflow](https://github.com/BitsTested/Mia/actions/runs/51227908107/job/158238205835) · [Dependencies](evidence/096/windows/c70d145/dependencies.json) · [Summary](evidence/096/windows/c70d145/summary.json) · [19 answers](evidence/096/windows/c70d145/native.json) · [Partial allocation report](evidence/096/windows/c70d145/allocation.json)

**Eight of nine application workflows passed. Windows recovery finished red.** The second job ran unchanged after the download failure. It successfully verified clean x64 runtime installation, pinned model acquisition and managed speech in 84.099 s. Verified cache reuse took 5.453 s. The [Windows UI transaction](evidence/096/update/c70d145/windows.json) passed again. The [terminal inventory](evidence/096/ci/c70d145.json) preserves the failure.

Hosted Windows Intel, four logical CPUs, simulated Z2 A identity, actual allocation, power and discovery. No Radeon was available. The stock and candidate timing controls used the same model. The direct HTTP control took 30.962 and 36.930 s. The [0.9.5 app](evidence/096/windows/c70d145/095.json) took 17.569 and 19.917 s. The [0.9.6 app](evidence/096/windows/c70d145/096.json) took 17.668 and 19.701 s. These very similar short-control times show no consistent speedup over 0.9.5.

| Windows app source | Cold s | Resident median / p95 / maximum s | Strict pass / partial / fail |
|---|---:|---:|---:|
| [d3fe0f8](evidence/096/windows/d3fe0f8/summary.json) | 8.422 | 9.540 / 19.058 / 19.058 | 7 / 6 / 6 |
| [3c33228](evidence/096/windows/3c33228/summary.json) | 4.965 | 5.902 / 13.994 / 13.994 | 7 / 6 / 6 |
| [c70d145](evidence/096/windows/c70d145/summary.json) | 10.383 | 10.521 / 20.717 / 20.717 | 7 / 6 / 6 |

These are three different hosted machines. They cannot rank the versions. In the last run all 19 consecutive turns completed on CPU, four threads, batch 512, 4,096 context, runner generation 5, 3,497,206,784 bytes, zero bytes attributed to GPU. Median across 19 was 10.486 s. Max and p95 were 20.717 s. Compared with December 18 the answers changed on 13 and 15. Both still failed. It suggested a plastic spoon despite the lack of spoons and claimed a minimal thermal difference without enough data. All other answers retained their earlier grades. CPU placement was verified on all three built-in control requests. The hybrid and full arms were blocked. GPU activity was unobservable.

**Failure at the last step.** The supplemental four-thread one-token allocation probe completed in 2.167 / 0.350 s. During the next eight-thread trial the two-second status query in cpu_profiles.py after generation timed out. This occurred roughly 82 s after the previous profile finished. The old probe lost the eight-thread outcome before writing. Its generation status and exact request duration are unknown. The remaining controls never ran on this attempt. The earlier 3c33228 results show 79.220 / 66.640 s for that eight-thread trial. Those times belong to that earlier machine. No ordinary Windows candidate reply reached 60 s.

The [QA repair](https://github.com/BitsTested/Mia/commit/c9ee78ea1ac068dee9620e0a7f94d35b0a2f8047) now runs the oversubscribed allocation arm last, preserves the measured result on a failing status read, labels the placement unknown and rethrows the failure. It leaves model and status timeouts intact. [Three focused tests](evidence/096/ci/qa-probe-tests.txt) exercised ordinary order, control-only mode and status loss with successful and failed generation. [A real Linux control](evidence/096/ci/qa-probe-control.json) completed in 18.010 / 13.801 s under a two-CPU quota requesting four threads, 0/37 GPU layers. This one-token timing is a probe of contention. No eight-thread result was extrapolated or retried. The repaired evidence handling has not been exercised by another hosted Windows stress job. The app ZIP excludes the QA scripts and remains unchanged. [Cognitive regression after the QA repair](https://github.com/BitsTested/Mia/actions/runs/51232253381) also passed.

Forty-five smaller artifact ZIPs passed independent digest, size and ZIP checks. The Linux build, separate desktop workflow and both Windows jobs agree on the canonical app digest. The outer 49.6 MB controlled kit hash in the procedure comes from GitHub metadata. Local attachment transfer was limited to 32 MiB and the direct artifact redirect was unavailable, so the outer Windows ZIP was not independently re-downloaded here. Its inner app, bridge and official baseline were verified in the jobs and in a local reconstruction.

## Recommendation

Keep this checkpoint for independent engineering review. Do not publish. The [first unfinished objective](096_RECOVERY_ROADMAP.md) is reliable handling of a newly supplied safety constraint. Generalized prompt changes alone failed that check. Additional remote correction and physical evidence both remain necessary. Use the [controlled procedure](096_PHYSICAL_PROTOCOL.md) only after authorization. Specifically measure actual free and reserved memory, sustained GPU placement and activity, complete conversational latency, recognition and audible output, presentation under load, sleep/resume, offline restart and actual rollback on 15 W battery and AC.
