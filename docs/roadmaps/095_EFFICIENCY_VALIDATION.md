# MIA 0.9.5 · Efficiency and stability review · 17 December 2026

**Decision. Retain the changes for engineering review. Hold public delivery.** The final package completed the ordinary Linux CPU sample within a minute on every turn. Only 15 of 30 replies fully passed a separate reading for accuracy and relevance. The longer evidence path can still exceed a minute. No physical 0.9.5 measurements exist for the base Ally in this submission.

[Management handoff](095_EFFICIENCY_WORKER_TO_MANAGER_HANDOFF.md) · [Every ordinary reply](095_EFFICIENCY_RESULTS.md) · [Machine-readable summary](evidence/095-efficiency/summary.json) · [Synthetic fixtures and diagnostics](evidence/095-efficiency) · [Prior report](095_FOLLOWUP_VALIDATION.md) · [Director mandate](095_PERFORMANCE_RECOVERY_MANDATE.md)

## What changed

| Source | Change and boundary |
|---|---|
| [432426c](https://github.com/BitsTested/Mia/commit/432426ccbbebcc95927f17c177a195e933cd2830) | Use an HTTP-only opener for three fixed, numeric-loopback status endpoints. Avoid constructing a second unused HTTPS-capable opener for interruptible chat. No shared status cache, redirects, proxy, relaxed byte cap or stale ownership check. No changes to remote downloads or TLS verification. |
| [8f8df4c](https://github.com/BitsTested/Mia/commit/8f8df4c50d41e9317856f4f00f9e9f0840437e71) | Reuse the native chat prefix for ordinary corrections. Keep user testimony across topic changes and language switches. Exclude superseded assistant suggestions for explicit closed lists. Prefer concise answers with room to expand when needed. The output token budget stays intact. |
| [e3b76f3](https://github.com/BitsTested/Mia/commit/e3b76f33ba2878448a2c2aee05513d8097c2443d) | Recognize complete social check-ins and route questions addressed to MIA without attaching irrelevant device and profile data. Preserve actual message text and user evidence. Add stack diagnostics on the existing desktop-worker timeout. |
| [4dcce57](https://github.com/BitsTested/Mia/commit/4dcce571ae508c9ecae470feed5c1192f85b580e) | Apply the same topic boundary to a previous addressed question. Distinguish contractions from quotes. Recognize limited-time requests. For a further missing resource after a closed correction, keep only the immediately preceding proposal as an unverified assistant reply, with the user's constraints. |

The source is on `mia/095-performance-recovery`. The changes leave the pinned Qwen weights and quantization, authorization checks, private memory schema, approved art, playback speeds, input and installer intact. No second generation, scripted conversational reply, model swap, speculative playback, system power change or relaxation of a timeout was introduced.

## Hosted CPU measurements

The previous application is [1770117](https://github.com/BitsTested/Mia/commit/177011709e95f71aef0cbd293f74c00b72cb920e). Tests used synthetic names, preferences, profiles, deadlines and questions. The same questions were used across builds for paired measurements, never repeated within a session. All 30 final ordinary questions were unique. Only the last eight were reserved until the final code was frozen. Each used exactly one neural call. None was an instant saved fact or replayed answer.

Linux used an AMD EPYC 9V74 host with a two-CPU quota, 8 GiB cgroup, two inference threads, context 4096, batch 512, seed 42 and temperature 0.2. Ollama 0.15.6 ran `qwen3:4b-instruct-2507-q4_K_M`, manifest `0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0`. The runner reported 0/37 GPU layers, 3,497,206,784 model bytes and zero GPU bytes. Model allocation is separate from whole-process or system memory. The hosting service can vary in load. Use the prefill counts alongside time to identify reduced work. There is no on-device speed claim.

Cold begins with the runner unloaded. Warm requires a resident model. Seconds span submission through complete text. The end-to-end speech case is separate below. P95 uses nearest rank. Small samples warrant reporting each maximum. New input is the sum of the actual remaining tokens in runner cache events, including the cold request. Generated totals include the complete output. A matching prefix alone never counts as a cache hit.

| Linux application / question bank | Cold s | Warm n | Warm median s | p95 s | Max s | New input | Generated | Full / partial / failed |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| [1770117 · direct address](evidence/095-efficiency/linux/address-before.json) | 169.976 | 2 | 79.214 | 122.220 | 122.220 | 2,898 | 197 | 0 / 3 / 0 |
| [4dcce57 · direct address](evidence/095-efficiency/linux/address-verified.json) | 16.762 | 2 | 12.740 | 13.913 | 13.913 | 260 | 119 | 1 / 2 / 0 |
| [1770117 · mixed](evidence/095-efficiency/linux/before.json) | 22.624 | 9 | 23.874 | 47.198 | 47.198 | 2,103 | 677 | 5 / 4 / 1 |
| [4dcce57 · mixed](evidence/095-efficiency/linux/bank-verified.json) | 12.577 | 9 | 13.360 | 21.547 | 21.547 | 1,127 | 456 | 6 / 2 / 2 |
| [e3b76f3 · new conditions](evidence/095-efficiency/intermediate/unseen.json) | 15.291 | 8 | 12.732 | 33.387 | 33.387 | 975 | 462 | 3 / 2 / 4 |
| [4dcce57 · new conditions](evidence/095-efficiency/linux/unseen-verified.json) | 13.671 | 8 | 11.454 | 17.831 | 17.831 | 808 | 465 | 3 / 2 / 4 |
| [4dcce57 · reserved](evidence/095-efficiency/linux/fresh-verified.json) | 15.523 | 7 | 14.624 | 16.863 | 16.863 | 818 | 335 | 5 / 3 / 0 |
| Final four sessions | 12.577–16.762 | 26 | **12.843** | **18.159** | **21.547** | 3,013 | 1,375 | **15 / 9 / 6** |

All 26 warm requests completed within 30 seconds, 18 within 15 and four within 10. First HTTP content had median 7.423 s, p95 12.605 s and maximum 13.473 s. The model still needed 205.580 s of prefill and 168.251 s of decoding across all 30 turns, 14.66 new input and 8.17 generated tokens/s. This measures CPU execution under hosted conditions. No physical GPU test or 5–10 s guarantee follows from it.

### Why the waits changed

- “Hey Mia, what's up?” previously included the profile and device context and needed 1,756 new tokens. The packaged build used 68. Cold first text went from 160.207 to 13.957 s and complete text from 169.976 to 16.762 s. The next Spanish question fell from 904 to 76 new tokens and from 122.220 to 13.913 s. The final English follow-up fell from 36.208 to 11.566 s. Some preparation for desktop verification overlapped the earlier third turn. Across the three, total prefill time went from 281.510 to 17.173 s.
- In the ten-turn exchange, prefill fell from 150.973 to 76.502 s, decode from 92.234 to 56.658 s, with 46.4% less new input and a 44.0% lower warm median. Weighted rates changed from 13.93 to 14.73 new tokens/s and 7.34 to 8.05 generated tokens/s. Shorter outputs contributed to the difference. The first correction reused 113 tokens versus 49 previously and only needed 26 more versus 140. **Answer quality was mixed.** The detailed comparison has one more pass and one more failure. The final low-light and unattended-watering advice should not be relied upon.
- A new Spanish conditional retrieved earlier talk about a pencil, a relative and a tree because the previous question had started with “Mia”. Recognizing the subject reduced new input from 297 to 67 tokens and time from 33.387 to 12.671 s. The answer still assumed continuing heat transfer at equal temperature. Pine needles and the direction of heat flow were also wrong. Prompt efficiency alone did not fix those errors.
- Acknowledging a further missing tool added input on two turns. Reintroducing only the latest proposed method prevented a new knife from being invented. The game example still suggested drawing on plain paper without a pencil. The held-out exchange handled an unknown personal detail and a wind change, but gave vague advice about drawing without paper. The five small [correction trials and rejections](095_EFFICIENCY_RESULTS.md#missing-resource-experiments--last-turn-api-only) are outside the final distributions.
- The [31-question input audit](evidence/095-efficiency/linux/survey-final.json) used a transport fixture. From [8f8df4c](evidence/095-efficiency/linux/survey-initial.json) to the final build, prompts estimated over 1,000 tokens fell from 18 to eight. The remaining cases include device, identity, memory and calendar questions. Dinner suggestions including “tonight” or “hoy” can still take the large route. These are size estimates. No latency was measured by this audit.

### Implications for the base Z2 A

Replayed the two builds' synthetic exchanges through the real allocation policy with simulated Windows host, memory, discovery and power observations. The [old](evidence/095-efficiency/linux/policy-previous.json) and [new](evidence/095-efficiency/linux/policy-final.json) reports include the full answer budget. At a cold 5 GiB free on battery, all three new requests fit the 2,048 context choice. Previously the first two selected 8,192, followed by 2,048. At the [0.9.4 owner's recorded headroom](evidence/094/ally/physical-diagnostic-summary-2026-12-16.json), the simulated resident CPU case requested 4,096 for all three new turns. Smaller requests can avoid context switches. The replay does not measure successful allocation or real reloads.

| Synthetic observation with verified listener and pinned inventory | Requested execution for tested short requests |
|---|---|
| No confirmed Radeon, unknown power, 5 GiB free on battery, or battery below 35% | Four-thread CPU |
| Eligible Radeon, 7 GiB free and at least 35% battery, or 6 GiB free on external power | 16 GPU layers, four CPU threads |
| Eligible Radeon, 8 GiB free on external power | 37 GPU layers, two CPU threads |

The physical 0.9.4 record had just 1,253,814,272 free bytes with a CPU model resident. Those bytes cannot support requesting a new GPU allocation under the existing guardrails. The target device needs a second reading before loading the model. The policy does not count memory still allocated to another runner as free. No general CPU-only sweep was needed.

## Hosted Windows CPU and the direct service

The [Windows workflow](https://github.com/BitsTested/Mia/actions/runs/49989133350/job/154088258478) used a Windows runner with four logical CPUs and synthetic RC73YA identification. Its hardware discovery and runtime calls were real. The [original runtime artifact](https://github.com/BitsTested/Mia/actions/runs/49989133350/artifacts/17087044386) had SHA-256 `1e428265f62a3a7cdbbf06169bc2d305d30ff130d0095822474edff0a3ece15b`. The [dependency exercise](evidence/095-efficiency/windows/dependencies.json) verified the official x64 0.15.6 runtime, isolated pinned Qwen model and managed speech dependencies in 122.802 s. Reusing the verified model cache in the next preparation took 5.603 s. These are dependency setup times on a hosted machine.

| Same 19 prompts, different Windows runners | Cold s | Resident n | Median s | p95 / max s | <15 s warm | <60 s warm | New / generated tokens, all turns | Engineering full / partial / fail |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| [1770117](evidence/095-followup/windows/native.json) | 8.017 | 18 | 17.740 | 34.933 | 8 | 18 | 2,609 / 1,281 | 7 / 7 / 5 |
| [4dcce57](evidence/095-efficiency/windows/native.json) | 9.369 | 18 | **10.411** | **19.938** | 15 | 18 | 1,428 / 834 | 7 / 6 / 6 |

The final [session](095_EFFICIENCY_RESULTS.md#windows-cpu--managed-desktop-session--4dcce57) had no transport failures, seven warm replies under ten seconds and all 18 under 20. The first HTTP text median was 5.030 s, p95 and maximum 14.870 s. Prefill used 98.396 s and decoding 108.700 s across all 19. Throughput was 14.51 new and 7.67 generated tokens per second using total tokens over total time. Weighted rates use a different estimator from the earlier report. Warm load median was 100.525 ms. The cold reply took longer than on the previous host. Differences in runner speed, cache state, output length and answer quality prevent attributing the whole change to code.

The managed listener was verified every turn. Real discovery showed no Radeon device even with Vulkan requested. All responses used CPU fallback on the same runner generation, four threads, 4,096 context, batch 512, 3,497,206,784 model bytes, zero GPU bytes and 0/37 layers. The model stayed loaded for every warm turn. Free memory started at 14,310,137,856 bytes, with minimum observed after-turn headroom 10,928,734,208. The CPU placement control passed three times. The 16-layer hybrid and 37-layer GPU comparison attempts stopped at eligibility without inference. These are guard checks. Real GPU speed, shared-memory safety, power and thermal impact remain unknown.

**Overhead isolated on each host.** Alternating six old and six new samples with the model unloaded, median elapsed time for three local runtime reads fell from 449.612 to 27.236 ms on Windows and from 23.377 to 1.869 ms on [Linux](evidence/095-efficiency/linux/local-probes.json). These were real HTTP reads without generation. Across the separate prior and final Windows sessions the median combined admission and observation cost was 969.733 and 163.566 ms. Never add those savings to the already measured full reply differences.

**Matched application and raw control.** The separate [direct chat service](evidence/095-efficiency/windows/chat.json), [stock 0.9.4](evidence/095-efficiency/windows/094.json) and [0.9.5](evidence/095-efficiency/windows/095.json) requests shared the Windows runner, four CPU threads, 8,192 context, batch 512, seed 42, temperature 0.2 and 256-token allowance. Each pair began unloaded. See the [full outputs](095_EFFICIENCY_RESULTS.md#same-windows-runner--two-short-controls).

| Question | Raw s | 0.9.4 s | 0.9.5 s | 0.9.4 → 0.9.5 prompt / generated tokens |
|---|---:|---:|---:|---|
| Towel drying in a breeze, cold | 31.674 | 25.865 | 17.907 | 159 / 97 → 98 / 71 |
| Mirror condensation after a shower, warm | 37.046 | 33.180 | 19.929 | 232 / 192 → 137 / 117 |

The raw Spanish answer hit its length limit. Both application versions explained the central mechanisms. The new English answer's language about molecules being lifted is imprecise. The Spanish ending is ungrammatical. The 0.9.5 Spanish first HTTP text took 19.849 s versus 10.305 s before, despite faster completion. A single pair cannot establish reliability.

**Rejected results.** On the longer application exchange, the model recommended chamomile as ideal for low light, gave an impractical unattended watering schedule, favored refrigeration over freezing for bread texture, added ingredients after an explicit limit, suggested a spoon when none was available and contradicted itself about covered coffee. Six of 19 failed. The same 19 questions had five failures in the preceding review. These are engineering assessments of generated text, without a blind panel. No improvement in accuracy is established.

The [one-token allocation experiment](evidence/095-efficiency/windows/allocation.json) timed out after 80.424 s requesting eight CPU threads and 8,192 context on a four-CPU runner. The recorded placement showed CPU after the timeout. The effective thread count was unavailable. At 8,192, four threads returned in 2.323 / 0.504 s cold / warm and automatic selection in 2.148 / 0.484 s. Four threads at 4,096 and 2,048 also completed, as did batch 256. This is an allocation stress failure outside the ordinary sample. Keep the existing four-thread CPU control. These tiny probes cannot rank chat configurations or prove that a particular thread count caused the timeout.

## Scope, stream isolation and speech

The [full scoped comparison](evidence/095-efficiency/linux/conflict.json) on 0.15.6 passed 44/44 mechanical checks. The 28 deterministic cases had median 0.805 ms and maximum 10.592 ms. The 16 model calls had median 6.647 s, p95 and maximum 110.540 s. The first general Spanish question exceeded 60 seconds. A mechanical pass for this case checks language and dispatch. It cannot certify physical reasoning or speed.

**Cold diagnostic.** With the same synthetic profile, same pre-turn testimony, pinned runtime, 8,192-token context, two CPU threads, zero layers and 256-token reply allowance, the [one-question control](evidence/095-efficiency/linux/scope-control.json) changed only the prompt mode to ordinary desktop selection. This conditional comparison is excluded from the main latency sample. It started with no resident model.

| “¿Por qué flota el hielo en el agua?” | Input tokens | Generated | Load s | Prefill s | First HTTP s | Full s |
|---|---:|---:|---:|---:|---:|---:|
| Historical scoped evaluation | 1,136 | 125 | 3.318 | 86.449 | 89.962 | 110.540 |
| Ordinary selection | 151 | 152 | 8.805 | 9.663 | 18.529 | 37.647 |

Both identified the density difference. The scoped output added a false uniqueness claim. The ordinary output said the weight of floating ice was less than that of the displaced water. At rest those weights balance. Both verbatim replies are preserved. A shorter input saved time even with more generated tokens and slower loading. Neither answer meets the reasoning gate.

[Actual active-generation cancellation](evidence/095-efficiency/linux/interruption-final.json) returned to the caller in 1.077 ms after the cancellation event. No interrupted answer survived, no speech entry was posted and the next profile received a complete Spanish reply in 9.542 s. Exactly two dispatches covered both turns. This interval measures the local cancellation response, not audio hardware or immediate release of all backend resources.

[Native Tk on the final package](evidence/095-efficiency/linux/native-final.json) used a software display and a synthetic 3.648 s Spanish recording. It ran real local ASR, Qwen, Claude neural synthesis and mouth cues. The input device and playback clock were simulated, with no audible device. Speech review corrected “a la tarde ser” to “al atardecer” before submission. Do not treat automated correction by the fixture as ASR success.

| Measurement | Time |
|---|---:|
| Cold typed check-in, first visible / complete window | 9.548 / 15.413 s |
| Spoken case, ASR initialization before capture / transcription after capture | 1.011 / 1.554 s |
| Review visible after end of input | 1.617 s |
| Inference, first HTTP content / full routing and answer | 5.439 / 16.946 s |
| Synthesis and mouth cues | 1.931 s |
| First visible text after confirmation | 18.879 s |
| End of input to prepared PCM | **20.497 s** |
| From microphone action through captured audio, automated review and playback readiness | 25.143 s |
| Simulated playback / entire worker turn from microphone action | 21.386 / 46.534 s |
| Actual audible onset | Unknown |

The [speech CI fixture](evidence/095-efficiency/ci-speech.json) passed 7/7 required synthetic cases with a worst time of 1.516 s. All four exploratory cases missed their targets, including Venezuelan vocabulary and code-switching. Preserve explicit confirmation. No new voice or accent acceptance is implied.

The [desktop trace](evidence/095-efficiency/linux/desktop.txt) includes controlled overlap and cancellation tests with synthetic delays. All four approved directions played through a seam during real inference. The virtual display still registered 16/237 forward and 2/172 rear intervals more than 20 ms late. Forward maximum was 266.626 ms. Neither side was late by that criterion in its 20 samples. Sample counts differ because automatic walking continued. Inference UI poll p95 was 24.962 ms over the last 256 samples. There were 51 recorded mouth-pose transitions or initial poses. Neither a software-rendered seam nor a mouth cue establishes fluid frame pacing or physical lip sync.

[Profile and date checks](evidence/095-efficiency/linux/identity.json) passed 12/12 across two synthetic profiles and restart, with zero neural calls. This includes saved identity, a birthday, explicit saving, date history, missing history and the July 4 federal holiday and observed day. [Offline endurance](evidence/095-efficiency/linux/endurance.json) ran 12 reopens, 288 simulated listens, 72 discards, 24 invalidations and 768 mock transport dispatches. Its separate 192 real SQLite lookups had median 1.618 ms, p95 2.506 ms, maximum 18.353 ms and zero inference calls. The retained window stayed within 24 turns. The first and last checkpoints had one thread and four descriptors. Traced live Python storage rose from 168,214 to 198,062 bytes including test bookkeeping. This limited soak does not rule out longer-term leaks.

## Failures kept in the record

- On 8f8df4c, [Windows worker startup](evidence/095-efficiency/early-worker.json) exceeded the synthetic readiness window before generation. The [independent smoke test](https://github.com/BitsTested/Mia/actions/runs/49986606531) passed. The next revision added diagnostics and retained the same deadline. Three additional local progressive speech-worker passes completed. The first cause remains uncertain.
- On e3b76f3, the [Windows one-token allocation test](evidence/095-efficiency/early-allocation.json) timed out while reading local model placement after a request. No final managed exchange was recorded on that job. [Partial results](evidence/095-efficiency/intermediate/windows) include the raw, 0.9.4 and 0.9.5 controls. The raw second output hit length. No new transport retry or looser deadline was introduced.
- The same intermediate source also scored [43/44 under old Ollama 0.12.11](evidence/095-efficiency/intermediate/memory-validation.json). The previous ice explanation ended at its length limit. The next lantern lookup emitted text before prefill, which the application rejected. Preserve this rejection. The [final 0.12.11 comparison](evidence/095-efficiency/heldout-ci.json) scored 44/44 separately in scoped and compact mode. Both long first questions exceeded 100 s. The [0.15.6 suite](evidence/095-efficiency/linux/conflict.json) also recovered the correct lantern color. A passing rerun does not establish that the old engine is safe.
- The separate [historical four-core CPU tests](evidence/095-efficiency/legacy-proxies.json) used 0.12.11 with 13 cases per arm including three needing review. Their cold range was 57.860–136.381 s. They do not represent ordinary 0.15.6 Windows conversation. Keep the earlier failures and the development trials visible.

## Delivery verification

[Linux](evidence/095-efficiency/delivery/controlled-ui.json) and [Windows](evidence/095-efficiency/delivery/windows/controlled-ui.json) used the unchanged baseline `3420b71195d8641e48f2614b73b7011b9e91acf1` with controlled release delivery. Both exercised the stock 0.9.4 update action and confirmation, preflight imports, 0.9.5 reopening, two synthetic profiles and preferences, a model marker and an extra local file, then restored the original source and reopened 0.9.4. The GUI fixture does not exercise a real user's cache, real speaker hardware or public delivery.

| Verified object | Identity |
|---|---|
| [Application source](https://github.com/BitsTested/Mia/commit/4dcce571ae508c9ecae470feed5c1192f85b580e) | 4dcce571ae508c9ecae470feed5c1192f85b580e |
| [Canonical application / tree](evidence/095-efficiency/delivery/acceptance.json) | 314468f868482046b9168d51ac9da11676005558 / 3b78b9185076603a9dc1f0831afb2302ae18f176 |
| [Compatibility bridge / tree](evidence/095-efficiency/delivery/legacy-delivery.json) | e9d164dc118381f648c8b72eece1edb6fb639255 / ef45bb0a6fcc7f3ce01c2442f5abd9b0d398dc21 |
| application.zip · 254 files · 24,740,945 bytes · 27,378,910 expanded | SHA-256 e2dec697d2ce8d64cc09e476984e402ca310786bf51a114bedb607246db20ca1 |
| [Windows controlled review kit](https://github.com/BitsTested/Mia/actions/runs/49989133350/artifacts/17086823125) | SHA-256 e16da2a121c6a34517612582cff9a462cebc572734e5857d2e752b438949a4ca |
| [Windows update evidence](https://github.com/BitsTested/Mia/actions/runs/49989133350/artifacts/17086828079) | SHA-256 83f8c096100a4f39d3240a987ed273485d675a587164d6d8754e8c6a294b85f5 |

[Independent archive verification](evidence/095-efficiency/delivery/verified-kit-audit.json) matched Windows and Linux for all three ZIPs and confirmed 50 sprite files identical to 0.9.4. The [Windows alternate Git export](evidence/095-efficiency/delivery/windows/package-report.json) differed on 155 blobs solely through line endings. The [Linux alternate export](evidence/095-efficiency/delivery/package-report.json) matched. Both canonical packages passed blob and mode verification within the unchanged 40 MiB download and 100 MiB expansion limits. The full engineering archive exceeds the download limit.

[Stock discovery rehearsal](evidence/095-efficiency/delivery/prepare-channel.json) used real release inventory plus proposed metadata and locally built archives. The existing updater requires a published stable numeric version. The unpublished draft 485504045 still references an earlier payload and bridge. Do not activate it. The approved channel would require the exact verified bridge and matching application.zip, never the development tip. Public availability, unauthenticated delivery of this version and physical restart and rollback are unverified. No tag, release, merge, system change or user installation was made.

## Verification record and reproduction

All ten GitHub workflows completed successfully for the application commit. The [Windows acceptance job](https://github.com/BitsTested/Mia/actions/runs/49989133350/job/154088258478) ran 697 Python tests and 11 browser checks, app smoke, recovery, package and dependency verification. The suite includes deliberate error-path tests. The eight-thread stress result above is recorded by the job even though it does not fail that workflow.

The [historical matched CI job](https://github.com/BitsTested/Mia/actions/runs/49989133327/job/154088258124) on Ollama 0.12.11 passed 12/12 mechanical criteria per arm. The [24 complete answers](evidence/095-efficiency/historical-pairs.json) include two repeats per arm. The previous baseline and historical scoped paths had respective turn medians of 92.096 and 66.954 s and maxima of 148.864 and 81.851 s. Seven of 12 in each arm took at least a minute. Both retrieved the correct code, name and color, preserved the negative command and solved the arithmetic. The full version used an unnecessary disclaimer about the cat. The repeated scoped eclipse explanation confused partial and total eclipses and appended an unrelated persona note. Retain these as legacy limitations. Keep them separate from the managed 0.15.6 ordinary results.

[Local checks](evidence/095-efficiency/local-checks.json) · [CI test excerpts](evidence/095-efficiency/ci-checks.json) · [All final jobs](evidence/095-efficiency/release-ci.json) · [Intermediate failures](evidence/095-efficiency/intermediate/release-ci.json)

- [Linux cognitive CI](https://github.com/BitsTested/Mia/actions/runs/49989133668) ran the suite twice. Each run had 696 passes and one historical skip, as did local discovery. The 91 focused 0.9.5 tests and 11 browser checks passed. [Windows 3.12 OS proxy](https://github.com/BitsTested/Mia/actions/runs/49989133322/job/154088258542) passed 697/697. [Windows and Linux desktop smoke](https://github.com/BitsTested/Mia/actions/runs/49989133223) passed. Its optional managed-runtime job was skipped. The [0.9.5 Windows workflow](https://github.com/BitsTested/Mia/actions/runs/49989133350) has its own independent runtime check.
- [Memory and reasoning](https://github.com/BitsTested/Mia/actions/runs/49989133234) recorded 35 passing named checks per live mode and [language baseline](https://github.com/BitsTested/Mia/actions/runs/49989133232) recorded 16. [Speech](https://github.com/BitsTested/Mia/actions/runs/49989133357), [provenance](https://github.com/BitsTested/Mia/actions/runs/49989133243) and [conflict regression](https://github.com/BitsTested/Mia/actions/runs/49989133375) use existing criteria. The old-engine comparisons and scripted delays are excluded from ordinary performance totals.
- For a controlled reproduction, use the exact application projection, an unloaded dedicated Ollama 0.15.6 test listener and this source revision's [comparison harness](../../qa/095/compare.py). The [address](evidence/095-efficiency/linux/address.py.txt), [mixed](evidence/095-efficiency/linux/bank.py.txt), [corrections](evidence/095-efficiency/linux/unseen.py.txt) and [reserved](evidence/095-efficiency/linux/fresh.py.txt) scripts supply only ordered synthetic questions. In continuity mode the harness uses the same three synthetic profile facts, passes typed or confirmed text, records request hashes and the runner's own cache evidence, and unloads between sessions. Keep the chosen settings above and inspect full answers. Timing variation is expected. For the separate slow-question diagnostic, first retain the complete scoped run of [evaluate_1d2_validation.py](../../evaluate_1d2_validation.py) on the pinned runtime. The [ordinary control](evidence/095-efficiency/linux/scope-control.py.txt) verifies identical pre-turn evidence and records a single different request mode. It never changes the grader or its report.

## Remaining gates

1. Independently review failures in [the actual replies](095_EFFICIENCY_RESULTS.md). Begin with matched temperature and buoyancy explanations, then check failure transfer to a different domain, absent resources and low-light advice. Avoid new canned answers. Keep the earlier rejection evidence.
2. Preserve the sealed package for review, with the ordinary desktop preset, existing managed 0.15.6 runtime, pinned Qwen model, guarded CPU fallback and approved character files. If source changes again, regenerate the canonical archive and its delivery bridge. Keep application, QA and handoff commits distinct.
3. Use the [bounded base Ally protocol](095_FOLLOWUP_VALIDATION.md#bounded-physical-acceptance-after-review) only with separate authorization. Verify actual layers, GPU bytes, runner identity, memory at cold and resident states, power transitions, frame timing, input, audible speech, personal recall, restart and rollback on the non-X device at 15 W and on external power. Stop at an unsafe allocation, a repeated timeout or a lost answer. The 60-second reliability criterion and 5–10-second goal remain open. A successful rehearsal cannot establish physical or public updater acceptance.
