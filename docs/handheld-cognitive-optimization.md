# MIA-Qwen V1 — Handheld Cognitive Optimization

Target: base ROG Xbox Ally (Z2 A, 16 GB shared RAM), and other memory- and power-constrained gaming PCs. Do not assume a discrete GPU or a supported NPU. Keep the original quantized Qwen3-4B-Instruct-2507 model available.

## Measure before changing defaults

Close the desktop application and other heavy workloads. Use the installed Ollama server and model; no automatic downloads or changes to the installed model, server, power limits, or private databases.

From the candidate source folder in PowerShell:

```powershell
python evaluate_handheld.py --profile baseline --power-mode 15W --output baseline-15w.json
python evaluate_handheld.py --profile compact-auto --power-mode 15W --output compact-auto-15w.json
python evaluate_handheld.py --profile compact-4 --power-mode 15W --output compact-4-15w.json
python evaluate_handheld.py --profile compact-8 --power-mode 15W --output compact-8-15w.json
```

Optional full-4 and full-8 profiles isolate the thread comparison at the current context size. Run each configuration repeatedly under comparable conditions. Do not assume the first request was cold or every subsequent request was warm: inspect load_duration, prompt_eval_duration, eval_duration and actual token counts. Record whether Ollama is using CPU or GPU (ollama ps), available system RAM, driver/runtime version and observed power mode. Repeat at the owner's normal plugged-in power setting. This is a local synthetic model benchmark, not a desktop audio or hardware power benchmark.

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
