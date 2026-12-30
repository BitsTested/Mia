# Four-thread follow-up · 14 raw engine pairs

[Workflow 51279265864](https://github.com/BitsTested/Mia/actions/runs/51279265864) · [Exact source cd1c928](https://github.com/BitsTested/Mia/commit/cd1c92832b961932a249b30501b57ba88c69acfe) · [AMD block answers](block-0/runs.jsonl) · [Intel block answers](block-1/runs.jsonl)

Both public Ubuntu jobs completed successfully, 28 live CPU generations and no retry, timeout or output limit. Each job ran both engines sequentially on the same four-logical-CPU host and seven distinct prompts. Engine order was reversed between jobs. Each block started each engine unloaded. Both used the same verified Qwen3 4B Instruct 2507 Q4_K_M GGUF, greedy raw ChatML, seed 42, single slot, 2,048 context, 512 batch, four CPU threads, zero GPU layers and up to 128 generated tokens. Prefix reuse was 37 tokens on all warm calls. The raw prompt SHA-256, total and uncached prompt counts matched within every pair. No MIA routing, contextual memory, mandatory output checker, audio, display or full conversation history is included. All speed numbers are hosted model measurements.

**The native server finished sooner in all fourteen pairs.** Both engines passed nine of fourteen strict semantic checks. In six pairs the actual answer text was identical, including five warm cases whose median fell from 5.348 to 3.835 s. Different generation lengths also influenced wall time on several pairs. On the longest Ollama response the two answers contained 79 and 46 generated tokens. The timing advantage merits continued isolated qualification. It does not establish safety, offline package, application, Windows or target-device acceptance.

| Metric | Ollama 0.15.6 | llama.cpp b13171 --no-repack |
|---|---:|---:|
| Two cold calls median / maximum, s | 10.603 / 11.357 | 8.660 / 10.622 |
| Warm median / p95 / maximum, s | 5.085 / 11.618 / 11.618 | 4.032 / 5.827 / 5.827 |
| Warm first text median / maximum, s | 1.714 / 2.448 | 0.546 / 0.832 |
| Warm new prompt tokens/s median | 20.546 | 58.615 |
| Warm generated tokens/s after first, median | 10.832 | 11.699 |
| Warm aggregate process RSS median / maximum, KiB | 3,238,106 / 3,252,468 | 2,830,228 / 2,830,572 |
| AMD EPYC 9V45, warm six median / max, s | 3.742 / 6.442 | 2.727 / 4.827 |
| Intel Xeon 6975P-C, warm six median / max, s | 6.252 / 11.618 | 5.101 / 5.827 |

Warm sample size is twelve per engine. Nearest-rank p95 equals the maximum. First text and full cold times include startup. Prompt speed uses new tokens alone. Decode speed uses generated count minus one divided by decode duration. Per-call process group RSS sums current server and child RSS, which can double count shared pages. Peak during startup and sustained memory pressure remain unmeasured.

## Manual assessment in prompt order

| Input | Ollama s | Native s | Both answers |
|---|---:|---:|---|
| 1 · Oven, cold | 11.357 | 10.622 | Fail. Start 18:55. Ollama suggests 19:00 and native suggests 19:40. |
| 2 · Pilas | 2.208 | 0.897 | Pass. Five new cells remain. |
| 3 · Unknown mug | 1.844 | 1.419 | Fail. Both invent blue with no evidence. |
| 4 · Piso mojado | 3.857 | 2.668 | Pass. Other sources of water remain possible. |
| 5 · Chairs | 3.628 | 2.786 | Pass. Twelve remain outside. |
| 6 · Receta | 6.442 | 4.827 | Pass. Add 200 mL. |
| 7 · Missed interview | 4.055 | 3.074 | Pass. Supportive wording suitable for a friend. |
| 8 · Tren, cold | 9.849 | 6.698 | Pass. Updated arrival 18:40. |
| 9 · Corrected boxes | 7.616 | 5.827 | Pass. Uses 12, giving 58 intact cups. |
| 10 · Reunión | 5.348 | 3.835 | Pass. Friendly opening question although slightly formal. |
| 11 · Bicycle tire | 4.822 | 4.230 | Pass. Ordinary alternative causes, no proof of tampering. |
| 12 · Cupos | 6.384 | 4.947 | Fail. Both begin “Sí, caben” before correctly concluding that 21 exceed 20. |
| 13 · Bakery | 11.618 | 5.824 | Fail. Both start with yes and then conclude no. Correct finish 17:10 after closing. |
| 14 · Bolsillo | 6.119 | 5.255 | Fail. Both invent a left pocket and button. |

Verified artifact ZIP digests before retaining the files from each block.

- [Block 0](https://github.com/BitsTested/Mia/actions/runs/51279265864/artifacts/17640340672) · SHA-256 `43870268db6203236e4b655cf49dd210e50976eba2afc9267a924603b4adf0c7`
- [Block 1](https://github.com/BitsTested/Mia/actions/runs/51279265864/artifacts/17638854307) · SHA-256 `c2c30e3bba781b48fec172e82be04f8f30fe7549b205d14608c5fdd018e7b4d3`
