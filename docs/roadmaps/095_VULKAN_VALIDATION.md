# MIA 0.9.5 · Radeon selection and CPU recovery · 17 December 2026

**The managed base Ally path requests Vulkan automatically. Physical offload remains unverified.** The [0.9.4 Ally report](evidence/094/ally/physical-diagnostic-summary-2026-12-16.json) showed discovery off, 0/37 layers, four CPU threads and 1.17 GiB available out of 9.70 GiB visible to Windows while the model was resident. This cannot establish the amount of RAM available before loading, or a driver failure. The 16 GB specification describes installed shared memory.

## Does it start in Vulkan mode without a menu action?

**Yes for automatic Vulkan discovery on the managed base Ally.** We launched the [exact packaged desktop worker seven times](evidence/095-vulkan/default-launch.json) without a performance menu command. The [engineering harness](evidence/095-vulkan/default-launch.py.txt) used a synthetic Windows firmware identity, a disposable profile, the packaged desktop code, real Ollama 0.15.6 on Linux and a verified pinned model. It cleared the external Vulkan, preload and performance flags. The only runtime lookup substitution was the verified Linux executable for the Windows installer path.

The worker set `OLLAMA_VULKAN=1` in **all seven real child processes** before any chat. Each started with an unloaded model. A CPU preload did not claim the available memory first. The real Linux discovery control found zero devices and completed one English response on CPU in 19.047 s. Its bookmark suggestion was relevant, though the claim that tape would avoid damage was too confident. The six remaining rows used controlled power, memory and driver observations and intercepted the first outgoing chat request. No fake response counts as a hardware or language result.

| First ordinary reply after a fresh start | GPU layers requested |
|---|---:|
| Plugged in, 8 GiB free, eligible Radeon | 37 |
| Plugged in, 5.75 GiB free, compact eligible | 16 |
| Battery at 65%, 7 GiB free, compact eligible | 16 |
| Battery at 34% | 0 |
| Plugged in, 5.5 GiB free | 0 |
| New launch after fallback, eligible and 8 GiB free | 37 |

These first-request options show that the switch affects the actual outgoing chat payload. Only a real Radeon runner can establish hardware placement and speed. The stock 0.9.4 installation is unaffected until an authorized update is delivered.

## Implementation

| Source on `mia/095-performance-recovery` | Change |
|---|---|
| [d348d2252ded4711c2700eaa118f32933609cea8](https://github.com/BitsTested/Mia/commit/d348d2252ded4711c2700eaa118f32933609cea8) | Reconnect existing controls to automatic offload, check compact hybrid admission and residency, reject ambiguous and software adapters, report live placement and recover a stopped model runner. |
| [5b33e2081c9109419b937fc143475351d2c3d4a1](https://github.com/BitsTested/Mia/commit/5b33e2081c9109419b937fc143475351d2c3d4a1) | Test harness only. Preserve real worker assertions when the Linux cognitive image omits the Tk module. |
| [d53717296b456734664fc4b4b40e536d349d085f](https://github.com/BitsTested/Mia/commit/d53717296b456734664fc4b4b40e536d349d085f) | Final packaged application. Honor restricted CPU affinity and allow fresh Radeon checks after replacing a failed CPU-only engine. |

The [previous candidate](095_EFFICIENCY_WORKER_TO_MANAGER_HANDOFF.md) already enabled discovery on a managed Windows RC73YA with eight logical CPUs. A session that selected CPU recovery could restart Ollama with `OLLAMA_VULKAN=1` while the chat client still submitted `num_gpu=0`. **Request Vulkan**, **Automatic offload** and **Restore startup settings** now reattach the per-request policy to the verified MIA-owned runtime. Explicit disable still wins. An unrelated service, missing runtime or unverified model cannot be taken over. Startup, ordinary use and recovery require no terminal commands.

On CPU-only timeout, the old policy also blocked GPU selection for the rest of the session. Only a verified replacement process launched for Vulkan can clear a block caused solely by the CPU failure. A prior GPU failure remains blocked. The observed 0.15.6 error “model runner has unexpectedly stopped” now triggers bounded owned-engine recovery on the next submission. A failed accelerated request does not trigger duplicate generation or automatic repeated GPU attempts.

### Selection before each ordinary neural request

The model is `qwen3:4b-instruct-2507-q4_K_M`, manifest `0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0`. The verified Windows runtime is Ollama 0.15.6. The [managed inventory](../../tools/install_managed_ollama.py) requires both `ggml-vulkan.dll` and `vulkan-1.dll`, with hash and architecture checks. The Windows graphics driver must independently expose a suitable hardware Vulkan device.

| Eligible placement for a fresh load | Minimum free RAM on AC | Minimum free RAM on battery | Requested layers and CPU threads |
|---|---:|---:|---|
| GPU first | 8 GiB | Disabled | 37/37, two threads |
| Hybrid | 6 GiB | 7 GiB and ≥35% charge | 16/37, four threads |
| Compact hybrid for fitting requests | 5.75 GiB | 6.75 GiB and ≥35% charge | 16/37, four threads, 2,048 context, batch 512 |
| CPU control or fallback | No GPU credit | No GPU credit | 0/37, normally four threads |

- The compact allowance requires a single integrated Radeon in fresh runtime evidence, an initially unloaded inventory and at least 6 GiB of Windows commit headroom on AC or 7 GiB on battery. It never adds commit, advertised graphics memory or a resident CPU allocation to free physical memory. Unknown commit headroom prevents using the extra allowance.
- The new budget reserves 3.25 GiB for the compact model allocation and 2.5 GiB free on AC or 3.5 GiB free on battery. Reuse at that lower free-memory reserve additionally requires the same verified runner generation, power state, exact model, CPU thread count, batch, 16/37 layers, 2,048 context, positive GPU allocation within the model and a model allocation no larger than 3.25 GiB. Free RAM and remaining commit must each cover the reserve. These are conservative engineering estimates from hosted allocation samples. Physical peak memory and driver overhead remain unknown.
- The full answer allowance, message bytes and framing must fit. Larger requests retain the 4,096 or 8,192 window. Reuse thresholds cannot authorize a larger GPU allocation. Existing placement, cooldown, power and failure guards still apply. On the CPU path a verified engine restricted to one logical processor uses one thread, and two or three allowed processors use two. Four or more retain four. Affinity is read from the owned child without modifying scheduling or power settings. It does not measure CPU utilization or a container quota.
- The [captured payload check](evidence/095-vulkan/payload.json) used genuine desktop request assembly and synthetic hardware and replies. The English and Spanish questions had conservative single-turn bounds of 728 and 916 tokens. Both kept their answer budgets, selected 16 layers at 5.75 GiB AC or 6.75 GiB battery with sufficient commit, 37 at 8 GiB AC and zero at 5.5 GiB AC or 34% battery. The separate [tests](../../tests/test_vulkan_095.py) check single-byte boundaries and loss of eligibility.

Ollama [filters Vulkan at discovery](https://github.com/ollama/ollama/blob/v0.15.6/discover/runner.go#L105-L124), [distinguishes integrated devices](https://github.com/ollama/ollama/blob/v0.15.6/discover/types.go#L30-L57) and [can force layer placement beyond estimated free graphics memory](https://github.com/ollama/ollama/blob/v0.15.6/llm/server.go#L1063-L1118). Integrated [Vulkan memory budgets](https://github.com/ollama/ollama/blob/v0.15.6/ml/backend/ggml/ggml/src/ggml-vulkan/ggml-vulkan.cpp#L13743-L13758) can draw on the same system memory. MIA maintains separate admission checks.

## What executed in the lab

[All nine samples and parsed observations](evidence/095-vulkan/software.json) came from isolated loopback Ollama 0.15.6 on Linux, AMD EPYC 9V74, two-vCPU quota, 8 GiB container limit, no hardware GPU. The official Linux archive SHA-256 was `273a4ee80c7837c586922b0814350acbd893014e1be8f139503b5178f0111453`. Mesa llvmpipe 25.0.7 was exposed only in the lab using a private Vulkan driver selection and `GGML_VK_VISIBLE_DEVICES=0`. This driver performs Vulkan work on the CPU. No Radeon throughput, power consumption or speedup can be inferred.

**Raw allocation check.** Each arm started without a resident model. These cold single-token calls used the same raw `2+2=` prompt, four inference threads, 2,048 context, batch 512 and Flash Attention disabled for the lab control. The command requested a single token solely to test placement. OS and shader caches were uncontrolled. These times include loading and do not measure conversation latency.

| Offload observed | Model bytes reported | Vulkan bytes reported | Server wall time | Returned token |
|---|---:|---:|---:|---|
| 0/37 | 3,273,860,096 | 0 | 43.565 s | 4 |
| 16/37 | 3,294,162,432 | 1,283,297,792 | 29.922 s | 4 |
| 37/37 | 3,287,495,696 | 3,287,495,696 | 37.315 s | 4 |

At 16 layers the 4,096 preload reported 3,737,986,048 bytes. The 2,048 run used **423.26 MiB less reported allocation**. Peak resident RAM and reserve requirements on Windows need separate measurement. The two-thread 16 and 37 controls also generated the requested token. No sample was accepted as a physical Radeon result.

**Failure preserved.** With automatic Flash Attention two separate 16-layer calls ended in HTTP 500 after 32.313 and 6.730 s. One failed process still reported 1,201,508,864 graphics bytes and an apparent 16/37 placement. A separate 4,096 preload succeeded without generation. The lab does not isolate a driver or Flash Attention cause. No global change to Flash Attention or GPU-device forcing was made. Successful discovery, a preload or stale allocation alone cannot earn a Radeon status.

## Restricted CPU fallback examination

We used real Ollama and Qwen with a simulated base Ally identity on Linux. The harness supplied the verified Linux executable in place of Windows installer lookup. The application itself detected the software Vulkan device and selected CPU. Fresh synthetic DesktopSession profiles, no speech, identical first prompt, seed, 256-token allowance, 2,048 context, batch 512, one attempt, no recall shortcuts. The second prompt changes language with session history retained. Times run through complete desktop text. Startup before submission is separate.

| Case | Cold English first text / complete | Warm Spanish first text / complete | Outcome |
|---|---:|---:|---|
| [Initial automatic fallback](evidence/095-vulkan/intermediate/desktop-fallback.json) | 17.077 / 180.045 s | Not run | Four threads, deadline reached, no completed answer |
| [QA-only two-thread control](evidence/095-vulkan/intermediate/cpu2-fallback.json) | 14.513 / 22.888 s | 14.463 / 24.786 s | Both generated |
| [Final automatic fallback](evidence/095-vulkan/desktop-fallback.json) | 14.232 / 22.625 s | 14.325 / 24.605 s | Both generated, two threads selected from three allowed CPUs |

The process had three allowed logical CPUs and a separate two-CPU quota. The result is a narrow oversubscription regression check. It neither predicts performance on the four-core Ally nor proves that the owner's timeouts have the same cause. The last two runs have one warm response each, too few to estimate a meaningful tail. In the final run engine startup was 0.331 s. Prompt evaluation took 6.899 and 14.059 s, generation 8.324 and 10.247 s. Both used zero graphics bytes. The final test verified child exit and closure of the loopback listener.

**English** — How can I keep my shoelaces from coming untied on a walk?

> Use a shoelace tie that forms a secure loop or knot, like a square knot or a simple overhand knot. Consider using a lacing method like the "crisscross" or "double loop" to reduce strain and keep the laces tight during movement.

Partial. Relevant knot suggestions, but changing the lacing pattern does not directly secure a loose bow.

**Spanish** — ¿Cómo evito que se empañen mis lentes cuando uso una bufanda?

> Usa una bufanda de algodón o de lana suave y no muy gruesa, y no la pongas directamente sobre tus lentes. El vapor del aire se condensa en superficies frías, así que si la bufanda está caliente, no empaña tus lentes.

Fail. Warm scarves do not guarantee clear lenses. The answer misses the main practical point of directing moist exhaled air away from cold lenses. Both two-thread runs returned the same text. No canned answer was added.

A [separate direct-adapter probe](evidence/095-vulkan/abort.json) omitted desktop context and the cancellation event. It took the full-context path and was manually interrupted after 242 s of process time while awaiting more stream data. The legacy adapter's socket read timeout alone does not enforce the desktop deadline. The actual desktop test used the cancellable transport. A temporary port was unavailable immediately after an earlier teardown. No request was sent on that attempt. The two-thread control completed on a fresh port, then its immediate rebind assertion failed. Both ports subsequently became bindable. No listener was displaced. The final test checks actual process exit and listener closure separately from immediate TCP port reuse.

## Windows runtime checks

[Initial Windows job](https://github.com/BitsTested/Mia/actions/runs/49998837061/job/154119919593) · [First CI result](evidence/095-vulkan/attempt1/release-ci.json) · [Initial allocation record](evidence/095-vulkan/attempt1/allocation.json)

The first final-source job passed regression, native desktop, package, update, dependency acquisition and model reuse, then failed in an independent allocation probe. On this four-logical-CPU AMD host, [raw chat](evidence/095-vulkan/attempt1/chat.json), [stock 0.9.4](evidence/095-vulkan/attempt1/094.json) and [0.9.5](evidence/095-vulkan/attempt1/095.json) completed the matched question about a towel drying in a breeze in 20.995, 18.065 and 12.253 s respectively. The next question about condensation on a mirror took 24.763, 23.305 and 13.781 s. Raw Spanish reached its length limit. The candidate identified humid air removal and condensation on a cold surface correctly, though the Spanish phrasing was awkward. Two questions do not establish sustained latency.

The [one-token allocation test](../../qa/094/cpu_profiles.py) saved the four-thread 8,192 profile. During the next profile, which explicitly requests eight threads, its two-second post-request `/api/ps` observation timed out at line 73. The interrupted profile's generation outcome and timing are unknown. The job stopped before the 19-turn native session. This failure is distinct from an ordinary reply timing out. The application does not automatically select eight threads. The [prior 19-turn Windows run](evidence/095-vulkan/intermediate/native.json) on `d348d22` completed with 0/37 GPU layers, 8.580 s cold, 9.567 s warm median and 17.945 s warm p95 and maximum. Its measurements cannot qualify the final checkpoint.

### Unchanged retry and interpretation

[Attempt 2](https://github.com/BitsTested/Mia/actions/runs/49998837061/job/154127675571) completed on a different four-logical-processor Windows host (AMD64 family 26 model 2). All four final workflows reached success. The [real runtime evidence](https://github.com/BitsTested/Mia/actions/runs/49998837061/artifacts/17091669823) and [recorded implementation](../../qa/095/windows.py) pair a synthetic RC73YA identity with actual Windows power, memory, device discovery, Ollama and Qwen. The [dependency test](evidence/095-vulkan/windows/dependencies.json) verified the x64 runtime, pinned model and managed speech setup in 76.077 s and reuse of the verified model cache in 3.413 s.

- The [matched controls](evidence/095-vulkan/windows/095.json) took 13.519 s in English and 14.763 s in Spanish. [Stock 0.9.4](evidence/095-vulkan/windows/094.json) took 16.800 and 25.026 s, and [direct chat](evidence/095-vulkan/windows/chat.json) took 16.876 and 19.233 s with the Spanish length stop. These CPU comparisons include prior prompt changes. They do not isolate an acceleration benefit.
- All 19 [native session replies](evidence/095-vulkan/windows/native.json) requested Vulkan. Zero detected a Radeon. Every sample showed the CPU backend, 0/37 layers, zero GPU bytes, four threads, 4,096 context, batch 512 and 3,497,206,784 model bytes. All 18 warm turns remained resident. Both optional GPU comparison arms were blocked. The [summary](evidence/095-vulkan/windows-summary.json) shows 4.941 s cold, 5.5705 s warm median, 10.652 s p95 and maximum, and 3.144 s median warm first HTTP content. The aggregate rates were 27.51 uncached prompt tokens/s and 14.44 output tokens/s. This is text completion with typed or synthetic confirmed transcript input. Audio capture and audible playback were outside this test.
- The 19 prompts and answers exactly matched the [prior reviewed transcript](095_EFFICIENCY_RESULTS.md#windows-cpu--managed-desktop-session--4dcce57). The same 7 full, 6 partial and 6 failed assessments stand. In particular the model advised watering a plant while away, added unavailable ingredients and suggested a spoon after the user excluded one. The change was not a reasoning correction. The different machines preclude attributing a change in median speed to this patch.
- The [allocation report](evidence/095-vulkan/windows/allocation.json) recorded 1.139 s cold and 0.282 s warm for a single token with four threads at 8,192. Eight threads needed 80.554 and 54.644 s. Reject the eight-thread stress profile. Its failures remain relevant even though CI completed. No production timeouts or QA deadlines were increased.
- The [second kit](https://github.com/BitsTested/Mia/actions/runs/49998837061/artifacts/17091412309) and [second updater results](https://github.com/BitsTested/Mia/actions/runs/49998837061/artifacts/17091797920) matched the first attempt's extracted contents and controlled UI record. The artifact wrappers have distinct hashes.

## Regression and update verification

[Regression ledger](evidence/095-vulkan/regression.json) · [Native Linux exercise](evidence/095-vulkan/desktop.txt) · [Final CI ledger](evidence/095-vulkan/release-ci.json)

- All 108 targeted 0.9.5 tests passed locally, including 17 new Vulkan, ownership, control, placement, recovery and affinity checks. Full local Linux and both [GitHub Linux checks](https://github.com/BitsTested/Mia/actions/runs/49998837435/job/154119921103) each ran 714 tests with 713 passes and the Windows Job Object test skipped. Browser core passed 11/11.
- [Windows Python 3.12](https://github.com/BitsTested/Mia/actions/runs/49998837079/job/154119919679) passed 714/714. Hosted Windows and [Linux](https://github.com/BitsTested/Mia/actions/runs/49998837079/job/154119920110) desktop jobs passed, including UI, worker, rollback and scaling. The separate manual-only managed-runtime job was skipped. The 0.9.5 Windows workflow examines real dependencies separately.
- The [first Linux job](https://github.com/BitsTested/Mia/actions/runs/49996585501/job/154112626489) failed because its Python distribution omitted Tk. No assertions were removed. The [test-only follow-up](evidence/095-vulkan/intermediate/test-ci.json) ran the worker on headless Python and left native desktop checks intact. See [earlier CI](evidence/095-vulkan/intermediate/release-ci.json) for the complete history of that application checkpoint.

### Official update channel

The Director explicitly authorized early publication of [MIA 0.9.5](https://github.com/BitsTested/Mia/releases/tag/v0.9.5) for hardware testing. GitHub published the prepared draft at 08:18:01 UTC on 17 December 2026. The latest-release API, numeric tag and sole asset matched the verified bridge and archive identities below. The application bytes did not change after staging.

The [live update and rollback verification](evidence/095-vulkan/delivery/github-live.json) used the original 0.9.4 discovery and extraction code with live GitHub metadata and the public archive endpoints. The bridge fetched 24,744,195 application bytes. The SHA-256 digest and Git contents matched the tested application projection. The updater attached no GitHub credentials.

In a fresh hosted Linux desktop session, the test driver operated the actual controls with the simulated HTTP handler removed. The test observed requests to the release feed, numeric tag, codeload and application asset. The 0.9.5 window opened. **Restore previous version** reopened 0.9.4 and the source matched the old archive. Both synthetic profiles, preferences, a local file, a model marker and sprite checks passed. This exercise excluded runtime startup, real model files and speech. The earlier Windows GUI test used controlled delivery. Physical Windows update and Radeon behavior remain unverified.

### Earlier controlled delivery

The [Windows kit](https://github.com/BitsTested/Mia/actions/runs/49998837061/artifacts/17091505024) and [update logs](https://github.com/BitsTested/Mia/actions/runs/49998837061/artifacts/17090302806) are time-limited engineering evidence. The [kit comparison](evidence/095-vulkan/delivery/verified-kit-audit.json) verified GitHub's artifact digest and archive integrity. No public tag, release, merge, live update or physical installation occurred. Latest published stable at verification was `v0.9.4`. At the time of the Windows test, draft 485504045 still targeted `92b3e5e5815e6d9f8952627ec9a94d05fa521f99`.

**17 December update rehearsal.** The [draft upload workflow](https://github.com/BitsTested/Mia/actions/runs/50006273245) checked the second Windows artifact, extracted its verified application, uploaded it alongside the old payload and compared the download byte for byte. The direct release upload had returned HTTP 401. The draft now points to the compatibility bridge below and contains just the new `application.zip`, asset 894715589. Its full digest matched again after renaming. No application code or update logic changed.

The [staging record](evidence/095-vulkan/delivery/github-staging.json) includes an independent hosted Linux GUI rehearsal with the public GitHub bridge archive and the authenticated draft asset. The stock 0.9.4 client saw no public 0.9.5 update. With proposed metadata and controlled delivery, **Check updates** reopened 0.9.5 and **Restore previous version** reopened the verified 0.9.4 source. Two synthetic profiles, preferences, a local file, a model marker and the candidate sprites passed their checks. A model marker does not verify a real inference session. At the draft stage the public channel and physical device were still untested. The live verification above supersedes the delivery status.

| Object | Exact identity |
|---|---|
| Tested stock 0.9.4 | `3420b71195d8641e48f2614b73b7011b9e91acf1` |
| 0.9.5 source | `d53717296b456734664fc4b4b40e536d349d085f` |
| Canonical projection | `63d6689026f9d22a801f4577c9eb5434d526970f` |
| Application ZIP | 24,744,195 bytes · SHA-256 `44d67a87a81d4390614567e491d750c8c5bdf68ab9e02b742dc2b6bf14e54ae6` |
| Legacy bridge | `47ff99d6713865fe7d0257fecca2f65323efad5c` |
| Bridge ZIP | 131,914 bytes · SHA-256 `9346c89030adb37c0a9dc9c488f3f211b3342e8e293a8a062ce8e901b4ca83f6` |

Both [Windows](evidence/095-vulkan/delivery/windows/controlled-ui.json) and [Linux](evidence/095-vulkan/delivery/controlled-ui.json) clicked the stock 0.9.4 update control against controlled release metadata, confirmed the download, verified the files, reopened the candidate, restored the prior version and reopened it. Two synthetic profiles, preferences, model fixture and local file survived. All 50 sprite files matched stock bytes. This test does not establish public discovery or physical operation.

The [Windows package report](evidence/095-vulkan/delivery/windows/package-report.json) recorded 155 line-ending differences in the alternate ordinary Git export. The canonical packager used Git blobs and modes and produced the identical application and bridge archives on [both systems](evidence/095-vulkan/delivery/package-report.json). Some kit text helpers use platform line endings. The full source archive exceeds the old client's download limit. Only the [verified projection and matching bridge](evidence/095-vulkan/delivery/acceptance.json) belong to this candidate. Large dependencies remain outside the application archive.

## Physical acceptance after management review

**The candidate has no physical result.** Keep the base RC73YA at its existing 15 W handheld setting. Do not change the driver, BIOS, video-memory reservation, system power plan or external Ollama services for this comparison. Use the coordinated update path only after separate test authorization.

1. Record the profile backup, runtime and model identity. Measure Windows-visible RAM, physical availability and commit headroom before startup, before the first load and with one model resident. Note charger and battery state. If another service owns the port, stop the examination without terminating it.
2. In **Inference performance**, select **Mark diagnostic window**, then **Run local comparison (experimental)** on external power. It uses matched short placement probes and an unload check between arms. Verify the four-thread CPU control, eligible four-thread 16-layer hybrid and eligible four-thread 37-layer comparison. The automatic GPU-first conversational setting uses two threads. The comparison uses 2,048 when compact hybrid is admitted below 8 GiB, otherwise 4,096. It can stop below 3 GiB during the test. Never force an ineligible arm. Probe times alone cannot qualify ordinary conversation.
3. Restore automatic settings. On both AC and battery, test a fresh profile and one with synthetic history. Include a cold start and at least ten warm ordinary exchanges per power state with English, Spanish, history-dependent follow-ups, a correction, reviewed speech, cancellation and a return from sleep. Switch power once and confirm that an old runner cannot spend the new power state's memory reserve. Keep the 37-layer arm off battery.
4. After a generated reply, check **Inference performance → GPU and RAM diagnostics**. Capture the actual `ally_offload_status`, `backend`, current runner generation, observed layers, memory and fallback reason. Only count Radeon placement with MIA ownership, a single matching resident model, unambiguous Radeon discovery, successful inference and positive GPU bytes on the same Vulkan runner. Cross-check the owned runner's Windows GPU engine and compute activity during generation. Allocation alone does not measure utilization.
5. Use **Save diagnostics report…** once per power state. Report time to first text, completion, transcription, first audio readiness, audible onset when observed, total latency, failed prompts, RAM headroom, thermals, responsiveness and semantic correctness. Keep median, nearest-rank p95 and maximum separate from deterministic recall. Stop after a repeated stall, uncontrolled loading or serious pressure. Keep incomplete attempts in the ledger.
6. Require useful complete bilingual answers, ordinary turns reliably under 60 s, no recurring 180 s timeouts and deterministic recall under one second. The preferred goals are 5–10 s ordinary and 15–30 s complex. Verify walking, speech, Stop and draft handling during inference, then controlled rollback and profile integrity. A successful hosted job cannot approve release.
