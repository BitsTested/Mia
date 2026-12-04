# MIA-Qwen V1 — Handheld Cognitive Optimization

Target: base ROG Xbox Ally (Z2 A, 16 GB shared RAM), and other memory- and power-constrained gaming PCs. Do not assume a discrete GPU or a supported NPU. Keep the original quantized Qwen3-4B-Instruct-2507 model available.

## 0.8.2 native performance laboratory (experimental)

Open **Menu → Inference performance → GPU and RAM diagnostics** after a neural reply. Read the actual local Ollama version, OS-visible and available RAM, reported loaded-model allocation from `/api/ps`, requested runner options, and whether MIA owns the server. A positive reported GPU allocation is evidence of placement, not a GPU utilization percentage or proof of Vulkan. Missing fields are unknown, not CPU-only. See [Ollama hardware support](https://docs.ollama.com/gpu) and [running models API](https://docs.ollama.com/api/ps).

**Run local comparison (experimental)** runs three identical short synthetic prompt checks per preset: automatic 8192, CPU-only 4 and 8 threads at 8192, requested hybrid 16 GPU layers with 4 CPU threads at 8192, and automatic 4096 (benchmark-only). The detailed report remains in RAM; the chat displays subsequent-turn medians, quality flags and observed placements. No private profile memory is sent, no model is downloaded, no preset is automatically promoted. The probes are short instruction-following checks, not a full bilingual cognition or recall benchmark. Full CLI evaluation now samples reported allocation and available RAM before and after each live turn. The samples are not peak memory or power measurements.

The session-only controls permit switching automatic/CPU/hybrid requests and restoring startup inference options without touching profiles or replacing model weights. A new request may reload the model. Do not infer that a requested hybrid configuration was achieved. Keep normal context at 8192 until the 4096 candidate passes recall/context tests.

**Request Vulkan / Disable Vulkan** restart only an Ollama process that this MIA instance started, after confirmation. If an external service is already running, MIA refuses to stop or reconfigure it. A failed startup attempts to restore the previous owned launch configuration. A successful inventory response is not proof of successful inference. Vulkan availability and actual backend must be verified from the installed engine's diagnostic logs and actual inference; newer Ollama versions may enable Vulkan by default when installed. Do not change system drivers, firmware, power limits or external Ollama settings automatically.

Record the physical Ally's power mode, OS-visible/available RAM, installed Ollama version, actual allocation and backend evidence, exact model digest, first and later turn latencies and speech timings. Run at a consistent power mode with other heavy apps closed. Compare Vulkan enabled/disabled only where the engine can be safely restarted, and run full quality checks before changing the default. No physical GPU results are claimed by the Windows/Linux CI proxies.

## Measure before changing defaults

Close the desktop application and other heavy workloads. Use the installed Ollama server and model; no automatic downloads or changes to the installed model, server, power limits, or private databases.

From the candidate source folder in PowerShell:

```powershell
python evaluate_handheld.py --profile baseline --power-mode 15W --output baseline-15w.json
python evaluate_handheld.py --profile compact-auto --power-mode 15W --output compact-auto-15w.json
python evaluate_handheld.py --profile compact-4 --power-mode 15W --output compact-4-15w.json
python evaluate_handheld.py --profile compact-8 --power-mode 15W --output compact-8-15w.json
```

Optional full-2, full-4 and full-8 profiles vary thread count at the current context size. Run each configuration repeatedly under comparable conditions. Reports capture the Ollama version, model digest, quantization and the server's model and VRAM allocation at the end of the run. Record available system RAM, driver/runtime version and observed power mode. Repeat at the owner's normal plugged-in setting. These synthetic benchmarks measure model behavior. Use the desktop acceptance tests to measure audio and power behavior.

Use `--stream-timings` to measure time from submitting the HTTP request to the first nonblank answer text. Keep that flag consistent for a comparison. Use `--layout legacy` and `--layout native` to compare the original JSON-wrapped request with the native user message on the same model and generation settings. Record the first turn separately: it may already have a resident model. `--cold-turns` asks Ollama to unload after each measured turn. Use an isolated benchmark server for that option. A cold runner can still benefit from the operating system's file cache. Compare load, prompt and decode durations alongside wall time. Ollama's prompt token count can include reused prefix tokens, so the derived prompt token rate may overstate the compute rate.

The grading checks final-number and code-only format directly, limits the session acknowledgement to `OK` with optional punctuation, and requires the translation to preserve the instruction against sending the specified number of messages right now. Read the recorded responses for correctness beyond the automatic checks.

The Venezuelan localization check accepts `¡qué nota!` as an expression of delight when paired with an informal address such as `pana` or `chamo`. It rejects explicit negation of the compliment. [ASALE Diccionario de americanismos, «nota»](https://www.asale.org/damer/nota)

Compare errors, correctness, manually reviewed responses, output truncation, prompt processing and decode throughput before selecting a faster configuration. The 4096-token option can truncate evidence from a long prompt; validate retrieval and memory separately before using it in production. Thread tuning can be irrelevant on a GPU. Keep the current 8192-token/default-thread configuration until tested. Do not force GPU offload or change drivers. Test actual GPU backend compatibility separately.

## Two primary regression targets

| Tier | ROG Xbox Ally (Z2 A) | Steam Deck LCD/OLED |
|---|---|---|
| Shared cognitive | Windows Python 3.12 CI | Linux Python 3.12 CI (Ubuntu proxy, not SteamOS) |
| Inference A/B | Same fixed synthetic questions and exact model digest | Same questions and digest |
| Constrained CI | Four CPU quota / 10 GiB container, no GPU | Same shared proxy, not a hardware emulation |
| Physical gate | Windows audio, touch, controller, external keyboard, dock, update and rollback | SteamOS compatibility, Linux audio, controller and desktop/game mode, dock, updates and rollback |
| Performance gate | Measured on actual Ally at recorded power | Measured on actual Deck at recorded power |

The compact system prompt removes redundant prose while keeping the full prior prompt selectable for benchmark comparison. Context packing uses exact serialized item sizes; retrieval keeps ranking and tie order. These changes reduce avoidable processing, but the speedup is not established by source size alone. Test compact versus full at identical context/thread settings before promoting a stable build.

Run the A/B tests on each physical system with the local model already installed:

```shell
python evaluate_handheld.py --target ally-z2a --profile baseline --prompt full --power-mode 15W --output ally-full.json
python evaluate_handheld.py --target ally-z2a --profile baseline --prompt compact --power-mode 15W --output ally-compact.json
python3 evaluate_handheld.py --target steam-deck --profile baseline --prompt full --power-mode 15W --output deck-full.json
python3 evaluate_handheld.py --target steam-deck --profile baseline --prompt compact --power-mode 15W --output deck-compact.json
```

The target flag is a report label, not automatic device identification. Keep reports separate. Inspect quality failures, model load time, prompt tokens, decode rate, length limits, and subsequent-turn medians. Ubuntu CI cannot certify SteamOS-specific functionality. Linux playback and controller support are not yet complete; do not advertise full Steam Deck parity until those gates pass.

## Quality and hardware gates

1. Retain the existing live language, memory, speech, desktop, update and rollback gates. Expand to a versioned MCB-100 with held-out prompts and separate model-only versus integrated results.
2. Measure end-to-end Send-to-first-audible-word and total completion time on the physical Ally, including cold/warm voice generation. Initial targets: under 60 seconds for ordinary spoken turns, then 10–20 seconds; targets, not achieved claims. Do not replace quality artwork, voice, or memory to obtain a faster score.
3. Explore compact context and verified GPU acceleration before changing weights. Evaluate lighter and quantized candidate models against the same held-out tests, preserving the current model as rollback.
4. Curate synthetic, licensed or explicitly approved training examples covering concise bilingual conversation, reasoning, uncertainty, contextual correction, and instruction following. Keep training/validation/test splits disjoint; never automatically export private conversations, personal memories, or recordings. Do not train on benchmark answers.
5. Train LoRA/QLoRA adapters on appropriate external compute, then validate a compatible quantized export locally. Fine-tuning is an experiment, not a guarantee of faster inference at equal model size. No training or model distribution is authorized merely by this plan.
6. Keep performance reports and model digests versioned, but never commit hardware reports that include private information. New production presets require evidence on the intended device and all relevant regressions. No stable release before the repository's AGENTS.md gates pass.
