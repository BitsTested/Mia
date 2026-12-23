## [Phase II laboratory checkpoint](PHASE2_HANDOFF.md) · 23 December 2026

The lab now uses bounded session revisions, reported actor and owner information, conditional calculation checks, observed software state, gated idle maintenance and a separate action evidence check. The detector missed all six serious holdout hazards. Two later routing studies are diagnostic only.

### Prior checkpoint

# Isolated MIA 0.9.6 laboratory

No production hook. The research branch descends from 41397c6. The experiment uses the same pinned Qwen3 4B Instruct 2507 Q4_K_M GGUF as the previous application. The earlier [model and backend comparisons](../roadmaps/096_ARCHITECTURE_VALIDATION.md) found no authorized replacement. This branch changes neither the model nor the inference service used by the installed application.

## Boundaries

| Stage | Implementation and lifecycle |
|---|---|
| Input | Typed input or local DSP and multilingual Whisper Base int8. Only a live ticket with a separate approval can turn a draft into a submitted utterance. A language probability is not confidence in a name, quantity or negation. [Speech](SPEECH_AND_EMBODIMENT.md) |
| Coordination | [Session](../../cognitive_lab/session.py) serializes one request per operator, uses an independent bounded control object and dispatches inference away from the input loop. No reflection while busy. No ambient observation. |
| Identity | [Monitor](../../cognitive_lab/monitor.py) holds MIA's software identity, observed capabilities, elapsed session time and deltas. The version and authorized tool surface are application facts. The monitor does not infer an installed model from fluent text. In CPU harnesses the inventory is verified before startup. A configured model name alone does not prove residency. Missing observations remain unknown. |
| Memory | The [private ledger](MEMORY_SYSTEM.md) stores explicit records, including autobiographical milestones, procedures and preferences. No import of the installed profile. Only a confirmed style from the designated owner slot can persist through the lab preference path. Approved identity comes from the application, not the ledger. |
| Context | [Workspace](../../cognitive_lab/workspace.py) selects cards with provenance. User and stored reports remain data. Only one explicitly referenced previous delivered answer can be supplied and it is marked unverified. Current question is never truncated. [Selection and verification](GLOBAL_WORKSPACE.md) |
| Model | [Owned CPU adapter](../../qa/cognitive/owned.py) verifies the local model manifest, blob and executable, uses a fresh loopback port, a native key, restricted environment, one server and one slot. [Engine](../../cognitive_lab/engine.py) uses MIA's stream reader and output contract. No network inference or cloud fallback. Only a private process group launched here is terminated. |
| Output | The generator has no direct path to actions, state changes or speech playback. Validate termination, attributed frames, model format, restrictions, confirmed observations and conflicts. On failure, preserve only the non-cancelled operator premise in volatile context. Deferred memory commit requires an active request token. The console suppresses model terminal control characters. |
| Speech and embodiment | The synthetic pipeline exercises existing voice code after acceptance. Avatar cues take the real source-position clock for PCM mouth poses, and emit no talking cue without an audio position. A low-confidence draft stays in review. The lab never forces the installed avatar to perform an action. No changes to art, body proportions, exercise or walking cadence. |
| Review | Profile-specific Tk inspector, bounded high-level traces and [offline dashboard](DASHBOARD.md). Evidence logs are synthetic QA only. No real conversation logging or private reasoning required. |

## Engineering entry points

Run from a checkout with a separate trusted lab directory. These are engineering commands. There is no Director installation or playtest request.

```sh
python -m cognitive_lab.device --detailed --profile balanced
python -m cognitive_lab --help
python -m unittest discover -s tests -p 'test_lab*.py'
python qa/cognitive/components.py
python qa/cognitive/report.py
```

The optional Linux console takes a previously verified CPU server executable and isolated model store as positional arguments. Use only the exact binary archives pinned in the [workflow](../../.github/workflows/096-cognitive-lab.yml) in a trusted environment. The loader verifies executable and model identities but cannot authenticate neighboring libraries supplied by an arbitrary local directory. Native is the default in this isolated comparison harness. Ollama is selected with `--runtime ollama`. Default ledger is destroyed at shutdown. Explicit `--lab-home` and `--owner` select a separate private research profile. Start a new process and engine for a different owner. Each process can select another experimental policy between turns with `/profile`, while native process thread count is fixed at startup. A policy switch never authorizes live GPU execution.

The console is a diagnostic client, not a replacement for the approved one-click desktop. The interface to the pipeline and the live console have different capabilities. Microphone testing uses Session methods and a dedicated QA adapter. The console has no live microphone, speakers, camera or action tools. Predictions and reflection can be evaluated via the control API. No scheduled service is installed.

## Operational state and continuity

A control observation is drawn only from the trusted host. A change from unknown to verified or verified to unavailable records the old and new values, field, timestamp, consequence and check. Unchanged samples have no cost beyond comparison. The host may supply the prior confirmed closure time. A gap is elapsed wall time, not an observation during shutdown. Clock rollback produces an unknown gap. The console does not silently persist timestamps. Instrumented change detection is not evidence of general self-knowledge. Linux command-line resource selection samples the device on start and on profile selection. The Windows trial API rechecks before allocation. There is no installed autonomous monitor.

The app and lab share persona intent. The grounded arm makes MIA's role as a local software companion explicit, keeps natural English and Venezuelan Spanish, and prevents observations from being fabricated by design in the sensor layer. Generation can still misrepresent these facts. Delivery preferences are operator-approved and finite. Recovery tone is calmer for up to a minute after a failed operation when a style is enabled. Attention display decays exponentially. There is no simulated need to remain running and no manipulation of the operator. Learned style is independent of speech locale. Human listening, audiovisual expression, prosody and longitudinal character consistency remain untested.

[Hardware policy](HARDWARE_BASELINE.md) · [Control and reflection](GOAL_MANAGEMENT.md) · [Security boundaries](SAFETY_AND_CONTROL.md) · [Scientific rationale](RESEARCH_FOUNDATION.md) · [Results](BENCHMARK_RESULTS.md)
