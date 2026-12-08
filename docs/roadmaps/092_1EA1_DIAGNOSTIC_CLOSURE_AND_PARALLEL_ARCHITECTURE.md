# MIA 0.9.2 — 1E-A.1 terminal diagnostic recovery and parallel architecture
2026-12-08 UTC | Engineering checkpoint for separate management review. **Diagnostic closure remains incomplete pending corrected collection.** Director authorized diagnostic collection correction and architecture preparation only. Branch mia/092-performance-recovery; PR #23 open/unmerged. Production `e6f87f3843b8376915f763fdc44b9437202c0772` unchanged; initial QA `d9bebbaa49678abe334f656ac5d250d574a958ec`; previous documentation `927d288777b06e24a62bc5a596cb7f80a6a91157`; diagnostic-only repair/evidence `95e6e9f49b39d0f599ba14180b2b85b4cce92b6d`. This report is committed in a subsequent documentation-only descendant; resolve its exact commit via the PR/main startup pointer. No 1D reopening, 1E-B implementation, physical tuning, model replacement, promotion, merge or release.

## 1. Recovery and terminal CI
Read main and active START_HERE, recovery roadmap, 1E-A integrated report, 1D.7 cognitive audit, relevant 1B/1C.1 diagnostic reports, both master handoffs (Word stored XML), latest engineering PR comment, exact workflow outcomes and relevant runtime source. Original diagnostic [run 48049428796](https://github.com/BitsTested/Mia/actions/runs/48049428796) **failed independently in BOTH jobs**. Pipeline 147418976642 failed collection; strict-speech 147418976251 failed frozen accuracy. Preparation and isolated CPU startup succeeded; pipeline artifact 16162798873 uploaded (log-reported archive SHA256 497e087eac0976049523b428b1b31082c3d126f3e34737bc1b2f875927e8716c, not independently downloaded). Raw records recovered directly from logs, not a reconstructed transcript:
- [Initial terminal pipeline](evidence/092-1ea/pipeline-initial-terminal.json): all 24 rows, original metadata, 12 successful typed rows and 12 voice collection errors.
- [Frozen strict terminal](evidence/092-1ea/strict-terminal-recovered.json): all ten rows with original baseline/candidate words, language, timings, uncertainties and grading; earlier evidence remains.
- [Latest exact matched](evidence/092-1ea/matched-terminal-exact.json): all 24 actual responses plus summary, job 147418226263.
- [Latest original scoped](evidence/092-1ea/original-scoped-terminal-exact.json): all 13 actual responses and summary, job 147418226707.

Exact production push CI (all terminal):
| Workflow | Run | Outcome |
|---|---:|---|
| 1D.6 complete bilingual | 48049208235 | success |
| Cognitive | 48049208217 | success |
| Original live speech | 48049208311 | failure |
| Actual neural voice | 48049208250 | success |
| Desktop | 48049208315 | success |
| Language/provenance | 48049208261 | success |
| Memory stress/recall | 48049208346 | success |
| Live language | 48049208281 | success |
| Handheld proxy tiers | 48049208237 | success |
| Matched prompt evaluation | 48049208266 | success |
| PR cognitive | 48049220741 | success |

Initial QA push cognitive 48049428705 success; integrated 48049428796 failure. Exact production previously archived bilingual 88/88 mechanical, 84 complete semantic passes, four unchanged date partials, zero target semantic failures, 56/56 direct subsecond zero calls; cognitive 453/454 one platform skip. These are preserved, not newly independent acceptance. Broader quality defects persist: latest matched baseline cat-recall contradictory denial and baseline first Spanish solar-eclipse explanation erroneously refers to lunar eclipse; persona framing/runtime-awareness remains partial. Latest Scoped eclipse answers avoid the specific earlier total-coverage contradiction, but wording/grammar is imperfect. Historical failures retained. Original scoped suite actual answers broadly satisfy arithmetic, taught facts, acknowledgement, negation and uncertainty; slang naturalness not fully validated. No 1D reopening.

### Collection failure and narrow correction
Every voice arm returned LocalEntryNotFoundError before any recorded ASR pass or answer call. First attempt 306.885 ms; subsequent attempts approximately 0.3–0.4 ms. No raw voice transcript, confirmation, ASR latency, repair latency, or voice answer exists for those rows. The prepared immutable Hugging Face revision is not necessarily the alias/main reference that LocalSpeech.load(download=False) resolves offline. Source comparison: evaluate_integrated_speech.py strict adapter uses explicit PIN path and model.bin SHA verification, while SyntheticCapture inherited alias lookup. This is the strongly supported cache-resolution diagnosis, not proof of physical ASR failure. QA-only SyntheticCapture.load override in 95e6e9f49b39d0f599ba14180b2b85b4cce92b6d uses the exact prepared local snapshot, verifies revision and SHA, passes the unchanged CPU int8 four-thread parameters and retains production listen/transcribe/confirm/respond. No network download, no grading change, no production changes. SHA verification overhead is part of this QA cold-init timing, not native application load; label as such. No live verification yet. Failed original rows remain immutable.

Corrected workflow [48055965542](https://github.com/BitsTested/Mia/actions/runs/48055965542), observed jobs:
- pipeline 147441435000: in_progress/not terminal
- strict-speech 147441435403: completed/failure
Corrective QA push status: MIA 1E-A integrated pipeline diagnostics 48055965542 in_progress/pending; MIA cognitive tests 48055965619 completed/success. The existing workflow also triggers the frozen strict job; do not rerun manually or change thresholds. First incomplete objective: retrieve corrected pipeline actual 24 rows (including any errors), all new QA terminal statuses; inspect exact transcripts, explicit simulated edits and answers; archive and distinguish collection success from semantic/speech acceptance. Do not start 1E-B until separate authorization. No waiting/polling indefinitely.

## 2. Recovered measurements and semantics
Initial pipeline uses isolated Ollama 0.12.11, 4 requested CPU threads, zero GPU layers, pinned Qwen digest, synthetic microphone capture, explicit simulated confirmation, speech output disabled. No actual audio playback or TTS timing in these rows. 12 typed turns = 8 neural (one call each) + 4 deterministic (zero calls, 2.103–12.803 ms). All typed name and arithmetic answers correct; ordinary bicycle/ice/rain broadly correct, with an unnecessary persona disclaimer in first Spanish answer and simplifying physics statements. Typed neural replies 86.112–155.864 s, median 92.342 s; one initially not-loaded row 155.864 s (load 1.619 s, prefill 143.725 s, decode 10.407 s); seven resident neural rows median 92.244 s. Repeat is not guaranteed cache hit; snapshots only prove sampled residency. Median prefill 79.002 s and median per-row prefill fraction 87.0%; median request construction 0.949 ms. First nonempty visible text 145.412 s on cold row, last visible 155.631 s, validation 0.021 ms; route/reply timer inclusive. Eight neural cases all miss 15 s. Model allocation ~4.105 GB resident CPU, no GPU bytes, available host RAM sampled ~11.3–11.4 GB after loading; not target device memory or process peak. No matched voice overhead/cold-ASR conclusion due to errors. Typed confirmed_text field denotes typed reference, NOT a voice confirmation. Raw stages keep units and nulls. Timing fields in successful typed rows include reply, context, request build, load, prompt eval, decode, first/last HTTP visible content, validation. Worker submission zero here is simulated direct session, not measured desktop queue. Real microphone, review, TTS, playback-ready, audible onset, cancellation require separate evidence.

| Frozen strict case | Candidate transcript | Verdict |
|---|---|---|
| English short | Close the door. | pass |
| Spanish short | Mixed Thai/other-language output | fail |
| Negative quantity | Do not delete 407 files. (reference forty seven) | fail |
| Spanish noisy | y no cierres 30 ventadas. | fail |
| Quiet quantity | Please keep dying for all this. | fail |
| Spanish quantity | Guarda 20x4tos. | fail |
| Silence | Empty | pass |
| Mixed pause | Keep the lights on. No fear is upward. | exploratory fail |
| Venezuelan | Japanese-language output | exploratory fail |
| Philadelphia | Y'all start drawing with that drawing. | exploratory fail |

Strict both arms 2/7 core and 0/3 exploratory; raw exact strings in linked JSON. Candidate latency 0.539–10.724 s across cases, not a matched pipeline ASR total. Original live speech 6/7 mechanical +0/4 exploratory, numeric corruption makes permissive positives inadequate. Hosted synthesis succeeds but does not prove authentic Venezuelan accent, first audible onset, or hardware performance. No sensitive action may execute or memory save from unconfirmed speech.

Latest exact matched CPU arm medians all 12: 97.9345 s vs 62.8325 s; tokens 1557.5 vs 1069.5; prefill 91.785 vs 44.321 s; 4/12 vs 3/12 under15. Ordinary subset (same eight cases as 1E-A, excluding specialized translation/reasoning/session):
- baseline: n=8, wall median 132.354s, prefill median 123.730s, per-row prefill share median 93.69%, 0/8 under15.
- scoped: n=8, wall median 83.007s, prefill median 78.417s, per-row prefill share median 93.39%, 0/8 under15.
Historical ordinary prefill shares ~91–93%; latest ordinary subset and initial typed set are different workloads. Compare within each matched run only; no cross-host causal claim. Warm same-prefix marker is not verified KV cache hit. No evidence additional Python threads will reduce single-request prefill.

## 3. Current architecture: execution and dependencies
Source anchors at production: mia_desktop.pyw Worker (jobs/events queues, one non-daemon worker, record_stop and speech_stop Events), mia_desktop_session.py DesktopSession.listen/confirm/respond/streaming_voice/play_stream_audio, mia_mind.py LocalModel.answer/repair_transcript and Mind.respond, mia_cognition.py direct routes, mia_voice.py LocalSpeech, mia_runtime.py LocalRuntime and performance_snapshot, mia_stream_speech.py SpeechPreparation and overlap guards, mia_neural_voice.py WarmVoiceRenderer/prepare_neural/play_prepared. UI Tk event loop is independent of worker; current session/SQLite state is worker-owned, not safe to share casually across threads. Ollama is separate loopback process; adapter engine_gate serializes its calls, runtime resource gate admits optional work, owned preload thread yields to foreground. Existing voice renderer may use owned child and exchange thread; optional completed-prefix preparation uses background thread; no claim all operations serialized. Actual GPU/CPU compute topology internal to runner, not observed on target.

```mermaid
flowchart TD
    UI[UI event loop / animation] --> Q[Single foreground job queue]
    Q --> I{Typed or voice}
    I -->|voice| CAP[Mic and preprocess] --> ASR[Whisper Base CPU]
    ASR --> R[Optional retry / repair]
    R --> CONF[Explicit transcript confirmation]
    CONF -->|discard| DROP[No action / no save]
    I -->|typed| ROUTE
    CONF -->|confirm| ROUTE[Policy / cognitive route]
    ROUTE -->|direct| FINAL[Validated full written result]
    ROUTE -->|neural| MEM[Memory + context snapshot]
    MEM --> BUILD[Prompt construction]
    BUILD --> GATE[Engine admission]
    GATE --> PRE[Ollama model load / prefill]
    PRE --> DEC[Streaming decode]
    DEC --> VAL[Validate final response / commit allowed state]
    VAL --> FINAL
    DEC -. existing guarded optional prefix .-> TTS[Owned voice preparation]
    FINAL --> TTS
    TTS --> JOIN[Text + audio readiness barrier]
    JOIN --> PLAY[Playback / visemes]
    FINAL -->|speech off| UI
    PLAY --> UI
    BG[Optional preload and resource sampling] -. foreground priority .-> GATE
```
This graph distinguishes existing optional overlap from proposed stricter barrier below. Windows synchronous speech API currently conflates synthesis and playback; do not pretend separate timing is available. Existing early path may start prefix playback before full validation; future coordinated mode must not make audible output before authorized final text/audio barrier. Stop talking cancels speech/preparation, not guaranteed in-flight Ollama generation; generation cancellation needs explicit separate design.

## 4. Dependency / opportunity matrix
Benefits are hypotheses unless quantified above. Memory numbers not measured per subsystem: measure peak RSS/PSS, committed/shared memory, GPU allocation and queue depth on target; no invented budget.

| Subsystem / owner now | Input -> output; blocking dependency | Shared resources / memory | Safe opportunity and expected benefit | Cancel / recovery / risk |
|---|---|---|---|---|
| UI/animation, Tk main thread | events -> display/frames; not dependent on model progress | GPU compositor, UI heap/assets | Keep event loop independent; bounded coalesced events; UI responsiveness, not model speed | Ignore stale turn IDs, UI thread only; render contention with iGPU |
| Recording/preprocess, foreground worker | mic -> PCM -> normalized audio; needs completed capture | microphone, CPU, audio buffers | bounded independent input preparation; no recognition before usable samples unless separately approved | record_stop; close device on failure; no save |
| ASR, worker + CTranslate2 native CPU threads | PCM -> transcript; one optional retry | Base weights, CPU threads=4, RAM/bandwidth | reuse initialized Base, schedule independent lightweight context only; measure warm/cold | stop recording; do not claim mid-decode cancellation; drop stale results |
| Transcript repair, worker/Ollama | raw uncertain transcript -> suggestion; requires recognition | same LLM gate/context, potential extra prefill | avoid unnecessary repair on high-confidence input after evidence; no speculative answer before confirm | bounded timeout, retain raw transcript, editable suggestion; never silently confirm |
| Confirmation/policy, UI + worker | confirmed text -> authorized intent; blocks actions/memory write | session identity, pending transcript | safe voice readiness and immutable device snapshot may run while reviewing; no profile-dependent writes | discard/pending invalidation; strict confirmation |
| Deterministic cognition, worker | confirmed intent/evidence -> result or neural plan | profile state, SQLite, little measured time | preserve direct routes; avoid model startup; already ms-scale | serialized transaction; rollback/clarify; no duplicate execution |
| Memory/context, worker | profile/intent -> bounded evidence | SQLite connection, memory cache, context bytes | separate read-only snapshot transaction with version/profile token alongside independent static prompt/env preparation; single writer remains | discard mismatched epoch; no cross-profile leakage; benefit likely tiny vs prefill |
| Prompt build, worker | route + evidence + stable instructions -> request | JSON buffers/tokenizer metadata | cache immutable templates by version/language/mode; retain relevant evidence; no need to parallelize sub-ms median | invalidate on model/profile/settings changes; preserve prompt integrity |
| Neural inference, Ollama process | final request -> prefill/decode/validated answer | CPU/GPU, shared RAM, weights ~4.1 GB observed CPU, KV cache size unmeasured | test model-bound GPU candidate and prefix reuse before broad parallelism; greatest latency leverage | turn-scoped cancellation protocol, timeout, release admission; CPU-only fallback; no external server restart |
| Voice preparation, worker/owned child and optional prefix thread | stable validated segments -> WAV/visemes | voice weights, CPU, RAM, audio buffer | initialize warm renderer during neural phase only with headroom; bounded segment buffer; hide synthesis time where proven | cancellation event, kill/reap owned child, discard stale audio, sequential fallback |
| Audio playback, worker/OS device | finalized ordered WAV -> audible playback | sound device, memory, viseme timeline | one playback owner; coordinate with text barrier | stop immediately where API allows; no duplicate chunks; Windows API limits noted |
| Environmental awareness, worker snapshots | host clock/power/device observations -> bounded context | OS probes, small snapshots | low-priority refresh independent of inference; freshness and provenance tags | timeout and use unknown/stale flag; not claimed perception |
| Resource management, LocalRuntime optional threads | measured RAM/power/runner state -> admission | all compute, process ownership | one bounded scheduler; foreground priority; never unbounded parallel requests | fail closed, no unsafe preload, recover CPU fallback; no external changes |
| Future modules, not implemented | capability request -> typed result/evidence | separate optional budgets, local storage | interface/permissions now designed; defer implementation | offline by default; explicit access, cancel, rollback; no new capability claims |

## 5. CPU/GPU/Vulkan feasibility and resource contention
Primary target white ROG Xbox Ally Z2 A / 16 GB shared RAM; Steam Deck secondary Linux/SteamOS, higher-end Windows and desktop later. Hardware physically unavailable. Existing automatic 8192 context, CPU-4, CPU-8, hybrid-16 are requested runner options, not acceleration. Vulkan env applied only on MIA-owned server launch/authorized owned restart; external Ollama reused and never stopped. 1B diagnostic binds runner evidence to installed model digest and sampled allocation; no binding = backend unknown. GPU memory allocation is not compute utilization, GPU discovery is not actual offload, model layer request is not confirmed layer count. Offload may partition sequential layers and cause transfers, not independent concurrent kernels; CPU+GPU utilization sampled concurrently does not prove useful overlap. GPU primary candidate for expensive prefill/decode if supported and measured; CPU owns policy, routing, SQLite, ASR today, UI dispatch and fallback. Do not select GPU by assumption. On UMA, CPU and iGPU contend for same physical capacity/bandwidth; driver reservation, KV cache, voice weights, OS, frame rendering and thermal/power ceilings compete. Avoid assuming 16 GB dedicated VRAM plus 16 GB RAM. Cache residency ≠ KV reuse; model/preload may evict voice; one 4B model plus TTS/ASR can still pressure memory. No hardware tuning or forced offloading now.

Future experiments under separate director authorization: record model digest/backend bound to actual runner, observed layer placement, requested vs observed threads, RSS/shared/committed memory, GPU utilization if OS-supported (otherwise null), CPU utilization, power/thermals, prefill/decode throughput and UI latency. Same device, same profile/settings, fixed prompts, controlled cold/warm, alternating/randomized order; CPU-only control, auto backend, then opt-in verified Vulkan/offload candidate. Respect existing admission guards (e.g. AC overlap needs >=6 GiB available; existing battery path requires known Z2 A owned verified Vulkan and bounded threads); do not relax or infer applicability to Steam Deck. Stop on OOM, instability, thermal throttling, evidence failure or semantic regression; restore saved settings, safe CPU fallback. No external runtime modifications. No blanket 100% GPU or multi-model concurrency claim.

## 6. Proposed single-wait and scalable scheduling (design only)
One turn coordinator issues immutable envelope {turn_id, profile_epoch, confirmed_input, language, mode, consent, resource_budget, cancellation_token}. Foreground cognition/SQLite writes remain single owner. Read-only context prep, bounded resource sampling, and warm voice readiness can run concurrently if independent and admitted. Neural engine owns one generation at a time by default; prefill precedes decode; autoregressive tokens depend on previous tokens. Internal streaming produces provisional text only. Segmenter identifies completed immutable sentences; never prepare mutable prefix or sensitive unvalidated action. Optional worker synthesizes candidate segments privately into bounded queue; final text policy/semantic validation and text/audio equivalence check before barrier; discard any revised prefix and rebuild affected audio or use full sequential synthesis. No premature audible output. Publish complete text and start playback together once all approved audio ready, using a single coherent waiting state. Do not promise simultaneous actual audio onset without measurement; separate event readiness and audible capture. Text-only completion if synthesis fails with explicit status and replay option; no second automatic wait. Speech disabled returns final text immediately. Cancellation/switch profile increments epoch, invalidates provisional results, releases admission and reaps owned child; stale callbacks cannot update UI, speak, or write. Do not conflate speech stop and generation stop; final validated text may be retained only under explicit existing cancellation semantics. Voice preparation must never execute a requested action.

Future modules implement typed capability contract (inputs, permissions, resource estimates, provenance, side effects, cancellation, result, errors); registry and coordinator keep LLM as interpreter rather than mandatory executor. Future internet/vision/docs/additional models/personality only design; no implementation or network permission in 0.9.2. Offline-first default, separate authorization for network/file access, explicit consequential action confirmation, per-profile capability scoping, deterministic execution and undo where available. Separate high-priority UI, foreground cognitive, single engine admission, bounded audio worker and opportunistic maintenance lanes; sequential fallback remains baseline. No requirement for a separate process per function.

## 7. Prioritized 1E-B candidate plan and measurable gates (not authorized)
0. Close 1E-A.1 collection: exact corrected QA run 24 rows, 12 voice+12 typed or explicitly logged failures; no silent missing rows, raw ASR + confirmation/edit separate, actual call count and phase metrics, no change frozen grader. Actual output review before management.
1. Instrument/measure physical baseline with backups, read-only runtime probe, cold and warm (at least 3 cold/10 warm per selected ordinary EN/ES category, matched across modes; separate direct/voice). Record p50/p95, first visible token proxy, full reply, confirmed transcript, actual audible onset externally, power/dock, memory, backend and allocation. No default promotion.
2. Prefill optimization: compare verified hardware execution candidate and stable prefix/cache reuse; preserve evidence and exact profile isolation. Set an interim improvement gate >=25% median ordinary warm prefill reduction versus matched CPU baseline without worsening p95 or quality; ultimate ordinary warm reply <15 s, report count meeting target and p95. This interim proposal is not an acceptance waiver. Profile switching, retention eviction, language switch and correction must invalidate appropriate cache; no cross-user reuse of private prompt state.
3. Runtime/resource admission: compare sequential vs candidate safe parallel lanes on same host/device; CPU/GPU allocation and contention must be measured. No added inference for direct routes; 56/56 under1s, zero calls; no increase in stale events, OOM, or missed deadlines. Reject overlap if neural p95 or total single-wait p95 worsens; seek >=10% median total improvement for speech-enabled turns with quality preserved.
4. Speech: measure Base cold load, per-pass warm ASR, retry, repair and explicit review separately. Warm ASR <3 s aspirational; frozen strict quality must improve before action use, preserve number/negation/language/intent and user review. Compare original and candidate raw transcripts, WER and safety-critical semantic counts; no grader weakening. Voice quality and accent separate human assessment.
5. Coordinated single-wait: text/audio readiness and actual audible onset measured separately; exact text/audio equivalence, zero early playback, stale audio or duplicate playback in cancellation/profile-switch/failure tests. Benchmark sequential/overlap; retain safe fallback; no future module implementation.
6. Required regression: 88/88 mechanical, 84 full semantic, four preserved date partials, zero target failures; 56/56 direct subsecond, persistent/profile isolation, pinned Qwen/Whisper, artwork/animation/voice assets, updater/rollback. Broader factual/recall defects retained, not declared resolved. Required exact production workflows if production changes. No stable release without actual Ally and separate compatibility validation on Steam Deck.

## 8. Handoff boundary
Architecture preparation completed as design, not implemented. Original terminal pipeline failure and strict accuracy failure archived, diagnostic-only cache correction committed. Corrected collection and QA statuses not terminal at this checkpoint. No real-device access, no physical acceleration, no actual paired voice overhead, no audible-onset data, no new production instrumentation or rerun of successful production workflows. Word history/package CRC preserved structurally; visual rendering unavailable through connector-only editing. Independent management must review corrected terminal data before closure or 1E-B authorization. Resume by reading the startup pointer and this report; no repeat of completed engineering.

## Terminal closure — 1E-B director authorization (December 8, 2026)
Run [48055965542](https://github.com/BitsTested/Mia/actions/runs/48055965542) pipeline job 147441435000 terminal SUCCESS, strict job 147441435403 terminal FAILURE. [All 24 corrected actual rows](evidence/092-1ea/pipeline-corrected-terminal.json), [row-level engineering semantic review](evidence/092-1ea/pipeline-corrected-review.json), [all ten frozen strict rows](evidence/092-1ea/strict-corrected-terminal.json). Artifact 16167758712; raw records recovered from job logs, not independent ZIP checksum. 24/24 collection, zero execution errors. 23/24 answer semantic passes, one failure: typed ordinary_es repeat 0 contradicts itself about ice density. 12/12 raw voice transcripts non-exact, all 12 explicitly simulated edited confirmations; no speech accuracy acceptance. Ten repair attempts, no observed model_suggested success; attempts are not proof of actual additional completed model calls. Eight deterministic answer routes zero answer calls; speech repair can still precede direct routing. All 16 neural answer routes one answer call each, none under 15s. Strict 2/7 core and 0/3 exploratory in both arms. Cold snapshot not_loaded on first typed row only; subsequent resident CPU snapshots not proof of cache hits. No actual TTS, physical microphone or audible timing in this synthetic pipeline. Statistics (ms unless specified):
```json
{
  "typed": {
    "rows": 12,
    "neural": 8,
    "direct": 4,
    "neural_reply_median_ms": 73102.971,
    "neural_wall_median_ms": 73103.079,
    "prefill_median_ms": 58428.341599499996,
    "direct_max_ms": 5.967,
    "under15": 0,
    "asr_median_ms": null,
    "repair_attempts": 0,
    "repair_nonzero_median_ms": null
  },
  "confirmed_voice": {
    "rows": 12,
    "neural": 8,
    "direct": 4,
    "neural_reply_median_ms": 123378.0315,
    "neural_wall_median_ms": 136842.42849999998,
    "prefill_median_ms": 112803.657122,
    "direct_max_ms": 3.808,
    "under15": 0,
    "asr_median_ms": 1373.967,
    "repair_attempts": 10,
    "repair_nonzero_median_ms": 11961.9405
  }
}
```
Collection gate accepted by director; semantic/speech/ordinary latency gates remain failed. Diagnostic closure complete as evidence collection, not cognitive or release acceptance. Proceed with separately authorized 1E-B bounded implementation, preserve 1D target and no default promotion or physical acceleration claim.
