# MIA 0.9.2 — 1E-A integrated performance diagnostics
2026-12-08 UTC. Director conditionally closed bounded 1D.7 and authorized 1E-A diagnostic instrumentation only. PR #23 open/unmerged; recovered branch mia/092-performance-recovery at 88620b4491ee9e330022387516822dd3f665b446; production ac0caeb9679417f40e7806abe71f818da10379b7. No 1D reopening, 1E-B, tuning, model replacement, animation/updater or release work. Preserve 88/88 mechanical, 84 full semantic, four date presentation partials, zero target semantic failures, 56/56 direct zero-call subsecond, nine terminal green exact-production workflows, and documented wider factual/recall failures. This is a resumable checkpoint, not final acceptance.

## Recovered architecture and evidence
Read canonical main/branch startup, 1D.7, recovery, 1A, 1B runtime/corrections, 1C/1C.1, 4C and physical 6.1 protocols, Markdown handoff and PR comments. Word master must be read/updated at subsequent checkpoint. Existing source inspected at exact baseline: mia_runtime.py, mia_runtime_probe.py, mia_gpu.py, mia_mind.py, mia_cognition.py, mia_desktop_session.py, mia_desktop.pyw, mia_voice.py, mia_neural_voice.py, mia_stream_speech.py. The physical target is white Xbox Ally Ryzen Z2 A/16 GB, not Ally X or AI Z2 Extreme; no physical access.

- Runtime: Ollama loopback, pinned Qwen3-4B-Instruct-2507 Q4_K_M; auto default 8192 context, no explicit CPU/GPU override; CPU-4/CPU-8/hybrid-16 presets. num_gpu and num_thread are requests, not evidence. Vulkan environment is implemented only for owned server launch or explicit owned restart; external service reused and never stopped. Model retention defaults 5m; optional owned preload, adaptive retention and guarded overlap. Runner generation, server discovery and two /ps snapshots with installed digest checked in 1B probe; no model-specific binding => no Vulkan backend attribution. CPU/GPU utilization unknown, GPU memory allocation != utilization. No target proof of hybrid inference or layer counts. No new tuning.
- UI worker serializes jobs, queues full reply after synthesis-ready callback by default, may emit partial text on stream. Optional early voice starts on completed prefix only after warm voice and resource/power guard; battery opt-in stricter. Tail may synthesize while prefix plays, with fallback only unspoken text. Stop talking cancels speech/preparation, not necessarily in-flight LLM; full text intentionally retained. First playback-ready timestamp is not first audible sound. Windows synchronous synthesis/playback not separable by current API.
- ASR: Whisper Base CPU int8 four threads; recording captures PCM, validates RMS, gain and resampling; VAD beam 5, word timestamps, multilingual auto, condition_on_previous_text False. Session auto retry once when empty or unsupported language. Existing recognition_retry boolean only means text changed, not actual retry count. Optional neural repair of uncertain words after deterministic suggestion, prior to user review; separate inference request, protects sensitive words, no silent confirmation. ASR aggregate includes retry but excludes model load, recording and repair. User review time absent. No verified redundant answer call on ordinary turns; measure repair before proposing removal. Existing Spanish fallback Dora->Claude->Windows; regional renderer applies pronunciation/routing choices, synthetic voice ≠ authentic accent.
- Existing metrics: reply_generation_ms spans desktop routing/model call, context retrieval_ms/context_ms, adapter wall and HTTP first text, engine gate, Ollama load/prompt/decode nanoseconds, synthesis/playback per engine, first audio/text queued, total worker response. Gaps include pre-submit queue, ASR init/preprocess per-pass retry, user review, isolated prompt building and postprocessing, stale prior voice metrics, separate TTS init and audible onset. Instrument conservatively; no inference changes.

## Exact baseline hosted measurements
Recovered 24 paired real answers with original evidence at [matched-1d7-exact-novel.json](evidence/092-1d/matched-1d7-exact-novel.json), run 48001768764, same-host alternating arms, pinned CPU four threads/8192 context. Ordinary subset predeclared here as public EN/ES and repeats, personal recall, unknown, persona and taught-code; heterogeneous route set, not controlled cold/warm. All timing seconds; engine gate seconds; ratios dimensionless. No claim causal cross-host or physical improvement. All original answers and per-turn timing remain preserved.
```json
{
  "baseline": {
    "all": {
      "wall": {
        "n": 12,
        "min": 0.346,
        "median": 75.973,
        "p95": 118.127,
        "max": 118.127
      },
      "turn": {
        "n": 12,
        "min": 0.35,
        "median": 75.977,
        "p95": 118.14,
        "max": 118.14
      },
      "prefill": {
        "n": 12,
        "min": 0.084564591,
        "median": 71.00282048400001,
        "p95": 98.851030062,
        "max": 98.851030062
      },
      "decode": {
        "n": 12,
        "min": 0.162986293,
        "median": 4.5254629555,
        "p95": 21.830006497,
        "max": 21.830006497
      },
      "load": {
        "n": 12,
        "min": 0.071625989,
        "median": 0.11441223549999999,
        "p95": 0.208803387,
        "max": 0.208803387
      },
      "first": {
        "n": 12,
        "min": 0.182,
        "median": 71.18,
        "p95": 98.933,
        "max": 98.933
      },
      "prefill_fraction": {
        "n": 12,
        "min": 0.08458404210526317,
        "median": 0.8428495604724882,
        "p95": 0.9717722504620296,
        "max": 0.9717722504620296
      },
      "gate": {
        "n": 12,
        "min": 0.000001,
        "median": 0.000001,
        "p95": 0.000002,
        "max": 0.000002
      },
      "under15": 4
    },
    "ordinary": {
      "wall": {
        "n": 8,
        "min": 47.616,
        "median": 102.6045,
        "p95": 118.127,
        "max": 118.127
      },
      "turn": {
        "n": 8,
        "min": 47.619,
        "median": 102.61099999999999,
        "p95": 118.14,
        "max": 118.14
      },
      "prefill": {
        "n": 8,
        "min": 44.62215103,
        "median": 95.85077974800001,
        "p95": 98.851030062,
        "max": 98.851030062
      },
      "decode": {
        "n": 8,
        "min": 1.178746221,
        "median": 6.181592426,
        "p95": 21.830006497,
        "max": 21.830006497
      },
      "load": {
        "n": 8,
        "min": 0.071625989,
        "median": 0.12293862150000001,
        "p95": 0.172594499,
        "max": 0.172594499
      },
      "first": {
        "n": 8,
        "min": 44.739,
        "median": 96.004,
        "p95": 98.933,
        "max": 98.933
      },
      "prefill_fraction": {
        "n": 8,
        "min": 0.8132717318479264,
        "median": 0.9269580181190464,
        "p95": 0.9717722504620296,
        "max": 0.9717722504620296
      },
      "gate": {
        "n": 8,
        "min": 0.000001,
        "median": 0.000001,
        "p95": 0.000002,
        "max": 0.000002
      },
      "under15": 0
    }
  },
  "scoped": {
    "all": {
      "wall": {
        "n": 12,
        "min": 0.884,
        "median": 51.9355,
        "p95": 68.69,
        "max": 68.69
      },
      "turn": {
        "n": 12,
        "min": 1.02,
        "median": 51.944500000000005,
        "p95": 68.693,
        "max": 68.693
      },
      "prefill": {
        "n": 12,
        "min": 0.08478007,
        "median": 34.3765038895,
        "p95": 63.465421192,
        "max": 63.465421192
      },
      "decode": {
        "n": 12,
        "min": 0.183415657,
        "median": 3.006336052,
        "p95": 21.915084916,
        "max": 21.915084916
      },
      "load": {
        "n": 12,
        "min": 0.072090545,
        "median": 0.1479014995,
        "p95": 0.204935649,
        "max": 0.204935649
      },
      "first": {
        "n": 12,
        "min": 0.168,
        "median": 34.5475,
        "p95": 63.682,
        "max": 63.682
      },
      "prefill_fraction": {
        "n": 12,
        "min": 0.09590505656108597,
        "median": 0.9098694046616389,
        "p95": 0.9814645118149202,
        "max": 0.9814645118149202
      },
      "gate": {
        "n": 12,
        "min": 0.000001,
        "median": 0.000001,
        "p95": 0.000002,
        "max": 0.000002
      },
      "under15": 3
    },
    "ordinary": {
      "wall": {
        "n": 8,
        "min": 37.277,
        "median": 65.60650000000001,
        "p95": 68.69,
        "max": 68.69
      },
      "turn": {
        "n": 8,
        "min": 37.462,
        "median": 65.6095,
        "p95": 68.693,
        "max": 68.693
      },
      "prefill": {
        "n": 8,
        "min": 32.679910781,
        "median": 61.138584163,
        "p95": 63.465421192,
        "max": 63.465421192
      },
      "decode": {
        "n": 8,
        "min": 0.980064569,
        "median": 5.864338108,
        "p95": 21.915084916,
        "max": 21.915084916
      },
      "load": {
        "n": 8,
        "min": 0.072897951,
        "median": 0.153910193,
        "p95": 0.204935649,
        "max": 0.204935649
      },
      "first": {
        "n": 8,
        "min": 32.767,
        "median": 61.314,
        "p95": 63.682,
        "max": 63.682
      },
      "prefill_fraction": {
        "n": 8,
        "min": 0.5961211187899074,
        "median": 0.9098694046616389,
        "p95": 0.9814645118149202,
        "max": 0.9814645118149202
      },
      "gate": {
        "n": 8,
        "min": 0.000001,
        "median": 0.000001,
        "p95": 0.000002,
        "max": 0.000002
      },
      "under15": 0
    }
  }
}
```
1D.7 exact baseline held-out 56 deterministic responses max 13.903ms Compact/6.398ms Scoped, 32 real neural; general Spanish 138.876/52.427s. Historical owner-reported physical 0.9.0 replies 44.1/67.7/120.3/135.4s (not matched) and transcription 18.1/6.0/6.2/2.0s. Historical hosted CPU 6.1 cold 134.624s, three warm median 53.264s, zero GPU and ~6.4GiB container peak; earlier 94.529% prompt prefill share. 4C/6.1 failed original 5/7 +0/4 exploratory, strict 2/7 +0/3, sequential intended 0/2, matched verified 4/4 vs recognized 0/4; do not waive. Fresh matched voice timing, stage-level diagnostic support and physical instructions pending. First incomplete objective: add bounded timing instrumentation and matched synthetic diagnostic workflow; preserve original suite and rerun exact production regression if code changes. No new measured performance claim.

## 1E-A instrumentation engineering checkpoint

Production instrumentation `e6f87f3843b8376915f763fdc44b9437202c0772` on PR #23; QA-only descendant `d9bebbaa49678abe334f656ac5d250d574a958ec` adds the matched pipeline evaluator and separate frozen strict speech job. No runtime/model default or cognitive policy change. Direct container git checkout still fails DNS (github.com cannot resolve); remote GitHub Actions used. Exact earlier audit checkpoint 595614fc356916fb3c75cdf2604324a8af9cf5a1. Production timing changes limited to mia_voice.py, mia_mind.py, mia_desktop_session.py, mia_desktop.pyw, mia_neural_voice.py, and two focused tests. No new persistent data, per-token log, network probe, model call, background task or expensive sampling in ordinary response path. Uses bounded monotonic timestamps and existing worker serialization. No benchmark-specific data in runtime.

### Complete pipeline and trace semantics

```mermaid
flowchart TD
  A[Input submitted / worker queue] --> B{Voice or typed}
  B -->|voice| C[ASR init / mic setup / capture / gain-resample]
  C --> D[Whisper decode]
  D --> E{Unsupported language or empty?}
  E -->|yes| F[One ASR retry]
  E -->|no| G[Deterministic correction]
  F --> G
  G --> H{Uncertain repairable terms?}
  H -->|yes| I[Optional local neural repair]
  H -->|no| J[Transcript review]
  I --> J
  J -->|confirm/edit| K[Cognitive routing and retrieval]
  J -->|discard| Z[No answer or save]
  B -->|typed| K
  K --> L{Direct or neural}
  L -->|direct| R[Complete written answer]
  L -->|neural| M[Context and request build]
  M --> N[Runtime readiness / engine gate / model load]
  N --> O[Prefill]
  O --> P[First content / decode / final content]
  P --> Q[Response validation and turn completion]
  Q --> R
  P -. guarded optional complete-prefix overlap .-> S[Speech preparation]
  R --> S
  S --> T[Voice readiness / render / visemes]
  T --> U[Queue full text and playback-ready event]
  U --> V[Playback / cancellation / worker completion]
  R -->|speech disabled| V
```

| Requested stage | Measurement/limitation |
|---|---|
| 1 submission | Monotonic worker enqueue; submission_to_worker_ms. Excludes pre-enqueue typing/UI work. |
| 2 recording completion | record_return_ms from input, capture_including_cues_ms (capture helper includes cues), record_total_ms. Not exact last audio sample timestamp. |
| 3 ASR init | asr_model_cold and asr_init_ms, including local cached model initialization when cold. |
| 4 preprocessing | microphone_setup_ms, audio_preprocess_ms for actual record path; synthetic capture deliberately has no microphone values. |
| 5 transcription | asr_passes_ms per actual completed pass and asr_total_ms aggregate. Includes lazy segment iteration. |
| 6 repair/retry | asr_passes_ms length counts retries even if text unchanged; repair_attempts, transcript_suggestion_ms, transcript_repair_ms. Repair attempt is separate from answer call count; not proof of successful inference. |
| 7 review | review_backend_ready_ms, backend_review_to_confirmation_submit_ms, confirmation_queue_ms. Backend-ready to submission includes delivery/UI scheduling; simulated review not actual human time. Physical timestamps needed for exact user-only review. |
| 8 routing | routing_context_and_reply_ms inclusive; no isolated cognitive routing clock yet. Direct response has no model call. Do not subtract overlapping phases as if independent. |
| 9 retrieval | existing context_stats retrieval_ms/context_ms; latter includes retrieval and other context work. |
| 10 prompt construction | request_build_ms from adapter entry to request-ready includes prompt/context projection, encoding, request setup. |
| 11 neural init | existing Ollama load_duration ns; readiness/recovery included in request transport/gate, separately observed via runtime baseline; no true startup split yet. |
| 12 prefill | Ollama prompt_eval_count/duration ns. |
| 13 first generated token | http_first_text_seconds if native stream; first nonempty visible content proxy, not exact first generated token. |
| 14 final generated token | http_last_visible_text_seconds and request_to_response_complete_ms; last delivered visible change not exact token; nonstream missing. |
| 15 postprocessing | response_validation_ms until metrics assembly (nonstream JSON decoding included in response completion); session reply timer inclusive. |
| 16 TTS init | per-engine readiness_check_ms; voice_engine_reused. Cold worker initialization is combined with synthesis; child protocol has no separate internal initialization timestamp. |
| 17 synthesis | existing per-engine synthesis_ms; new viseme_ms separate. Legacy voice metrics may include previous audio fields; inspect route, cache/reuse and current stage together; overlap paths do not expose complete per-chunk metrics. |
| 18 first audible | first_audible_ms explicitly null; playback_ready_from_input_ms / first_playback_ready_ms are event readiness proxies, not audible output. |
| 19 completion | worker_complete_from_input_ms and speech_prepare_and_play_ms; playback timing existing; includes cancellation/worker cleanup up to idle, not OS cleanup after idle. |
| 20 cancellation | speech_cancelled, cancel_request_to_worker_complete_ms when Stop talking invoked; audio cancellation only, not LLM generation cancellation. |
| total | Worker trace includes recording and review; distinguish compute and human review. No physical end-to-end proof. |

Two added synthetic regression methods verify retry count, separate review/typed trace, unchanged raw model answer and timing fields. Existing /timings now exposes pipeline alongside existing voice/context/model fields. No change to timing thresholds, test fixtures or approved assets. Diagnostic support is partial by design: explicit null/proxy rather than fabricating actual tokens or audible audio, and no new internal voice-worker protocol or architecture redesign in 1E-A. Full actual stage validation awaits physical and paired CI evidence.

## Newly executed hosted speech and synthesis evidence

Exact instrumentation build [original live speech 48049208311](https://github.com/BitsTested/Mia/actions/runs/48049208311) job 147418226319 terminal FAILURE. [Raw 11 transcripts and timing](evidence/092-1ea/hosted-original-speech.json), actual hosted Whisper Base load 581.121ms; 6/7 legacy scored (noisy Spanish fails), 0/4 exploratory. Three keyword positives corrupt counts: English three -> free (clean and interrupted) and Spanish tres -> plus. Short Spanish passed in this run; historical results were variable. These are original grader results, not 6/7 semantic correctness. All per-row times ms and actual text retained.

| Case | Actual transcript | ASR ms | Legacy |
|---|---|---:|---|
| clean_english | The blue garden has free flowers. | 902.686 | pass |
| clean_spanish | el jardín azul tiene plus flores. | 3186.468 | pass |
| quiet_english | The blue garden has three flowers. | 1391.934 | pass |
| spanish_background_noise | El jardín a Ullty en el presplores. | 3428.234 | fail |
| interrupted_english | The blue garden, the free flowers. | 1411.897 | pass |
| short_spanish | Hola, buenos días. | 2677.973 | pass |
| longer_british_english | Please do not send 12 messages. Save the summary for Thursday morning. | 1519.754 | pass |
| mixed_language | Please open the window. It is Westier Alapuerta. | 1521.906 | fail |
| philly_colloquial_synthetic | That's all his eyes, but you are drawn in. | 1451.457 | fail |
| venezuelan_vocab_synthetic | y papá, eso está bien. | 1489.87 | fail |
| regional_code_switch_synthetic | Y papá, no quiero. Adjol. | 1494.677 | fail |

All 11 duration distribution (not matched human, first recognition may warm internal caches): {"n":11,"min":902.686,"median":1494.677,"p95":3428.234,"max":3428.234}; 9/11 under aspirational 3s. No inference repair or review here; exact production session retry/repair will be observed separately. Historical sequential speech evidence [6.1 raw](evidence/6/sequential-146302850476.jsonl): 623.801ms load, two confirmed ASR/review 1472.860/1579.659ms; neural 127.965s cold then 59.692s resident warm; wrong recognized translations 0/2 intended, cancelled cases 2/2; historical matched typed verified 4/4 vs recognized 0/4. No claim new human ASR quality or latency improvement.

Exact [Windows hosted synthesis 48049208250](https://github.com/BitsTested/Mia/actions/runs/48049208250) job 147418226295 terminal SUCCESS. [18 raw synthesis observations](evidence/092-1ea/hosted-neural-voice.json). Four standalone and six regional wave checks pass; eight warm-renderer trials. Dora Kokoro ONNX multilingual, Claude Piper Mexican Spanish es_MX voice; regional phoneme transforms and language routing are bounded approximation, no Venezuelan voice training. Regional English/Spanish/mixed actual WAV output not proof of authentic accent. Cold/warm reuse: Dora ES new worker 2956.358ms vs repeated 1588.229ms; Claude ES new worker 1199.289ms vs repeated 189.120ms, same hosted job. Four standalone renders 1247.120–2966.902ms. Regional wave synthesis 168.003–3046.611ms. Do not combine these independent timings with neural totals as if one device or matched interaction. Voice readiness/file hash work and visemes are separate possible costs. Exact on-device audible onset and listener quality unknown.

## Exact paired hosted diagnostics and regression

New [1E-A pipeline workflow 48049428796](https://github.com/BitsTested/Mia/actions/runs/48049428796), QA `d9bebbaa49678abe334f656ac5d250d574a958ec`, runtime blobs equal `e6f87f3843b8376915f763fdc44b9437202c0772`. Six matched prompts (ordinary EN, ordinary ES, mixed, memory EN/ES, reasoning), 2 repeats in alternating order, 24 rows planned. Actual Base transcribe with generated eSpeak PCM (not human input or microphone), actual DesktopSession listen/confirm/respond, identical explicitly confirmed reference text, exact raw recognition and simulated edit separately logged; no TTS in this arm. No forced unload; record actual /ps before/after, cold only if not loaded, warm residency not KV cache proof. Raw rows incrementally written and printed; workflow fails on collection errors, not a replacement for cognitive or speech graders. Separate unchanged frozen strict speech job. Job states at checkpoint:
```json
[
  {
    "id": 147418976251,
    "name": "strict-speech",
    "status": "completed",
    "conclusion": "failure"
  },
  {
    "id": 147418976642,
    "name": "pipeline",
    "status": "in_progress",
    "conclusion": null
  }
]
```

| Workflow | Run | Status |
|---|---|---|
| MIA live language baseline | [48049208281](https://github.com/BitsTested/Mia/actions/runs/48049208281) | in_progress |
| MIA desktop smoke test | [48049208315](https://github.com/BitsTested/Mia/actions/runs/48049208315) | in_progress |
| MIA 4B.1 language and provenance | [48049208261](https://github.com/BitsTested/Mia/actions/runs/48049208261) | in_progress |
| MIA handheld cognitive tiers | [48049208237](https://github.com/BitsTested/Mia/actions/runs/48049208237) | in_progress |
| MIA cognitive tests | [48049208217](https://github.com/BitsTested/Mia/actions/runs/48049208217) | completed/success |
| MIA 0.9.2 scoped prompt matched evaluation | [48049208266](https://github.com/BitsTested/Mia/actions/runs/48049208266) | in_progress |
| MIA live speech baseline | [48049208311](https://github.com/BitsTested/Mia/actions/runs/48049208311) | completed/failure |
| MIA actual neural voice validation | [48049208250](https://github.com/BitsTested/Mia/actions/runs/48049208250) | completed/success |
| MIA memory stress and real recall | [48049208346](https://github.com/BitsTested/Mia/actions/runs/48049208346) | in_progress |
| MIA 1D.6 original and independent held-out conflict validation | [48049208235](https://github.com/BitsTested/Mia/actions/runs/48049208235) | completed/success |
| MIA cognitive tests | [48049220741](https://github.com/BitsTested/Mia/actions/runs/48049220741) | completed/success |
| MIA 1E-A integrated pipeline diagnostics | [48049428796](https://github.com/BitsTested/Mia/actions/runs/48049428796) | in_progress |
| MIA cognitive tests | [48049428705](https://github.com/BitsTested/Mia/actions/runs/48049428705) | completed/success |
| MIA cognitive tests | [48049441070](https://github.com/BitsTested/Mia/actions/runs/48049441070) | completed/success |

Exact production cognitive push 48049208217 job 147418226032 success, two full 454-test runs, 453 pass/one platform skip, JS 11/11 and deterministic battery 33/33, two new diagnostic tests. Original speech failure retained; synthesis success not physical. Other nonterminal workflows and 24-row matched diagnostic must reach terminal state and actual generated/recognized output must be inspected. No assertion that 88/88 baseline remains validated on new SHA until exact new full bilingual suite is terminal and audited. Previous 1D baseline untouched, never reclassify known broad factual/recall failures. No extra duplicate reruns while active.

## Physical collection plan (separate authorization required)

Use primary white Xbox Ally Ryzen Z2 A 16 GB shared RAM (not AI Z2 Extreme/X); Steam Deck and higher-performance Windows handhelds separate. Follow [6.1 physical protocol](6_1_PHYSICAL_SPEECH_PROTOCOL.md), [1B diagnostic corrections](092_1B_DIAGNOSTIC_CORRECTIONS.md). No release, install, hardware tuning or external runtime changes authorized by this report. Close MIA before private backup. Verify candidate archive/tree and source hashes independently, make protected offline copy of installed source, profiles/shared memory/preferences and approved caches; existing manual backup is unencrypted. Rehearse rollback on a disposable copy, not live data.

Read-only Windows PowerShell (run in verified application folder; no admin or process modifications):
```powershell
Get-CimInstance Win32_ComputerSystem | Select-Object Manufacturer,Model,TotalPhysicalMemory
Get-CimInstance Win32_Processor | Select-Object Name,NumberOfCores,NumberOfLogicalProcessors
Get-CimInstance Win32_VideoController | Select-Object Name,DriverVersion
Get-Content .\MIA-VERSION.txt
Get-FileHash .\mia_mind.py,.\mia_desktop_session.py,.\mia_voice.py,.\mia_neural_voice.py -Algorithm SHA256
Invoke-RestMethod http://127.0.0.1:11434/api/version
Invoke-RestMethod http://127.0.0.1:11434/api/tags | ConvertTo-Json -Depth 6
Invoke-RestMethod http://127.0.0.1:11434/api/ps | ConvertTo-Json -Depth 6
```
Expected JSON installed tag Qwen3-4B-Instruct-2507 Q4_K_M with pinned digest 0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0; /ps model name, digest, context length, size/size_vram and expiry if resident, empty list when unloaded; absence/invalid or mismatched remains unknown. GPU bytes >0 only means placement, not Vulkan or utilization. Existing MIA menu Inference performance > Read-only runtime baseline records schema v2, ownership, installed digest, two residency samples, requested options, server discovery and generation; no model-specific runner attribution unless established. Use Performance timings /timings after each test; capture actual CPU/GPU process utilization via Windows Task Manager Performance/Details (GPU engine and GPU shared memory) or Linux equivalent. Confirm digest/generation/time correlation and actual offload log if available; unknown if unavailable. No process name/paths or private audio in public evidence. Default 8192 auto context/threads/layers, 5m retention; record actual requested values, existing power mode, TDP, battery/AC, thermal, available memory. Do not set MIA_GPU_LAYERS, MIA_VULKAN or any tuning flag; no forced unload or restart of external Ollama.

Backup and rollback commands only after separate installation authorization: existing Backup-MIA.cmd or python mia_maintenance.py backup (verified SQLite owner/profile/shared backups); additionally protected copy of installed source and local data, do not commit. Existing source rollback only if appropriate verified journal exists: python mia_maintenance.py rollback; interrupted source transaction recover via python mia_maintenance.py recover; neither restores migrated database; retain pre-install DBs and source separately, follow exact approved rollback plan. Do not run Update-MIA.cmd to install unapproved branch. Launch normal Start-MIA.cmd/shortcut on approved verified isolated candidate; no manual routine inference commands for user.

Test disposable synthetic profile: separate typed silent, typed spoken, confirmed spoken silent, confirmed spoken with audio, same text and context. Record at least one naturally cold observation per engine and >=5 warm repeats per fixed prompt, full raw results including timeouts, no force unload; actual review interval and user-confirmed exact input separate. Original six paired prompts plus 24 bilingual/Spanglish/regional independent utterances in 6.1 protocol, >=2 repeats quiet/noise, consenting speakers. Log start recording, last capture, review shown, confirm, text visible, audio heard, completion and stop via local stopwatch/recording only with consent. Distinguish capture cue and audio readiness from actual audible onset. No private recordings uploaded. Check cancellation during synthesis and playback: full text retained, no stale audio, no unconfirmed command or memory save. Report actual CPU/GPU/RAM pressure and thermal behavior for sequential vs existing guarded opt-in overlap only if separately approved. Stop on warning/overheat/crash, lost confirmation, integrity/rollback failure. Report n/min/median/p95/max for each route/cold-warm, actual generated text/ASR raw and confirmed text, answer/repair/decode calls. Do not average away ordinary slow cases. No claim physical validation.

## Evidence-supported proposed 1E-B (not authorized)

1. Preserve 1D behavior and baseline; obtain terminal exact CI and audit 88 actual responses. Confirm matched pipeline rows and raw recognition before any redesign. Correct demonstrated diagnostic faults only under 1E-A. Obtain physical baseline separately.
2. Highest measured ordinary text bottleneck is prefill: baseline ordinary median 95.851s vs Scoped 61.139s, median share 92.70%/90.99%, 0/8 each under15; model-load ~0.123/0.154s. No measured current Ally phase allocation. Use actual placement and context/cache evidence to guide separate 1B/1C tuning authorization; no model/default changes here.
3. Inspect actual repair frequency and wall time in matched session, preserve sensitive words and explicit review. Remove redundant repair/retry only if controlled evidence supports it, no silent automatic acceptance, no changes to Base. Measure recognition quality separately from downstream text quality; original strict failures remain.
4. Compare existing sequential and guarded complete-prefix overlap with actual full answer and audio readiness; current stream partial text can appear before full answer, early speech may play prefix before tail prepared. The owner wants one coordinated wait, complete written reply and corresponding audio; test internal buffering and warm renderer without exposing incomplete UI or stale audio. Evaluate incremental synthesis only on stable complete portions, verify exact final text equivalence and cancellation; no premature audible output. Avoid overlap on shared memory/CPU when headroom uncertain, preserve fallback and explicit control. Do not promise gains; TTS may overlap but dominant prefill precedes first token, so no blind redesign.
5. Retain targets <1s deterministic (zero model calls), ordinary warm neural <15s, warm ASR <3s aspirational, no semantic reversals or unnecessary inference, full bilingual regression and physical backend proof. Report min/median/p95/max and all failures. Broader general recall/factual, date localization, voice quality, updater and walking release gates remain separately unresolved. No 1E-B implementation begun.

## Resumable disposition

Instrumentation and diagnostic workflow submitted; exact-production full terminal regression, paired actual 24-row diagnostics and strict speech results outstanding at this snapshot. First incomplete objective: recover these terminal jobs, archive all rows and manually review actual responses including any rejection/failure; validate diagnostic timing semantics and no regression, then submit bounded 1E-A for independent management. If job fails before collection, correct demonstrated QA setup only (pinned local Base cache path may require explicit snapshot resolution; do not change production model). Do not repeat completed jobs or advance to 1E-B. Physical access unavailable, hosted evidence not Ally/Deck proof. Both master handoffs synchronized at following documentation checkpoint; Word history structurally preserved, visual rendering unavailable connector-only. No merge, release, stable promotion or tuning.


## 1E-A — exact regression and strict speech checkpoint (2026-12-08 UTC)

Exact production `e6f87f3843b8376915f763fdc44b9437202c0772` bilingual job run [48049208235](https://github.com/BitsTested/Mia/actions/runs/48049208235) SUCCESS both modes. Archived all 88 actual rows and per-case worker review in [Compact](evidence/092-1ea/bilingual-compact.json) and [Scoped](evidence/092-1ea/bilingual-scoped.json). Each mode: 44/44 mechanical, 42 complete semantic passes, two unchanged mixed-date presentation partials, zero semantic failures; 43 answers, prompts and evidence identical per mode to approved baseline, one changed Spanish ice-density explanation per mode manually reviewed as correct. 56/56 direct zero-call subsecond; Compact direct median 2.2685 ms, p95 8.730, max 9.485; Scoped median 1.9205 ms, p95 10.750, max 25.924. Neural 16 per mode: Compact median 5.929356 s, max 141.064270 s; Scoped median 4.9387875 s, max 74.334658 s. Ordinary latency remains unresolved; no physical claim. Exact cognitive push/PR, desktop, memory and provenance jobs successful; handheld OS proxies passed, one CPU tier pending at observation; baseline language and matched-novel jobs pending. Frozen strict speech job 147418976251 FAILED 2/7 each baseline/candidate and 0/3 exploratory, with numeric/action/language errors retained; [raw strict evidence](evidence/092-1ea/hosted-strict-speech.json). New pipeline job 147418976642 in progress, installation and isolated CPU engine startup passed; no new matched rows recovered yet. First incomplete objective: recover terminal pipeline and remaining exact CI, inspect/archive actual rows and confirm diagnostic semantics. Do not rerun successful jobs, change models, tune hardware, begin 1E-B, merge, or release. Independent review after evidence recovery. Physical Ally Z2 A/16 GB remains unavailable.
