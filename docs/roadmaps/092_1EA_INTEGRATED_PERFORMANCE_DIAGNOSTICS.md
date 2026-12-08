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
