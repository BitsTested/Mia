# MIA 0.9.5 · Performance recovery validation

**Decision on December 16, 2026 — hold for engineering review.** The controlled updater works. Neither the base Ally deadline nor Radeon execution is verified. Some real replies still fail review. Keep 0.9.4 on the public channel, with its failed physical acceptance recorded. Do not merge, publish, activate delivery or ask for a physical installation.

[Mandate](095_PERFORMANCE_RECOVERY_MANDATE.md) · [Recovery and conditional physical check](095_RECOVERY_ROADMAP.md) · [Complete candidate replies and stage timings](095_CONVERSATION_RESULTS.md) · [Distributions](evidence/095/measurements.json) · [Handoff](095_WORKER_TO_MANAGER_HANDOFF.md)

## 1. What failed

The [owner record](evidence/094/ally/physical-diagnostic-summary-2026-12-16.json) concerns **0.9.4 only**. Both neural attempts timed out, at 180.086 and 183.174 seconds. The one local reply does not measure model speed. There was one neural attempt per failed turn, no speech repair and a first sample of 1,857 uncached input tokens. Neither private prompt nor route was captured. The older 0.9.3 record spent 117.504 of 123.554 seconds evaluating its prompt. Together, the evidence points to large input work as a major risk. It cannot identify either private question or prove paging, driver failure or thermal throttling.

The base machine reported 9.70 GiB OS-visible and 1.17 GiB available on external power with a 3.82 GiB model allocation. Installed shared memory is 16 GB. Using installed capacity for an allocation decision would be unsafe. MIA's managed launch suppressed Vulkan discovery and selected CPU. A report showing no Radeon under that configuration leaves driver support unknown. No driver, operating system power or firmware setting changed.

The greeting failure is independently reproducible. In the three published checkpoints, “How are you?” returned learning objectives with zero inference calls. The change in `mia_cognition.py` keeps curiosity requests separate and sends whole wellbeing greetings to one real model call. No greeting reply is stored in the route. Previous owner logs do not contain the text of the local reply.

## 2. Matched Linux CPU examination

AMD EPYC 9V74 virtual host, 8 GiB group limit, three visible logical CPUs, two CPU-equivalents of quota. Isolated local listener, Ollama 0.15.6, `qwen3:4b-instruct-2507-q4_K_M`, manifest SHA-256 `0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0`. The log showed the Ice Lake CPU library name, two worker threads and 0/37 layers. The model inventory showed zero GPU bytes. No physical GPU device was available. A four-thread raw pilot on this quota was manually stopped around 70 seconds. It has no completed response and is excluded from matched measurements.

Temperature 0.2, seed 42, unchanged 256 output allowance, batch 512 and context 8192 except where marked. Controlled settings isolate the deployed **application source** with the same engine across releases. These are not reconstructions of every historical runtime. The isolated comparison used a typed English towel question cold and a reviewed Spanish mirror question warm with empty chat history. Cold means model unloaded. OS page cache was uncontrolled. The older failed attempts still had a resident runner for the second turn. Each cell is one observation, never a stable throughput estimate. The [full records](095_CONVERSATION_RESULTS.md) show runner load, first text, prompt work, decoding and actual answers.

| Application or direct path | English s | Spanish s | Input tokens EN / ES | Uncached EN / ES |
|---|---:|---:|---:|---:|
| [0.9.0](evidence/095/linux/090.json) | 180.141 failed | 129.298 | 1732 / 1758 | 1732 / 848 |
| [0.9.3](evidence/095/linux/093.json) | 180.175 failed | 117.151 | 1815 / 1823 | 1815 / 830 |
| [0.9.4](evidence/095/linux/094.json) | 27.787 | 28.568 | 159 / 232 | 159 / 97 |
| [Same 0.9.4 payload directly over HTTP](evidence/095/linux/094-replay.json) | 37.934 | 24.922 | 159 / 232 | 159 / 97 |
| [0.9.5 matched at 86fd5a7](evidence/095/linux/095-matched.json) | 23.104 | 24.287 | 98 / 137 | 98 / 63 |
| [0.9.5 at 2048/256](evidence/095/linux/095-small.json) | 20.651 | 23.513 | 98 / 137 | 98 / 63 |
| [Exact cfdbfed at 2048/512](evidence/095/linux/095-2048-b512.json) | 21.967 | 26.218 | 98 / 137 | 98 / 63 |

The 0.9.5 request content hashes and answers match across those three rows. Relative to 0.9.4 the matched pair removed 61 and 95 prompt tokens. Warm prefill fell from 8.381 to 5.491 seconds and generation from 19.945 to 18.480 seconds. The English change includes a shorter, still responsive explanation. The original English 0.9.0 and 0.9.3 failures have runner input counts but no final prompt or decode counters. Both had a three-minute HTTP 500 in the local server log. The data show an older high-input path and much better results on a particular class of 0.9.4 questions. They do not imply every 0.9.4 question used a short path.

**Direct engine control.** Without MIA, the [raw endpoint](evidence/095/linux/http-raw.json) exhausted all 256 tokens on the greeting, towel and mirror at 44.230, 36.665 and 34.264 seconds. Reject untemplated continuation for chat. [Native chat](evidence/095/linux/http-chat.json) took 6.388, 31.342 and 35.274 seconds. It completed two replies and ran out of budget on the third. The greeting loaded the model before the other two direct requests. The exact-payload replay above controls for this difference. It reproduced the 0.9.4 text at identical content hashes, with cold load varying from 2.973 to about 10.77 seconds. There is no evidence here for a fixed per-turn application surcharge. Decoding alone can exceed the target even with minimal input.

## 3. Conversation, memory and risks

The [populated profile](evidence/095/linux/095-conversation.json) and [independent challenge](evidence/095/linux/095-challenge.json) ran at `cdc440a`. The only later source difference is Windows job teardown. Each started with new synthetic profile data and a cold model, then retained actual dialogue. English, Spanish, topic changes, corrections, unprovided facts and confirmed transcripts were mixed. Each request made one neural call at 4096/512. The two cold times were 13.196 and 24.766 seconds.

| Warm Linux measure | n | Median | Nearest-rank p95 | Maximum |
|---|---:|---:|---:|---:|
| Submitted text to completed response, s | 13 | 15.003 | 41.997 | 41.997 |
| First HTTP text, s | 13 | 4.096 | 33.141 | 33.141 |
| Remaining prompt tokens per prefill second | 13 | 11.52 | 15.69 | 15.69 |
| Decoded tokens per second | 13 | 6.49 | 8.28 | 8.28 |

Six of 13 warm replies landed in the 5–15 second range. All 13 finished under 60 seconds, with zero timeouts in this sample. Small n makes p95 equal to the maximum. The median exceeds 15 seconds. A cache observation uses the runner's used and remaining counts. A matching prompt string is insufficient. Prompt count divided by time can include cached tokens. No old deterministic answer, speech playback simulation or failed alternative contributes to these candidate times.

- Both greetings are relevant. The model recovered the shorter deadline and desk constraint, switched into Spanish without losing the relaxation topic, returned to English, and declined to invent a neighbor or station. The denial of having been told a station should be scoped to available context. It cannot establish the absence of a statement in every past conversation.
- The condensation explanation identifies the correct mechanism. Dry air makes condensate less likely. The answer needlessly repeats itself and treats filtration as evidence of dryness. The answer about an unseen picture declines to identify a place, but generalizes too far about location data.
- **Accuracy failures remain.** Two hours of sun cannot justify a confident promise of thriving chamomile. The watering advice needs drainage, heat and moisture conditions. The bread answer omits starch retrogradation, favors refrigeration over freezing for softness and contradicts itself on three days versus 48 hours. Keeping the right subject is insufficient for acceptance.
- A populated-profile [request capture before](evidence/095/linux/payload-094.json) and [after](evidence/095/linux/payload-095.json) reduced the balcony request from 9,599 to 611 serialized bytes. This comparison uses placeholder answers only to inspect HTTP requests. It contributes zero timings. The check-in omits unrelated SQLite and device queries. Scope selection happens on a copy and keeps verified evidence, explicit saves, device questions, structured tasks and older relevant matches on guarded paths.
- [Two synthetic profiles](evidence/095/linux/recall.json) passed all 12 checks including four saves and eight lookups after closing and reopening desktop sessions. Median lookup 0.817 ms, p95 and maximum 35.604 ms, zero neural calls. Names, birthday, dated entries, missing birthday, isolation and a US holiday were checked. [Probe source](evidence/095/linux/identity_probe.py.txt). A [separate conflict check](evidence/095/linux/forced-session.json) on 0.15.6 correctly favored the operator over unverified prior replies in both languages. English “amber” took 15.268 seconds and Spanish “amarillo” took 8.623 seconds. This targeted result does not supersede a failed historical suite.

### Rejected or superseded trials

| Earlier version | Warm observations | Why it did not qualify |
|---|---|---|
| [1c4cab5](evidence/095/iterations/1c4-dialogue.json) | 8, median 31.793 s, max 40.086 s | Weak antecedent and language handling with serialized history |
| [86fd5a7](evidence/095/iterations/86f-dialogue.json) | 8, median 25.158 s, max 80.186 s | Unbounded subject carryover, 514 remaining prompt tokens on the long follow-up |
| [54d6b8f](evidence/095/iterations/54d-dialogue.json) | 8, median 13.405 s, max 28.608 s | Wrong language after Spanish, repeated on an [independent station question](evidence/095/iterations/54d-challenge.json) |
| [Isolated consistency instruction](evidence/095/iterations/consistency-check.json) | Same nine synthetic questions | Chinese character within an English sentence and the disputed growing and bread advice persisted. Discarded. |

The language correction reinforces the current language at a switch while keeping prior messages in their original roles. The remaining errors call for evaluation on unseen corrections and everyday causal questions. Avoid embedding answers, extending the timeout or silently trying a second generation.

## 4. Resource policy and desktop behavior

The automatic launch path requires Windows, the base RC73YA identity, eight logical processors, the managed 0.15.6 runtime and pinned model. It requests process-local Vulkan discovery before model loading. MIA checks ownership, inventory, power, device evidence and current available RAM before choosing each request. It can recover an unavailable first launch with a single CPU startup only on a free port before any chat was sent. It never takes over an outside service. Unknown placement and startup failures stay explicit in the report.

| Situation | Request if eligible |
|---|---|
| External power, at least 8 GiB available | 37 layers, two CPU threads |
| External power, at least 6 GiB available below full threshold | 16 layers, four CPU threads |
| Battery, at least 35% and 7 GiB available | 16 layers, four CPU threads |
| Same verified placement, power and generation | 4 GiB external or 5 GiB battery for reuse. A resize requires the fresh allocation budget. |
| Inadequate headroom, missing discovery or unverified placement | CPU, four threads on a verified engine. Do not send private chat to an unverified listener. |

A fitting request can use 2048 on a low-memory cold start or with an existing small runner, otherwise 4096 where it fits. Reserve the whole output allowance, per-role overhead and a conservative byte bound. Retain 8192 for large or unknown requests. No credit is given for a model still in memory. In a controlled comparison MIA unloads only a single verified owned model and resamples before the next arm. A real GPU comparison requires discovery, Vulkan weights, a matching allocation, positive GPU bytes, the requested layer count and the correct current generation. A requested device, simulated admission, OS GPU name or positive shared allocation alone cannot pass.

Measured allocation fell from 4,105,380,864 bytes at 8192 to 3,497,206,784 at 4096 and 3,193,119,744 at 2048. The last reduction saves **870 MiB** relative to 8192. At 8192, halving batch from 512 to 256 saved 41.5 MiB on the Windows proxy. The measurements do not warrant a batch change. The existing adaptive retention policy offers one minute below 3 GiB, 20 minutes with verified ownership on external power at 6 GiB or above and five otherwise. Requesting keep-alive does not prove residency.

[Linux desktop under memory pressure](evidence/095/linux/desktop-8k-pressure.json) refused both 8192 requests before generation. The [server reason](evidence/095/linux/pressure-reason.json) was 3.8 GiB required with 3.7 GiB available. Both errors count. In the [2048 examination](evidence/095/linux/desktop-2k.json) changing the context allowed the native Tk window to finish both turns. This is a separate trial under changing host pressure. No speed ratio can be calculated from a refused allocation.

| Native Linux Tk, Xvfb | Cold Spanish greeting | Warm wind and leaf question |
|---|---:|---:|
| First HTTP text | 15.324 s | 14.284 s |
| Model request complete | 20.877 s | 27.245 s |
| First visible text | 15.347 s | 30.002 s |
| Real Claude synthesis and mouth cue preparation | Disabled | 2.734 s |
| PCM ready from typed input | — | 30.001 s |
| Window complete | 20.910 s | 50.510 s including a 20.493 s simulated playback clock |

The leaf reply is relevant but only partially explains the varying force. All four approved walks crossed their seams in order during inference. The UI polling interval had p95 27.073 ms during inference and 21.891 ms during playback. Some walk intervals were over 20 ms late. There were 48 observed mouth poses. This does not measure physical display smoothness, ASR, Venezuelan accent, speaker onset or device audio synchronization. No animation, voice, model, user database or system configuration was edited.

## 5. Final Windows examination

[Windows job 153495152762](https://github.com/BitsTested/Mia/actions/runs/49818774962/job/153495152762) completed successfully on `cfdbfedbd9b5b95c27ff8996d631d9b0b30e71ba`. Windows x64, Python 3.12, AMD64 Family 25 Model 1, four visible logical processors and 17,174,360,064 OS-visible bytes. Only the selection policy received a simulated Z2 A identity and eight logical CPUs. Power, free RAM, discovery, processes, CPU inference and model allocation are real hosted measurements. This is a virtual runner with substantially more headroom than the physical failure record.

[Runtime artifact](https://github.com/BitsTested/Mia/actions/runs/49818774962/artifacts/17010503961) · [Managed session and placement](evidence/095/windows/native.json) · [Verified dependencies](evidence/095/windows/dependencies.json)

- Python **625/625** in 169.933 seconds including immediate Windows worker exit, browser core **11/11**, native desktop and controlled update passed. Separate official clean dependency preparation took 119.253 seconds, verifying x64 Ollama 0.15.6, isolated original model and managed speech. Verified cache reuse took 5.262 seconds. The real installation, inference and cleanup step exited successfully, including release of the previously locked runtime DLL.
- The process requested Vulkan. Zero devices appeared before filtering. The actual model used four threads, batch 512, enabled flash attention, context 4096, **CPU, 0/37 GPU layers, 0 GPU bytes**. All nine responses had the same runner generation 11. Available memory was 14,122,262,528 bytes before model work and the lowest post-turn snapshot was 10,725,138,432 bytes. These are snapshots. No utilization, thermal or paging inference is warranted.
- The placement control completed three short synthetic CPU probes, 6.213, 2.186 and 1.905 seconds. Both the 16-layer and 37-layer arms **blocked before generation** for lack of discovered Radeon. Their latency and speedup are unknown. The request and negative placement tests exercise safeguards only. Neither software Vulkan nor a fake accelerated result is used here.
- [Allocation probes](evidence/095/windows/allocation.json) used a one-token response. Cold/warm seconds were 1.530/0.295 for four threads, 67.087/49.642 for eight requested on four visible CPUs and 2.076/0.412 for automatic. They expose the cost of oversubscription on this host. They do not rank four physical cores against eight SMT threads on the Ally. Keep four as the CPU control.

### Direct and matched CPU requests

Same runner environment, four CPU threads, batch 512, context 8192, 256 token ceiling, same pinned model, one cold English and one warm Spanish question per arm. Each pair starts unloaded. The Spanish direct answer ran out of tokens. All application pairs returned complete text. The 0.9.5 towel explanation correctly identifies humid air removal. The mirror answer describes condensation at the dew point with some awkward wording. It is useful in Spanish. The extra load, prompt and output timings appear in the [answer ledger](095_CONVERSATION_RESULTS.md).

| Arm | Towel s | Mirror s | Input EN / ES | Output EN / ES |
|---|---:|---:|---:|---:|
| [Native chat](evidence/095/windows/chat.json) | 24.530 | 26.870 length | 18 / 25 | 223 / 256 |
| [Released 0.9.4](evidence/095/windows/094.json) | 21.576 | 23.114 | 159 / 232 | 104 / 165 |
| [Candidate 0.9.5](evidence/095/windows/095.json) | 12.334 | 15.514 | 98 / 137 | 50 / 117 |

The candidate was 9.242 and 7.600 seconds faster on those inputs. Generated length changed as well as prefill. The comparison does not isolate a GPU gain or predict the user’s typical speed.

### Managed conversation with saved records and history

Cold greeting, 7.999 seconds, “I'm doing well, thanks for asking! 😊 How about you?” Warm Spanish greeting, 7.139 seconds, “¡Hola! Estoy bien, gracias por preguntar. ¿Y tú cómo estás? 😊” All responses used real inference. Five of eight warm replies landed in the 5–15 second range. Eight warm turns had a median of **11.032 seconds**, p95 and maximum **29.867 seconds**, zero timeouts and zero turns at or above 60 seconds. First HTTP text median 5.457 seconds, p95 and maximum 25.065 seconds. Median observed remaining prompt rate 15.21 tokens/s and generation rate 10.31 tokens/s. The slowest turn used 24.417 seconds for 361 remaining prompt tokens versus 4.141 seconds decoding. Long prompt evaluation remains the main risk for this sequence.

English and Spanish matched the requested languages. The crossed-language photo answer declined unsupported identification. The last reply avoided inventing a neighbor’s name but inappropriately offered to guess. The planting assumption and bread advice still failed, including unsuitable damp storage. These are genuine accuracy blockers. The small hosted sample met the text completion deadline. Microphone capture, audio output and physical responsiveness are separate.

### Regression and unresolved evidence

- Linux virtual display, exact code. Python discovery ran 625 tests in 10.746 seconds, 624 passed with the Windows job-object case skipped. The self-test entry point reached the same suite in 10.430 seconds. Count it once. Browser cognitive core passed 11/11. [Native desktop smoke log](evidence/095/linux/native-smoke.txt) covers reviewed speech and synthetic preparation, cancellation, stale progress, drafts, native scaling, five exercises, all walk timers, update and rollback. This display does not emulate the physical handheld input devices.
- [Cognitive](https://github.com/BitsTested/Mia/actions/runs/49818774957) and [desktop](https://github.com/BitsTested/Mia/actions/runs/49818774988) passed on the final source. The [handheld workflow](https://github.com/BitsTested/Mia/actions/runs/49818774967) completed both OS proxies and five legacy four-CPU arms. Each arm has 10 mechanical passes plus three responses marked for review. Each has at least one slow turn. Maxima span 64.783 to 129.957 seconds. Those experiments use Ollama **0.12.11** and older paths. Keep [their times](evidence/095/legacy-handheld.json) separate from managed 0.15.6. No legacy preset is promoted.
- [Earlier Windows](https://github.com/BitsTested/Mia/actions/runs/49813182991) and [repeat](https://github.com/BitsTested/Mia/actions/runs/49816306615) produced real replies, then failed teardown on a locked `ggml-base.dll`. The first correction waited on a job count. [A stricter regression](https://github.com/BitsTested/Mia/actions/runs/49817499941) still observed a running child immediately after return. It failed desktop, memory and handheld Windows jobs on that intermediate revision too. Final code acquires wait-only process handles for the private job before closing it and waits up to two seconds in total. It never targets an external service by process name.
- [Legacy conflict test](https://github.com/BitsTested/Mia/actions/runs/49817499823) rejected one English answer for stream text before prefill on the older runtime. Scoped result 43/44. The rejection safeguard stays. The [speech fixture](https://github.com/BitsTested/Mia/actions/runs/49816306187) passed only 5/7 required and 0/4 exploratory cases. [Actual transcripts](evidence/095/synthetic-asr.json) show missed noisy Spanish and a short greeting. A clean English number also changed from “three” to “free” despite a keyword pass. Keep transcription review. No owner microphone or acoustic acceptance was measured. [Voice preparation](https://github.com/BitsTested/Mia/actions/runs/49813182499) is separate evidence.
- [Historical migration](https://github.com/BitsTested/Mia/actions/runs/49813182345) failed on the full engineering archive exceeding the old limit. Keep the limit intact and use the verified projection for the actual 0.9.4 path. An [earlier proxy socket test](https://github.com/BitsTested/Mia/actions/runs/49813182487) missed its one-second listener condition. The latest OS proxy passed. [Branch CI inventory](evidence/095/ci.json) records exact revisions and dispositions at handoff. No workflow conclusion alone passes a semantic or physical gate.

All four workflows on the packaged source reached success. Separately the [older matched evaluation](https://github.com/BitsTested/Mia/actions/runs/49816306227/job/153486398027) on Ollama 0.12.11 reached 12/12 mechanical checks per arm but had wall medians of 98.704 and 64.002 seconds. Ten answers per arm required human review. The [last legacy comparison](https://github.com/BitsTested/Mia/actions/runs/49817499846/job/153490612832) on `cdc440a` also finished. Its baseline and scoped medians were 113.0965 and 75.705 seconds. Both achieved 12/12 mechanical checks with 10 answers per arm still requiring human review. Only 4 and 3 cases respectively finished under 15 seconds. Keep these older engine results separate from the managed 0.15.6 tables.

## 6. Package and update verification

[Source](https://github.com/BitsTested/Mia/commit/cfdbfedbd9b5b95c27ff8996d631d9b0b30e71ba) · [Linux verification](evidence/095/linux/package.json) · [Windows verification](evidence/095/windows/package.json) · [Windows artifact audit](evidence/095/windows/kit-audit.json)

| Component | Git identity | Bytes | SHA-256 |
|---|---|---:|---|
| Actual 0.9.4 input | `3420b71195d8641e48f2614b73b7011b9e91acf1` | 24,723,319 | `d84ddba7936f99c000216606b626513d7228062f5d3ee831de4da1435ded3310` |
| Canonical 0.9.5 application | `a8a6f323125044475c098dc3c5d5b174275bc359` | 24,730,396 | `ddc99db6b4c4a5333d2e516be416b7a8ff0a40bae5e78447e4664c7df8bc94bd` |
| Compatibility bridge | `2db5572f732d9e1520f5f6c008dd561ff53c5f8c` | 129,272 | `3a5fd8208f5ddd122b7e1d62470aa3e8d0a398e4d7dc1ea7d07ef2290be96ce4` |

An [entry-by-entry comparison](evidence/095/windows/package-changes.json) of the two received application archives found the same 254 paths. Exactly 242 files are byte-identical. Only nine program files, two version records and the validation window title changed. All non-version dependency requirements match, including the exact model.

The projected application tree `f0c65ec717f82bea7e7303d171b7f214b54ad22d` has 254 files and expands to 27,344,541 bytes. All Git blobs and modes were verified. Limits remain 41,943,040 downloaded and 104,857,600 expanded. Ordinary Windows Git export produced 155 differences. Only the canonical archive qualifies. The original research repository archive exceeds the old download bound and must stay out of that path. Projection and bridge identities were generated locally. No release refs were created.

Both [Linux](evidence/095/linux/update.json) and [Windows](evidence/095/windows/update.json) exercised the stock 0.9.4 button, discovery, confirmation, acquisition inside the test harness, real preflight imports, new 0.9.5 window, restore, reopened 0.9.4 and original source verification. Two synthetic profiles, preferences, approved sprite bytes, a model fixture and a local file survived. Release discovery and archive transport were controlled. This exercise did not install on the owner's device, contact a published 0.9.5 release or prove physical restart. Runtime and speech dependencies are managed separately from the application under the existing verified installer.

The [Windows review kit](https://github.com/BitsTested/Mia/actions/runs/49818774962/artifacts/17011130554) was downloaded again from Actions. Its outer SHA-256 `f654b4b712d886af5f109e76ef9565e91f70c08d15613fa068c22b2f6ee73c6f` matches GitHub. All three inner archives exactly match the Linux copies, including the baseline. Text helper differences were limited to line endings. The [Windows update report](https://github.com/BitsTested/Mia/actions/runs/49818774962/artifacts/17008549906) is also preserved in this branch. GitHub requires sign-in and retains these artifacts temporarily. The outer review ZIP is not a release asset. Keep it isolated pending independent review.

## 7. Reproduction

Use the immutable source revisions from each report. Never rebuild an application against a later documentation commit and assume its identity is unchanged. The following commands are for engineering on disposable profiles. They do not describe any required owner setup.

```sh
python -m unittest discover -s tests
python mia_cognition.py --self-test
node tests/core.test.js
python evaluate_desktop.py
python tools/build_application_archive.py cfdbfedbd9b5b95c27ff8996d631d9b0b30e71ba review-application
python qa/1ef6/build_legacy_delivery.py review-application review-application
python qa/release_acceptance/controlled_update.py --upgrade-094 --make-kit review-application review-kit
python qa/release_acceptance/controlled_update.py --kit review-kit --work review-scratch --automate
```

- [Windows workflow](../../.github/workflows/095-recovery.yml) and [managed examination](../../qa/095/windows.py) coordinate disposable dependency acquisition, same-host comparisons, model unload and real observations. Runner logs are never committed wholesale.
- [Direct and application harness](../../qa/095/compare.py) requires a dedicated test-only, initially empty 0.15.6 listener with the exact digest. Never aim it at an owner service. For Linux use the selected mode, output path, `--checkpoint` with the full source SHA, `--source` with its extracted application directory, `--isolated-port`, `--log` with that listener's debug log and `--threads 2`. Use `raw`, `chat`, `replay` and `app` with 8192/512. Use `--short` to omit greetings in the matched candidate pair. For `continuity` set `--ctx 4096` and run the second bank with `--held-out`. Each measurement includes the application’s real model dispatch or the designated direct endpoint.
- [Populated request capture](../../qa/095/inspect_routes.py) accepts an extracted directory and JSON output path. It avoids inference. The synthetic recall probe takes the same two arguments. [Native window harness](../../qa/094/native_latency.py) used a software display with `--walk-during-reply`. Override only the model constructor's default 8192 with `context_size=2048` in a disposable copy for the smaller comparison.
- The gate remains open for real Radeon selection and placement, matched CPU/16/37 comparisons where eligible, actual battery and external power latency, extended context and semantic robustness, audio and keyboard behavior and a controlled offline update/rollback on the target. No lower-bound promise follows from these hosted results.
