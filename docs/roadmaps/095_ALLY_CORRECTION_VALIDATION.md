# MIA 0.9.5 | Corrective build after the physical timeout

18 December 2026 · `mia/095-performance-recovery` · [packaged source](https://github.com/BitsTested/Mia/commit/b630d3249595339dc8cf01d2c338c3c4039338bb) · [evidence index](evidence/095-ally-correction/README.md)

**Disposition — management review only.** On the hosted CPU the released app reproduced both follow-up stalls and the candidate completed both. The owner measurements cover the published build. The candidate has no physical results. The same-version candidate cannot reach that installation through normal update discovery. Keep publication, installation and release acceptance on hold.

## What the actual Ally establishes

[Selected physical counters](evidence/095-ally-correction/physical-counters.json) come from two voice turns on the base Z2 A running managed Ollama 0.15.6 and the pinned Qwen3 4B Q4_K_M model. There is no recording, transcript or prompt text. The questions below are independent synthetic examples. No private diagnostic file was committed.

| Owner measurement on the published app | First generation | Second generation |
| --- | ---: | ---: |
| Route | dialogue | matched_evidence |
| Free physical memory before request | 3.77 GiB | 1.75 GiB |
| Context and runner generation | 2,048 · 1 | 8,192 · 2 |
| Model allocation | 3,193,119,744 B | 4,105,380,864 B at export |
| User input | 20 B | 69 B |
| Total message content | 243 B | 9,613 B |
| System instructions | 223 B | 5,094 B |
| Remaining prompt tokens in runner log | 63 | 1,974 |
| Retained tokens | 0 | 0 |
| Output allowance | 256 | 256 |
| First HTTP text | 6.420 s | None |
| Model call | 7.917 s | Timed out at 180.032 s |
| Speech recognition decode and setup | 1.377 s | 1.380 s |
| Reply to playback-ready | 5.877 s | None |

Discovery worked. There was one integrated Radeon adapter and a Vulkan-enabled owned launch. Both requests selected CPU with zero requested layers under the memory policy. The final snapshot shows zero of 37 offloaded, no GPU bytes, four threads and batch 512. The second request has no successful post-request sample. The later snapshot cannot establish that inference completed.

The app spent 2.253 ms on retrieval and 9.741 ms building the second request. The costly change came after retrieval. An evidence match could disqualify the compact dialogue path and send the comprehensive prompt. The diagnostic attributes 3,218 B to environment, 235 B to identity, 247 B to personality, 341 B to retrieval and 105 B to history. The larger context required a different runner, with 912,261,120 more bytes allocated and no retained prompt tokens. The remaining count means attempted work. Actual tokens evaluated on the failed request, the precise triggering match, paging and the reason Windows exposed 9.70 GiB of physical memory are unknown.

First-turn speech model initialization took 2.496 s. Audio preprocessing took 2.554 s cold and 19.636 ms on the next turn. Dora verification took 503.044 ms, synthesis 5,367.206 ms and mouth cues 6.023 ms. Including capture, review and confirmation, the first reply reached playback readiness after 25.750 s. Audible onset was unobserved.

## Corrective implementation

- Ordinary short desktop questions retain relevant testimony and conversation turns. A category word alone no longer selects the user's favorite, a pet-naming request no longer requires the person's name, and a question about free time no longer needs the system clock. Identity fields are selected by subject. The fallback for a bounded local question selects relevant observations and keeps attribution, uncertainty and MIA's bilingual character instructions.
- Deterministic recall still runs first. Dedicated file, structured output, reasoning and grounding routes remain available. Explicit JSON comparisons can use focused evidence and still grow to 4,096. Long requests and unfamiliar evidence schemas retain their prior handling. The existing context bound includes the complete reply allowance. Long inputs in regression still receive 8,192 and a 512-token output allowance. The 180-second transport ceiling, model, quantization, runtime, database and visual assets are unchanged.
- [Payload audit](evidence/095-ally-correction/prompt-audit.json) used the reported occupied-memory counters and a synthetic profile. Of 18 independent questions, one was local in both apps. The released build selected 8,192 for 14 of 17 neural requests. All 17 selected 2,048 on the candidate. Tests retained the cat's name for a cat question, the operator's name for recall, battery observations on request and persona evidence. These payload checks used a stubbed response. [Earlier route controls](evidence/095-ally-correction/payload-controls.json) and [new regression cases](../../tests/test_physical_095.py) are separate.
- The microphone uses the same centered anti-alias filter for 32, 48, 96 and 192 kHz mono inputs without loading scipy.signal at the first recording. Other ratios keep the established converter. An unsupported automatic language winner can use a supported alternative for the existing one retry if its probability is at least 0.10 and twice the other supported score. Missing, malformed and weak evidence retain the previous-language retry. Review remains mandatory with zero confidence on retried speech. A wholly non-Latin transcript labeled English or Spanish is rejected before repair or storage. Accented Latin, mixed names and digits remain reviewable.
- Dora's cold worker can import installed offline libraries while the parent hashes both assets. It receives no text and opens no model until verification succeeds. Cancellation and bad bytes close the waiting child. Sequential recovery is distinct from the optional overlapping path. No additional model or playback worker runs alongside a resident voice.

## Recheck after the first corrective package

Two further defects were reproduced during verification of the initial 5a797d9 package and its successor. All intermediate measurements below remain available for audit.

1. “How does human memory work?” selected the test device and an unrelated job in a library. “Do I have enough memory to run a game?” selected a bike and cat on “I have” without identifying a request for a device reading. Commit [5d3b59c](https://github.com/BitsTested/Mia/commit/5d3b59cf9ea791a96722c0f115867484a260915e) separated topics from local status requests and distinguished occupations from the verb “work”. It retained relevant profile records for direct questions.
2. Removing the last irrelevant item still left recent turns wrapped as reference JSON and changed the system prompt. In a separate live exchange that included a concurrent desktop test, the second input needed 208 uncached tokens. The model used all 256 output tokens in 61.947 s. MIA withheld the truncated answer. This was an output failure with a successful HTTP transport. It was not the original 180-second failure.
3. Final source [b630d32](https://github.com/BitsTested/Mia/commit/b630d3249595339dc8cf01d2c338c3c4039338bb) uses the existing ordinary dialogue path when only recent unverified turns remain after filtering. It keeps all history safety checks. Explicit bilingual read-aloud capability questions keep the observations they require. A failing Spanish capability test surfaced in the first local revision and passed unchanged after this fix. A separate English check now verifies the same behavior.

[Expanded payload audit](evidence/095-ally-correction/review/requests.json) · [Replay fixture](evidence/095-ally-correction/review/request-audit.py.txt)

| Identical 34 independent questions | 2,048 | 4,096 | 8,192 | Local |
| --- | ---: | ---: | ---: | ---: |
| Published 0.9.5 | 5 | 0 | 28 | 1 |
| 5a797d9 | 31 | 2 | 0 | 1 |
| 5d3b59c | 33 | 0 | 0 | 1 |
| b630d32 | 33 | 0 | 0 | 1 |

On the same short prior history, the human-memory question's message content shrank from 9,533 B through 1,633 and 947 B to **299 B**. Both personal retrieval and environment were zero on that question. The game-capacity question included the host reading and zero retrieval. Direct requests for the user's workplace and device time kept their source evidence. These are request observations with a stubbed HTTP reply.

[Live follow-up](evidence/095-ally-correction/review/turns.json). After “I want to learn new things.” the revised request used 16 uncached tokens and retained 98 of 114. The same output allowance remained available. The isolated run of the changed source returned in 6.778 s with 44 generated tokens.

> Human memory works by storing information in different brain regions, with the hippocampus playing a key role in forming new memories. Information is first processed in the sensory cortex, then encoded and stored through repetition and emotional connection.

This is a useful outline with an overly linear description. Repetition and emotion can help, but neither is required. The next question “¿Cómo puedo recordar mejor lo que leo?” completed in 21.853 s on the same runner.

> Puedes recordar mejor lo que lees usando técnicas como resumir en tus propias palabras, hacer preguntas sobre lo que leíste y relacionarlo con algo que ya conoces. También ayuda leer en voz alta o escribirlo en un cuaderno.

The Spanish answer addressed the request with actionable reading strategies. The earlier and later runs differed in competing load and output length. The log establishes reuse and completion. The difference in load prevents attribution of a speedup factor.

## Matched CPU comparison on the final archive

[Published runs and earlier package](evidence/095-ally-correction/hosted-turns.json) · [Final responses and runner counters](evidence/095-ally-correction/review/turns.json) · [Reproduction](evidence/095-ally-correction/README.md)

Linux AMD EPYC 9V74, two-vCPU quota, 8 GiB cgroup, hosted CPU execution with real Ollama 0.15.6 and the pinned model. Only the policy inputs represent the Ally. Each session started unloaded. Each second request followed the actual first answer in a newly seeded synthetic profile. Wall time goes through the completed desktop-session response, excluding voice. The release was checked against its public SHA-256 and the changed package was run from the verified projection. No generated response cache or scripted replacement was used.

| Session and input | Published | Candidate | Content bytes before → after | Uncached before → after | First HTTP text on candidate |
| --- | ---: | ---: | ---: | ---: | ---: |
| English cold · I like quiet places. | 13.780 s | 18.382 s | 243 → 243 | 63 → 63 | 13.344 s |
| Could you help me choose a color for a poster about a music festival? | Timeout 180.136 s | 12.193 s | 9,377 → 477 | 1,874 → 25 | 2.267 s |
| Spanish cold · Me gusta descansar. | 13.093 s | 10.073 s | 264 → 264 | 69 → 69 | 7.715 s |
| ¿Me ayudas a elegir un libro para leer en el tren este fin de semana? | Timeout 180.218 s | 7.226 s | 9,196 → 402 | 1,843 → 29 | 2.856 s |

The matched follow-up median went from 180.177 s including two failures to 9.710 s with two completions. Candidate p95 and maximum were 12.193 s for these two samples. Each released follow-up started another runner at 8,192. Neither candidate follow-up did. The earlier 5a797d9 package took 11.598 s and 6.504 s. Outputs were identical to the final archive on this bank. The candidate reused 95 of 120 and 85 of 114 prompt tokens according to the actual runner. Both runs preserved 256 tokens for output. Cold English was 4.602 s slower. No general cold-start improvement is established.

**English poster answer** — “Sure! For a music festival poster, try vibrant colors like electric blue, neon green, or bold orange—they convey energy and excitement. If you want something more relaxed, soft pastels like mint or lavender could work well. Let me know the vibe you're going for, and I can refine it further.” Relevant, slightly verbose, independent of the synthetic user's favorite.

**Spanish train answer** — “Claro, ¿te interesa algo de aventuras, misterio o algo más relajante como una historia de vida?” Relevant clarification. It did not name a book.

In a separate mixed-language session the first answer recommended white on dark brick and then cautioned against very light colors. That inconsistency is a semantic failure. The Spanish correction to a white wall and subsequent English black-ink constraint were handled correctly in 14.456 and 17.912 s. Across all three sessions the three cold calls had a median of 12.248 s and p95/max of 18.382 s. The four subsequent neural calls had a median of 13.325 s and p95/max of 17.912 s. Zero of seven timed out. Nearest-rank p95 on these small groups is the maximum. The separate saved-color lookup took 2 ms without inference. These counts cannot prove reliable sub-60-second physical operation.

## Shared memory and actual execution

**The reported battery state still selects CPU.** The OS reported 9.70 GiB visible on this 16 GB device. Only 3.77 GiB was available before loading and 1.11 GiB after generation. A four-layer placement does not remove the remaining weights, cache and buffers from shared RAM. Even allocating 2.95 GiB would leave about 0.82 GiB before other transient demand. The 3.5 GiB battery reserve alone exceeds that remainder. Treat reported availability as authoritative. Do not assume that a BIOS reservation, Windows, the app or the driver accounts for the whole gap.

| Managed comparison | Context / batch / CPU threads | Minimum free physical memory before cold start, AC / battery | Status |
| --- | --- | --- | --- |
| CPU under constrained memory | 2,048 / 128 / 4 | No GPU allocation | Small comparison control. Ordinary app retains its own CPU settings. |
| Four of 37 GPU layers | 2,048 / 128 / 4 | 5.625 / 6.625 GiB | Only inside the existing controlled comparison when ordinary compact hybrid is ineligible. Never auto-selected. |
| Sixteen of 37 GPU layers | 2,048 / 512 / 4 | 5.75 / 6.75 GiB | Existing compact policy retained. |
| Full eligible placement | 4,096 / 512 / 4 | 8 GiB / excluded | Existing AC policy and all other gates retained. |

The controlled comparison budgets 3.125 GiB for the whole model plus 2.5 GiB on AC or 3.5 GiB on battery for other activity. Cold commit headroom must also be at least 6 or 7 GiB respectively. Battery must be at least 35%. It checks the pinned model, managed ownership, requested Vulkan, one integrated hardware Radeon, power and memory. The CPU control runs first. No second arm is attempted if ineligible or the control fails. The new arm requires measured Vulkan placement, GPU bytes, the expected count out of 37 layers, consistent runner, thread, batch and context, and post-load reserve. Pressure, software devices, wrong backend and power transitions invalidate the trial. No new calibration runs at startup or during ordinary conversations.

The [one-token Linux probe](evidence/095-ally-correction/allocation.json) used four threads on two hosted vCPUs with Flash Attention disabled. CPU used 3,152,749,568 B at batch 128 in 43.812 s. A four-layer Mesa llvmpipe run exceeded its 95 s probe limit. A second dedicated server with a primed driver cache reported 4/37, 337,867,776 B attributed to the software device and 3,162,449,920 B total in 63.333 s. This is an allocation experiment only. Software Vulkan is excluded from the hardware policy. See [previous 16- and 37-layer controls](evidence/095-vulkan/software.json). No Radeon performance benefit is established.

## Initial Windows control on 5a797d9

[Workflow](https://github.com/BitsTested/Mia/actions/runs/50324706465) · [Windows answers, assessments, runtime and allocation records](evidence/095-ally-correction/windows.json) · [Raw runtime artifact](https://github.com/BitsTested/Mia/actions/runs/50324706465/artifacts/17240311758)

Windows reported four logical CPUs and about 16 GiB visible. Only the base Ally identity was simulated. Discovery found no Radeon. Both GPU comparison arms were blocked. All 19 actual desktop-session turns used CPU, runner generation 11, 0/37, zero GPU bytes, 4,096 context, batch 512 and four threads. They all ended with a model stop. None were deterministic or timed out.

| Identical Windows test bank, different hosted runs | First unloaded | 18 resident median | Resident p95 / max |
| --- | ---: | ---: | ---: |
| [Published source](evidence/095-vulkan/windows/native.json) | 4.941 s | 5.571 s | 10.652 s |
| Corrective source | 6.362 s | 6.678 s | 12.447 s |

This bank ran slower on this host. Every prompt and answer matched the previous transcript exactly. The [prior assessment](095_EFFICIENCY_RESULTS.md#windows-cpu--managed-desktop-session--4dcce57) stands at **7 passes, 6 partials and 6 failures**. Failures include the two-hour sunlight assumption, watering while absent, refrigeration for bread texture, adding unavailable ingredients, suggesting a spoon after exclusion and predicting the outcome with unknown covers. The mixed-language Linux contradiction is an additional concern. The correction addresses prompt selection, not the underlying model's reasoning ceiling.

The separate hosted CPU one-token tests measured **3,193,119,744 B at 2,048** and **4,105,380,864 B at 8,192**. Both values match the physical snapshots. The respective cold probes took 0.959 and 1.099 s. Changing only the 8,192 batch to 256 saved 43,515,904 B. Eight requested threads took 79.262 s cold and 64.353 s warm on four logical CPUs. Retain the four-thread control. These probes isolate allocation. They do not reproduce the owner's questions or prove that context alone caused the timeout.

## Microphone, recognition and speech preparation

All six non-routing implementation modules are byte-identical between the first packaged controls and b630d32, including the three speech modules. The final archive also ran the end-to-end speech check below.

[Short clips](evidence/095-ally-correction/asr-short.json) · [Controls and discarded alternatives](evidence/095-ally-correction/asr-controls.json) · [Worker measurements](evidence/095-ally-correction/voice-worker.json) · [Experimental settings](evidence/095-ally-correction/voice-experiments.json)

The owner export does not say which words were spoken, which words were wrong or which capture rate was negotiated. Tests used real local multilingual Whisper base int8 with two CPU threads and identical prerecorded audio through the application. Exact matches are normalized. A wrong refusal counts as missing all words.

| Recognition test | Published exact → candidate | Word edits before → after / reference words |
| --- | ---: | ---: |
| Ten difficult clips with a switch after an unsupported detector winner | 0 → 4 | 35 → 22 / 25 |
| Same ten clips with the prior language already correct | 5 → 5 | 10 → 12 / 25 |
| Sixteen separate short or rapid synthetic phrases | 4 → 4 | 33 → 30 / 54 |
| Fifteen synthetic controls | 9 → 9 | 11 → 11 / 65 |
| Seven OpenSLR 75 Venezuelan read-speech controls | 4 → 4 | 6 → 6 / 67 |

The selected switching challenge had median review latency of about 1.98 → 1.91 s and maximum 6.42 → 3.46 s. “No quiero” was previously heard as “Nokia”, and “Sorry” as “Salud”. Both now matched, as did “Uno más” and “No sé nada”. “My name is April” still ended in “Apro”. “Voy para allá” still produced unrelated English after a switch. With Spanish already active, “Sí, de una” worsened from an incorrect Spanish phrase to letters. “Necesito tu ayuda” had previously returned Thai, now blocked and still counted as a miss. Venezuelan control WER was 8.96% in both versions, with digit formatting and actual omissions or substitutions. The small read-speech control cannot establish conversational accuracy.

The [final synthetic workflow](evidence/095-ally-correction/review/speech-ci.json) passed seven required cases and failed four exploratory cases. No auto-send or new correction dictionary was added. Spectral processing increased errors to 16/65. A longer onset guard yielded 10/65 but introduced unrelated offensive wording. Forced single-language decoding also harmed switches. All three experiments were excluded.

For identical three-second 48 kHz microphone buffers in fresh processes, first preprocessing changed from 794.419 and 905.756 ms to 2.349 and 2.346 ms. Peak additional memory was about 53 MiB versus about 1 MiB. The maximum absolute sample difference at 48 kHz was 7.45 × 10⁻⁸. Other capture rates are covered by tolerance tests. The improvement depends on the physical input format.

Two four-sentence runs per build used the same verified two-thread Dora worker on Linux. Cold preparation median changed **3.063 → 2.435 s**. Six warm preparations had a slightly worse median **0.865 → 0.950 s**, with maxima 1.540 → 1.470 s. Observed peak worker memory rose from about 482 to 492 MiB. Claude also synthesized local Spanish audio. Graph, arena and single-thread alternatives gave inconsistent time or memory results and were excluded. No speech rate or voice weights changed.

### Actual spoken-input pipeline through WAV and mouth cues

[Released and intermediate](evidence/095-ally-correction/voice-pipeline.json) · [Final timings and answers](evidence/095-ally-correction/review/speech.json). Same 48 kHz buffers, Whisper, Qwen and Dora, at 1×. Real desktop session, simulated capture delivery, immediate test confirmation only on matching words and a substitute playback sink. Total starts when the recording is available. It excludes speaking time and human confirmation delay. HTTP first text and prefill are within the model call. First audible sound is unknown.

| Input | Published ready | Candidate ready | To review | Prefill | First HTTP text | Confirmation to reply | Reply to audio ready |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Cold · How are you doing? | 22.785 s | 17.811 s | 2.393 | 5.456 | 9.179 | 12.220 | 3.198 |
| Warm · ¿Puedes ayudarme a meditar? | 24.593 s | 20.240 s | 1.461 | 4.819 | 4.931 | 13.080 | 5.699 |
| Warm · Is it raining? | 20.718 s | 18.465 s | 1.335 | 8.123 | 8.364 | 13.181 | 3.948 |

The answers matched in all three builds. The meditation guidance was on topic and the weather answer declined to invent a local observation. In the first candidate, the last turn ran 0.838 s slower than the published app. Across the three mixed cold and warm examples, median was 22.785 → 21.232 → 18.465 s and p95/max 24.593 → 21.556 → 20.240 s. These are single runs of each phrase. Scheduling and loading variance affect timings. Neither physical speech accuracy nor the 15-second goal is established.

## Regression and stability

- [Latest native Linux run](evidence/095-ally-correction/review/linux-native.txt) used a real Tk desktop with Xvfb. It covered speech ordering and cancellation, keyboard and draft handling, animation loops, approved exercises, rollback and window scaling. The missing system xvfb-run wrapper was replaced with the existing isolated Xvfb executable. No system install was needed.
- 121 focused 0.9.5 checks passed. Full local Linux with numerical speech libraries ran 727, passed 726 and skipped the Windows Job Object case. Browser core passed 11/11.
- [Prior failure and recovery](evidence/095-ally-correction/regression.json). The first revision played the prefix only after a simulated tail failure on both platforms. Separating the verified sequential retry from warm-only overlap corrected this without changing the expected audio. See [first native run](https://github.com/BitsTested/Mia/actions/runs/50323584721), [first Windows recovery](https://github.com/BitsTested/Mia/actions/runs/50323584622) and [corrected desktop](https://github.com/BitsTested/Mia/actions/runs/50324707448). An earlier Windows OS proxy reached its job limit after its tests and upload. Retrying only the cancelled job completed [that proxy workflow](https://github.com/BitsTested/Mia/actions/runs/50324706264).
- [Offline endurance](evidence/095-ally-correction/endurance.json) used real SQLite, twelve reopens and synthetic capture and transport. It ran 288 listens, 72 discards, 24 stale invalidations and 768 simulated dispatches. All 192 bilingual local memory recalls avoided inference, median 1.915 ms, p95 3.354 ms and maximum 11.813 ms. Retained session history never exceeded 24 turns. At the sampled endpoints four descriptors and one Python thread remained. Live traced allocations rose from 171,633 to 213,260 B. This does not exclude a long-run native leak.
- The [actual voice workflow](https://github.com/BitsTested/Mia/actions/runs/50324706482) passed four installed-voice checks and six audition checks on the identical speech code. [Samples for management](https://github.com/BitsTested/Mia/actions/runs/50324706482/artifacts/17239327045). Physical microphone, speaker onset, Stop during playback, mouth timing and Venezuelan listening acceptance remain open.

## Distribution controls

[Controlled transaction and verification](evidence/095-ally-correction/review/delivery.json) · [Comparison against the downloaded public application](evidence/095-ally-correction/review/live-diff.json)

| Item | Management candidate |
| --- | --- |
| Development source | b630d3249595339dc8cf01d2c338c3c4039338bb |
| Version and canonical projection | 0.9.5 · 499da21c224b70ff5b6999dc422f751de8401bff |
| Projection tree | 29bc8f0b50327685a358e87c825849d8f709cca4 |
| Application | 24,749,131 B compressed, 27,410,279 B expanded · SHA-256 d0673ab8540b3395e8357449cb78811091e66674b4f4d2d78055cf8987a7761c |
| Controlled legacy bridge | d4debe3f6941c0b19f87543187842b0cc3ac3040 |
| Bridge ZIP | 132,275 B · SHA-256 f35ebb84da7f7b132f337c9eef87f409657f2c6c23c42beb0ff8fd8442528892 |

The public 0.9.5 application was retrieved and verified against its GitHub digest. All 254 file names remained the same. The only differences are eight Python modules. All 50 sprite files match the published bytes. The canonical builder verified Git blobs and modes against the projection. The updater's existing limits remain 40 MiB downloaded and 100 MiB expanded. Models and runtime dependencies remain in the coordinated verified dependency path.

The controlled stock 0.9.4 desktop test used fixture metadata, the existing Check for Updates action, confirmation, real preflight imports, candidate restart, rollback, old launcher reopen and old source verification. Two synthetic profiles, settings, model fixture and a local file survived. This kit exercises an isolated 0.9.4 installation. The actual released 0.9.5 discovery code declined a synthetic inventory with the same version. Do not repoint v0.9.5, silently replace its assets, bypass version checks or instruct the owner to install this kit. Delivering a correction through the installed app requires a separately approved higher version and a new controlled upgrade and rollback from 0.9.5.

## Animation under contention

[Missed observation](evidence/095-ally-correction/review/timing-failure.json) · [Callback and poll trace](evidence/095-ally-correction/review/animation.json) · [Tk observer](evidence/095-ally-correction/review/tick-observer.py.txt)

The intermediate 5d3b59c Linux desktop smoke test happened to run alongside a separate real Ollama generation on two vCPUs. The 20 ms polling assertion saw right phase 17 followed by 19. The controller recorded 21 actual intervals with one at 99.476 ms. The available trace cannot distinguish a missed poll from a missed visual presentation. The unmodified smoke test passed alone, and it passed again on the final source.

The final ZIP was then tested directly with its native Tk sprite and speaking portrait, with and without a separate real packaged inference session. The observer checked each render callback against both intended frame objects, compared it with 20 ms polls and verified idle after stopping. All 238 phase observations per run, including the starting poses and three wraps per direction, were in order. No image or animation code changed. Actual physical display presentation was not measured.

| While the model generated | Measured intervals | Median | p95 | Maximum |
| --- | ---: | ---: | ---: | ---: |
| Front | 60 | 61.92 ms | 67.93 ms | 76.16 ms |
| Rear | 54 | 81.61 ms | 85.97 ms | 97.34 ms |
| Left | 60 | 61.69 ms | 81.77 ms | 85.82 ms |
| Right | 60 | 61.58 ms | 78.06 ms | 91.26 ms |

The control and load runs both had timing variability. These are application callbacks under Xvfb. The separate CPU session completed in 17.062 s cold, 7.757 s on the human-memory question and 17.936 s on its Spanish follow-up. No additional runner started. Answers matched the isolated revision. Keep a live walking check under microphone and generation load in physical acceptance.

## Windows verification of the management build

[Windows desktop](https://github.com/BitsTested/Mia/actions/runs/50330285896) · [Cognitive tests](https://github.com/BitsTested/Mia/actions/runs/50330285978) · [Job excerpts](evidence/095-ally-correction/review/regression.json) · [Windows delivery evidence](https://github.com/BitsTested/Mia/actions/runs/50330285800/artifacts/17243345078) · [Controlled kit for management](https://github.com/BitsTested/Mia/actions/runs/50330285800/artifacts/17242038572)

Windows 3.12 ran 727 tests with 726 passes and one optional numerical-stack skip. Local Linux covered the numerical test. Linux CI ran 727 twice with two platform or dependency skips each and passed 11 browser checks. Both desktop platforms passed the unmodified native smoke test including the approved four walking clips, exercise controls and voice ordering. The extra managed-runtime job in the desktop workflow was skipped by its workflow condition. The 0.9.5 recovery workflow examines the pinned runtime independently.

Verified the downloaded Windows evidence ZIP against the GitHub artifact digest. The canonical application, projection tree and bridge hashes matched Linux exactly. The [second Windows evidence ZIP](https://github.com/BitsTested/Mia/actions/runs/50330285800/artifacts/17242434292) also matched its GitHub digest. The package, bridge and UI transaction reports matched the first attempt exactly. The alternate ordinary Windows export differed on 155 paths, consistent with earlier line-ending differences. It is excluded. The stock 0.9.4 controlled desktop transaction passed with the same preservation and restart assertions on both systems. The 49,556,132 B test kit contains a baseline and test harness as well as the candidate. It is for isolated management review only. The installer would use the much smaller verified application archive. Actions artifacts can require a signed-in account and expire.

### Preserve the unsuccessful stress checks

- [First Windows attempt](evidence/095-ally-correction/review/windows-first-attempt.json) · [Job 155255827278](https://github.com/BitsTested/Mia/actions/runs/50330285800/job/155255827278). Both ordinary Windows candidate calls had finished, in 12.628 and 14.195 s. The raw server Spanish control reached its output limit. Next the mandatory one-token allocation experiment completed four threads but timed out in the two-second allocation status read during the eight-thread stress profile. This ended the job before its 19-turn sequence. The official dependency, desktop, package and rollback steps had already passed. Keep eight-thread oversubscription rejected. No timeouts or graders changed.
- [First compact memory job](https://github.com/BitsTested/Mia/actions/runs/50330285815/job/155255826791) · [legacy and packaged checks](evidence/095-ally-correction/review/earlier-controls.json). On Ollama 0.12.11 the reference compact evaluation passed 15/16. An explicit two-subject JSON request using the legacy prompt mode, 8,984 B of content and 512 output tokens, timed out after 180.044 s. The prior revision had passed it in 80.464 s. The same job's grounding and held-out reasoning suites passed 7/7 and 12/12. The lean control passed 16/16 in memory. An [unchanged retry](https://github.com/BitsTested/Mia/actions/runs/50330285815/job/155265739771) passed 16/16, 7/7 and 12/12. The same JSON call took 118.671 s. This remains a timeout risk outside the ordinary desktop path.
- The final 0.15.6 application ran an independent check after seeding the same three fictional drink preferences and restarting. “¿Cuál es tu bebida favorita?” produced “espresso” in 19.865 s cold. The two-subject JSON request then produced `{"operator":"hibiscus tea","mia":"espresso"}` in 37.296 s. The app sent 1,442 B with zero environment bytes. It retained 461 B of relevant retrieval and used 310 new tokens. The complete request and reply bound caused a 2,048 → 4,096 reload. This was a deliberate neural memory comparison. Host, preceding history and runtime differed from CI, so the result does not cancel the old failure. Larger and explicitly grounded requests can still reload.
- The five historical four-core [handheld CPU jobs](https://github.com/BitsTested/Mia/actions/runs/50330285762) used Ollama 0.12.11. Each had ten mechanical passes and three review items. Worst total times ranged from 70.776 to 143.742 s. These historical modes remain outside the recommended managed configuration.

## Final hosted Windows results and disposition

[Final application](https://github.com/BitsTested/Mia/commit/b630d3249595339dc8cf01d2c338c3c4039338bb) · [Final evidence commit](https://github.com/BitsTested/Mia/commit/81fb3535360f30ebcd137f863c16facd0a9e696d) · [Actual answers and evaluations](evidence/095-ally-correction/review/windows.json) · [Windows job](https://github.com/BitsTested/Mia/actions/runs/50330285800/job/155266400524) · [Raw runtime ZIP](https://github.com/BitsTested/Mia/actions/runs/50330285800/artifacts/17243323936)

All [ten workflows](evidence/095-ally-correction/review/ci.json) finished successfully at this source, with the two job retries above. Neither retry changed the software, thresholds or timeouts. The final Windows runtime artifact matched the GitHub SHA-256. The job used Ollama 0.15.6 and the approved Qwen digest on four logical CPUs with about 16 GiB visible. Only the device identifier simulated an Ally. No Radeon was present. The three CPU placement controls passed. The two GPU arms were blocked. The eight-thread one-token probe that had failed earlier completed in 77.323 s cold and 36.794 s warm. Four threads at 8,192 took 1.099 and 0.314 s. At 2,048 those figures were 1.081 and 0.223 s. The 2,048 and 8,192 model allocations again reproduced the two hardware byte counts exactly. These are single-token stress probes.

All 19 desktop-session responses were genuine generations with a normal stop on CPU, 0/37 layers, zero GPU bytes, four threads, batch 512, context 4,096 and runner generation 11 throughout. The questions did not reproduce the constrained, distracting-memory case. Across separate hosted runs, the resident median was **0.9025 s slower** than the original Windows reference. This is a regression in the observed times. Hosted variation and the lack of a paired same-host control prevent attributing it to a particular implementation change.

| Windows ordinary dialogue | First unloaded | Median of 18 resident turns | Resident p95 and maximum |
| --- | ---: | ---: | ---: |
| Published reference | 4.941 s | 5.5705 s | 10.652 s |
| Earlier correction 5a797d9 | 6.362 s | 6.678 s | 12.447 s |
| Final b630d32 | 5.646 s | 6.473 s | 12.316 s |

Every answer matched the published reference verbatim. The same **7 acceptable, 6 partial and 6 failed** assessments apply. There was no evidence of improved reasoning on this control. For example, when the user ruled out a spoon the reply suggested a fork and then another spoon. In two separate same-job comparisons the 0.9.5 app answered the English towel and Spanish mirror prompts in 11.025 and 13.066 s against 15.876 and 19.686 s in 0.9.4. The breeze explanation correctly identified removal of humid air, with an imprecise statement about water being lifted. The Spanish answer explained condensation but ended with a grammatical omission. Direct server requests took 19.143 and 22.748 s. The Spanish direct request hit its output limit. The three paths generated differing lengths, so those figures do not isolate engine speed.

[Historical prompt comparison](evidence/095-ally-correction/review/legacy-scoped.json) used legacy 0.12.11, a four-CPU container and two deliberately selected prompt modes. Each passed 12/12 mechanical cases and flagged ten for manual review. Neither mentioned unrelated identity in these probes. Baseline and scoped median model times were 103.086 and 74.5205 s respectively. Neither is evidence for the managed desktop timing target.

**Decision** — retain the compact ordinary path for controlled review. Preserve the automatic memory reserve, CPU fallback and existing playback and transcription review. No actual device retest or release acceptance has occurred. See the [handoff and physical checks](095_ALLY_CORRECTION_WORKER_TO_MANAGER_HANDOFF.md) for the next decision.
