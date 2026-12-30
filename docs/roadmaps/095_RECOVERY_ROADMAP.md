# MIA 0.9.6 · Base Ally recovery · 23 December 2026

**Management hold. Feature freeze remains in force.** Use branch `mia/095-performance-recovery`. [Application c70d1451fb8079f16a392be9735d75e812278f58](https://github.com/BitsTested/Mia/commit/c70d1451fb8079f16a392be9735d75e812278f58) is the review build. The public update remains 0.9.5. Follow the [recovery roadmap](096_RECOVERY_ROADMAP.md), [worker handoff](096_WORKER_TO_MANAGER_HANDOFF.md), [validation](096_VALIDATION.md) and [controlled test procedure](096_PHYSICAL_PROTOCOL.md). Keep prior failures and approved work intact.

Hosted reconstruction of the 1,974-token failure took 180.173 seconds on stock and 13.153 seconds on the corrective route. The paired composite had 105 full passes in 168 neural prompts. The released 0.9.5 app upgraded and restored using controlled delivery. Open issues include unsafe advice after a correction, missing premises in longer sessions, critical transcription errors, display stalls and physical Radeon placement. Start with the [failed safety experiment](evidence/096/conversations/safety/README.md). No owner hardware result exists for 0.9.6. Publication requires separate authorization.

---

# MIA 0.9.5 · Post-release Ally timeout correction · 18 December 2026

**Feature freeze. Management review only.** Recover `mia/095-performance-recovery` at [application b630d3249595339dc8cf01d2c338c3c4039338bb](https://github.com/BitsTested/Mia/commit/b630d3249595339dc8cf01d2c338c3c4039338bb) and [local QA 28d9e7b30c9b33f520829a3dcec7bf94385373fd](https://github.com/BitsTested/Mia/commit/28d9e7b30c9b33f520829a3dcec7bf94385373fd). Final [Windows and CI evidence](https://github.com/BitsTested/Mia/commit/81fb3535360f30ebcd137f863c16facd0a9e696d) is separate from the executable source. See the [worker handoff](095_ALLY_CORRECTION_WORKER_TO_MANAGER_HANDOFF.md), [validation](095_ALLY_CORRECTION_VALIDATION.md) and [raw measurements](evidence/095-ally-correction/README.md).

The published 0.9.5 on the base Ally discovered Radeon Vulkan but reported 3.77 GiB available before model load. GPU placement remained 0/37. A 2,048 → 8,192 change and 1,974 uncached tokens preceded a 180.032 s timeout. Recovery keeps unrelated personal and device data out of short turns, reuses dialogue history, guards small offload trials and improves first microphone and speech preparation. The final package completed two hosted CPU reproductions in 12.193 s and 7.226 s. Speech review, reasoning errors, physical latency, actual Radeon execution and walking under load remain open. No changes to the installed device, public release, model or art.

**First incomplete objective** — management review of the candidate and authorization of a controlled physical comparison. All ten workflows finished successfully after two job retries. Review [the CI evidence](evidence/095-ally-correction/review/ci.json) before proceeding. The isolated 0.9.4 kit cannot update an installed 0.9.5. In-app delivery needs a separately approved higher version, a rebuilt package and controlled stock 0.9.5 upgrade and rollback. Preserve the public tag.

---

## Earlier checkpoint retained for history

# MIA 0.9.5 · Automatic Radeon startup · 17 December 2026

**Performance freeze.** [MIA 0.9.5](https://github.com/BitsTested/Mia/releases/tag/v0.9.5) is the latest official update. The Director authorized early publication for physical testing. Ally acceptance remains open. Recover `mia/095-performance-recovery` at [application d53717296b456734664fc4b4b40e536d349d085f](https://github.com/BitsTested/Mia/commit/d53717296b456734664fc4b4b40e536d349d085f) and [QA e985a958125d032b5f679fd4c16537c9363bfa10](https://github.com/BitsTested/Mia/commit/e985a958125d032b5f679fd4c16537c9363bfa10). Read the [management handoff](095_VULKAN_WORKER_TO_MANAGER_HANDOFF.md), [technical validation](095_VULKAN_VALIDATION.md) and [packaged launch proof](evidence/095-vulkan/default-launch.json).

The managed base RC73YA requests Vulkan on every fresh launch. Seven packaged worker starts confirmed the real child setting with synthetic firmware. Injected eligible readings produced 16- and 37-layer first requests. No physical Radeon run was available. On restricted Linux the same CPU question changed from a 180.045 s timeout to a 22.625 s completed reply. The warm Spanish reply was incorrect. Hosted Windows requested Vulkan on 19 turns and used CPU throughout. Warm CPU median was 5.571 s with a 10.652 s maximum. Six answers failed review. The eight-thread stress profile remains rejected. All four final workflows passed after one failed Windows attempt.

**Public delivery.** On 17 December 2026, GitHub published release 485504045 with asset 894715589. The stock 0.9.4 desktop found the live release and restarted into 0.9.5 on hosted Linux. Rollback restored the previous source and retained both synthetic profiles and preferences. See the [live update and rollback verification](evidence/095-vulkan/delivery/github-live.json).

**Resume here.** Verify a completed reply with observed Radeon placement on the base Ally. Record runner identity, positive GPU layers, allocation and cold and warm timings on AC and stock 15 W battery. Preserve the fallback reason if the GPU is unavailable. Keep the bilingual failures open. The release did not change approved assets or install anything on the owner's device.

## Earlier checkpoint retained for history

# MIA 0.9.5 · Conversational efficiency · 17 December 2026

**Performance freeze. Public version remains 0.9.4.** Recover `mia/095-performance-recovery` from [application 4dcce571ae508c9ecae470feed5c1192f85b580e](https://github.com/BitsTested/Mia/commit/4dcce571ae508c9ecae470feed5c1192f85b580e) and [QA 32690e7a745298be9458a35e831453ced331c8b6](https://github.com/BitsTested/Mia/commit/32690e7a745298be9458a35e831453ced331c8b6). Start with the [worker handoff](095_EFFICIENCY_WORKER_TO_MANAGER_HANDOFF.md), [validation](095_EFFICIENCY_VALIDATION.md) and [actual answers](095_EFFICIENCY_RESULTS.md).

The ten-turn Linux CPU comparison improved from 23.874 to 13.360 s warm median. In four final sessions the 26 warm turns had median 12.843 s, p95 18.159 s and maximum 21.547 s. Six of 30 answers failed semantic review. Hosted Windows CPU had an 18-turn warm median of 10.411 s and maximum 19.938 s. Six of 19 answers failed review. All ten GitHub workflows passed. A separate eight-thread allocation probe timed out at 80.424 s. A longer evidence request on Linux took 110.540 s. No physical 0.9.5 performance acceptance.

**Resume here.** Review the contradictory heat-transfer and buoyancy answers, then test whether a general correction also respects excluded resources in fresh bilingual conversations without expanding ordinary prompts. Preserve all earlier evidence and the existing model, profiles, voice options and approved art. The verified application ZIP SHA-256 starts `e2dec697d2ce`. Draft 485504045 still contains an older package. No physical 0.9.5 or public delivery acceptance, release or merge.

## Earlier checkpoint retained for history

# MIA 0.9.5 · Context and speech verification · 17 December 2026

**Feature freeze active.** Recover `mia/095-performance-recovery` at application [`177011709e95f71aef0cbd293f74c00b72cb920e`](https://github.com/BitsTested/Mia/commit/177011709e95f71aef0cbd293f74c00b72cb920e) and QA [`7fb7fffb74626e36eae2572c1b8610dca2a8b8b7`](https://github.com/BitsTested/Mia/commit/7fb7fffb74626e36eae2572c1b8610dca2a8b8b7). Read the [management handoff](095_FOLLOWUP_WORKER_TO_MANAGER_HANDOFF.md), [validation and physical procedure](095_FOLLOWUP_VALIDATION.md) and [complete model replies](095_FOLLOWUP_RESULTS.md).

**Delivery held.** Public version 0.9.4 remains current. Draft 485504045 is the previous build. The new controlled Windows and Linux package passed verification and rollback. Its SHA-256 starts `c122acb845b3`. Do not promote the earlier draft as this candidate. Further management review and physical base-Ally validation remain open.

**Recovery priority.** On hosted Linux the matched warm median fell from 29.326 s to 10.603 s and two 180 s timeouts cleared. Across four final sessions the 24 warm turns ranged up to 37.355 s. The native Spanish greeting dropped from 155.739 to 17.721 s. First address inconsistent explanations and constraint retention on unseen bilingual follow-ups. Keep explicit transcript review, CPU fallback, the pinned model and approved artwork. Do not repeat previously accepted sweeps.

## Earlier checkpoint retained for history

# 0.9.5 · Performance and reliability refinement · December 16, 2026

**Update status.** The verified 0.9.5 package is in a GitHub draft. The owner has requested a public playtest. Separate management clearance remains outstanding. The public channel still offers 0.9.4.

**The feature freeze remains active.** Work on `mia/095-performance-recovery`. The exact application source is [1a6a5d02a9eefea1ac3b3a70cbaa2b231f0ceaee](https://github.com/BitsTested/Mia/commit/1a6a5d02a9eefea1ac3b3a70cbaa2b231f0ceaee). Evidence and handoff commits follow the source and are outside the application archive.

Read the [new handoff](095_REFINEMENT_WORKER_TO_MANAGER_HANDOFF.md), [measurements](095_REFINEMENT_VALIDATION.md), [complete answers](095_REFINEMENT_RESULTS.md) and [workflow ledger](evidence/095-refinement/ci.json). The local grammar and context changes addressed two observed three-minute timeouts. GPU offload on the physical machine remains unknown. The latest Linux sample had ten warm conversations, a 16.490 s median and a 32.019 s maximum. Only four of twelve answers fully passed strict review. Keep the archived semantic, speech and desktop failures, and never claim a broad reliability pass from these samples.

## Next technical objective

Recover the long-session failure on the changed Spanish comparison. Verify the raw completion reason and check why the model loses the changed condition or runs out of budget. Require a coherent explanation across unseen English and Spanish topics, retained corrections, no discarded private constraints, no invented visual access, no automatic retry and no exposure of rejected text. The discarded longer comparison prompts are documented. Keep the current Qwen digest, safety limits and artwork. The secondary issue is meaningful transcription errors on short or noisy speech. Preserve explicit confirmation.

## Bounded base Ally examination

Use the stock base RC73YA with Ryzen Z2 A and 16 GB shared memory. Do not alter firmware, drivers or system power plans. Keep the normal 15 W battery setting and repeat on external power. Stop the condition on a 60 s reply, unavailable engine, crash, repeated reloads or critical memory pressure. Cancel, preserve the redacted diagnostics and do not retry the stall blindly.

1. Check the [delivery status](095_REFINEMENT_WORKER_TO_MANAGER_HANDOFF.md) before any test. For an authorized live playtest use 0.9.4 **Check updates**, confirm the version, wait for automatic restart and confirm the shortcut still opens 0.9.5. Never use the generated source ZIP as the app. For isolated QA use the matched kit with synthetic profiles. Never replace real user data to run a fixture.
2. In **Inference performance** select **Mark diagnostic window**. Record available memory before loading and once resident. Ask a cold greeting, a fresh ordinary question, a correction and a follow-up after switching languages. Include a short confirmed microphone turn and an explanation that changes a condition. Record actual completion, first visible text, audio readiness, first sound, keyboard latency, walking and Stop. Check the answers in addition to the counters.
3. Only with eligible headroom, run **Run local comparison (experimental)** once per power condition. It compares matched synthetic prompts with CPU, 16-layer and 37-layer requests at four threads, 4096 context and 512 batch. Skip blocked arms. Full offload is ineligible on battery. Record exact backend, positive GPU memory, device, observed layer count, model digest and generation. A request flag is insufficient. The automatic AC full allocation can use two CPU threads. Keep that separate from the controlled comparison.
4. Save the report with **Save diagnostics report…** for each condition. Record battery and thermal evidence when available. Compare full replies with the ordinary 5–10 s goal, complex 15–30 s goal, reliable ordinary completion below 60 s and offline recall below 1 s. No recurring 180 s timeouts. Keep failures in all denominators.
5. Verify two profiles, offline restart, a real suspend and wake, and a battery-to-AC transition. Check dated recall, typed drafts, speech confirmation, replay, voice preferences and cancellation without duplicate answers. Verify rollback on an isolated installation and recheck the records. For recovery use **Settings → Restore previous version**. Stop and report mismatches before proceeding.

The following December 16 records are earlier recovery history.

---

# MIA 0.9.5 performance recovery · December 16, 2026

**Engineering review only. Keep the feature freeze.** Follow the [Director’s mandate](095_PERFORMANCE_RECOVERY_MANDATE.md). Development lives on `mia/095-performance-recovery` from `30d58bbf9fa74e37be6ce1b0a3305decdb5be370`. Package input is `cfdbfedbd9b5b95c27ff8996d631d9b0b30e71ba`. Documentation commits after that checkpoint are outside the package. Keep the release channel unchanged. No merge, tag, publication or owner installation is authorized here.

## What happened on the base Ally

The [physical 0.9.4 record](evidence/094/ally/physical-diagnostic-summary-2026-12-16.json) shows an owned Ollama 0.15.6 on external power. It ran four CPU threads, context 8192, batch 512, 0 of 37 layers offloaded and zero GPU bytes. At the recorded instant 1.17 GiB of 9.70 GiB OS-visible RAM was available and the model allocation was 3.82 GiB. The [older physical record](094_RECOVERY_ROADMAP.md) already showed 117.504 seconds spent on prefill for one 123.554-second response.

The managed startup path disabled Vulkan. The desktop selected zero GPU layers and automatic admission was absent. The 0.9.4 sample therefore cannot tell us whether a Vulkan driver could enumerate the Radeon. The first timeout had 1,857 uncached tokens. Prompt text was intentionally absent. The exact route, paging, power throttling and other causes of either 180.086 or 183.174 second wait remain unknown.

## Changes to carry forward

1. A whole greeting goes to the pinned conversational model without database retrieval or a device snapshot. Learning-objective requests still inspect real learning state. Separate typed and reviewed voice input, sensor checks, saved evidence, corrections, special tasks and explicit formats keep their respective safeguards.
2. Ordinary desktop dialogue retains the relevant subject and complete recent exchanges. New independent public subjects can drop unrelated dialogue. Intact short exchanges use native user and assistant roles. Longer or uncertain histories keep speaker-labelled records. A switch reinforces the current language after the prior exchange. Comprehensive evidence remains available when required. The implementation changes the request, never a saved record.
3. The managed Windows base Ally requests Vulkan discovery before launch. A separate decision immediately before a neural request checks ownership, model, power, available RAM and observed placement. No change to the application model, default quantization, Windows power, system environment, drivers, firmware, artwork or user databases. [Ollama’s release source](https://github.com/ollama/ollama/blob/v0.15.6/discover/runner.go) documents the Vulkan switch and duplicate-device filtering. Its [compute log](https://github.com/ollama/ollama/blob/v0.15.6/discover/types.go) distinguishes integrated devices. Diagnostics preserve bounded counts and reasons, without hardware identifiers or prompts.
4. An explicit comparison releases only the one verified owned pinned allocation between arms under the runtime and model gates. It observes the actual unloaded inventory and free RAM. Never add a resident allocation back to the free counter. On Windows wait on the private job’s process handles at shutdown so the next run or rollback can reuse the runtime.
5. Use [validation and actual answers](095_VALIDATION.md), the [handoff](095_WORKER_TO_MANAGER_HANDOFF.md) and [raw measurements](evidence/095/measurements.json). Keep the earlier failures attached. Mechanical completion, semantic relevance and release acceptance have separate decisions.

## Conditional physical examination

This is a plan for management approval. Hold the single owner session while relevant engineering failures are open. Never publish an intermediate release for testing. The published 0.9.4 client will continue to see only the existing release channel. The isolated rehearsal redirects release delivery inside a disposable test copy.

- Verify the review kit against the [exact source, application and bridge digests](evidence/095/linux/package.json). Use the isolated 0.9.4 baseline, two synthetic profiles and controlled delivery. Check update, confirmation, restart, displayed version, existing cache reuse, saved color, preferences and audio selections. The operator should never have to configure a model, shell variable or backend.
- Start on the normal base Z2 A at the owner’s 15 W battery setting, then use external power. Keep background workload comparable. Record available RAM before the first request and when resident. In **Inference performance** use **Mark diagnostic window** and **Save diagnostics report…** for each condition. Record a cold greeting, a fresh English everyday question, a correction, a Spanish follow-up, a short confirmed microphone input and a bilingual recall after reopening. Keep answers for private human review separately. Record real audio onset, keyboard lag, walking, Stop and replay. If one reply reaches 60 seconds, cancel, preserve the diagnostics and end that condition. Never wait out another three-minute failure.
- If headroom allows, use **Run local comparison (experimental)** once in each condition. CPU, 16-layer and 37-layer trials use the same short synthetic requests, four threads, 4096 context and 512 batch. These isolate placement and reload effects. Full offload stays ineligible on battery. A skipped arm is a result. Never bypass the guard or clear owner data to force a sample. Require a verified owner, single matching digest, loaded Vulkan weights, discovered Radeon, actual layer count and positive GPU bytes. Record physical GPU activity, thermal and battery evidence separately where available. Unknown utilization stays unknown.
- Compare confirmed cold and warm generation, first text, prefill, decoding, queue time, first playback readiness and full visible answer. Keep failed and rejected attempts. Check for zero recurring timeouts, ordinary turns under 60 seconds, the preferred 5–15 seconds, local recall under one second and correct answers in both languages. A short placement probe cannot establish conversational reliability.
- Reopen offline. Verify both profiles, memory, keyboard, voice, replay speed and settings. Use **Restore previous version**, confirm rollback to 0.9.4 and recheck the synthetic records. Return the redacted export and any failure to management. Only a subsequent explicit Director authorization can open publication.
