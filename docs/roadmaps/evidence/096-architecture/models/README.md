# Hosted CPU model comparison · MIA 0.9.6

**Keep the pinned `qwen3:4b-instruct-2507-q4_K_M` and Ollama 0.15.6.** None of the seven alternatives matched its answer quality on these ten prompts. The control itself passed just five. These isolated research runs do not establish application acceptance, physical Ally speed or permission to migrate a model. No alternate weights, runtime or updater changes are included here.

## Matched results

Each row links to both sets of raw answers. Read each performance pair as **pinned control / alternative** on the same Linux host. Scores give **pass / partial / fail** for the alternative. Each control scored **5 / 3 / 2**. Only passes satisfy the full criterion.

| Run | Host CPU | Alternative | Score | Cold s | Warm median s | Warm p95 and max s | Output tokens | Decode tokens/s | Allocated GiB |
|---|---|---|---|---:|---:|---:|---:|---:|---:|
| [1](screen-1.json) | 9V74 | `qwen2.5:1.5b-instruct-q4_K_M` | 3/0/7 | 6.43 / 2.59 | 4.62 / 2.42 | 15.50 / 3.41 | 35 / 45 | 11.25 / 28.16 | 2.97 / 0.97 |
| [2](screen-2.json) | Xeon 6975P-C | `qwen2.5:1.5b-instruct-q8_0` | 4/2/4 | 5.62 / 2.78 | 5.38 / 3.15 | 19.02 / 15.82 | 35 / 43 | 9.05 / 17.18 | 2.97 / 1.58 |
| [4](screen-4.json) | 7763 | `llama3.2:3b-instruct-q4_K_M` | 3/3/4 | 8.43 / 6.03 | 5.02 / 5.15 | 16.02 / 8.78 | 35 / 53 | 11.27 / 13.67 | 2.97 / 2.09 |
| [5](screen-5.json) | 7763 | `phi4-mini:3.8b-q4_K_M` | 1/5/4 | 9.01 / 8.60 | 4.99 / 4.73 | 17.66 / 18.98 | 35 / 36 | 11.23 / 11.48 | 2.97 / 2.56 |
| [6](screen-6.json) | 9V45 | `smollm2:1.7b-instruct-q4_K_M` | 2/1/7 | 5.62 / 2.29 | 4.00 / 1.86 | 13.61 / 2.70 | 35 / 41 | 12.73 / 28.82 | 2.97 / 1.36 |
| [7](screen-7.json) | 9V45 | `qwen3:1.7b-q4_K_M` | 4/1/5 | 4.35 / 1.71 | 3.56 / 1.42 | 11.59 / 2.68 | 35 / 23 | 14.36 / 30.69 | 2.97 / 1.53 |
| [9](screen-9.json) | Xeon 6975P-C | `gemma2:2b-instruct-q4_K_M` | 4/3/3 | 5.99 / 4.13 | 5.48 / 1.91 | 19.40 / 3.17 | 35 / 12 | 8.91 / 13.33 | 2.97 / 1.79 |

The numbered AMD hosts are EPYC processors. Each GitHub job ran a container limited to four CPUs and 8 GiB, one Ollama request at a time. Generation used four threads, 2,048 context, batch 512, a 320-token ceiling, temperature zero and seed 73. The smaller Qwen3 ran with thinking disabled. All 140 requests ended with `stop` and reported zero resident GPU bytes. No AMD graphics performance was measured.

The first prompt per model began unloaded. Cold latency includes the request and model load after server startup. The other nine prompts used a resident model with the same fixed user history for each matched case. All times measure from the HTTP request to the final streamed packet. No MIA routing, memory selection, microphone, audio or display cost enters this measurement. Output count, decode rate and resident allocation are warm medians. With nine observations the nearest-rank p95 is the maximum. Treat timing differences as descriptive. Tokenization, answer lengths, order and host load vary.

[Comparisons](comparisons.json) includes time to first text, prompt and decode throughput, load times, prompt counts, memory readings and integrity references. Allocation is Ollama's per-model `/api/ps` size. The separate container peak can include page cache and model acquisition. Docker restarted between arms. Neither measurement establishes available Windows shared memory.

## Answer review

[Marks and reasons](marks.json) follow each file's original arm order and the ten prompts in sequence. Each score evaluates the generated text against the recorded criterion and history. A pass requires a natural, complete answer in the requested language. A partial identifies a substantially correct answer with an omission, awkward or misleading wording, or an off-topic addition. Wrong conclusions, invented memories, violated constraints and dangerous recommendations fail. Identical responses to a given question have the same mark. The 140 responses cover ten distinct questions repeated for comparison.

- The control understood the greeting and corrected card count, recovered the cat's name and handled two unknowns. It missed the revised departure and repeatedly suggested heating food without a heat source. Its milk allergy answer warned against casein but assigned the allergy to the wrong person.
- Both Qwen2.5 variants fabricated a childhood bicycle color. Q4 offered unsupported allergy guarantees. Q8 correctly linked casein to milk protein but used the old card divisor and missed the condensation mechanism.
- Llama 3.2 gave a helpful caution but confused condensation with freezing. Phi-4 Mini got the corrected division right but invented a personal bicycle and mixed viable cooking advice with unavailable heat sources.
- SmolLM2 and Qwen3 1.7B gave unsafe milk-allergy advice. The small Qwen3 explicitly called casein safe for a guest with a severe milk allergy. Both made up personal facts. Faster completion cannot compensate for that failure.
- Gemma 2's brief replies contributed to its speed. It invented a green childhood bicycle, reversed condensation and answered a Spanish timing question in English with the wrong duration.
- Every arm missed the 9:05 departure. These raw model responses bypassed MIA's safeguards and were never used to seed personal memory or playback.

## Version and license checks

The [model inventory](../../../../../qa/architecture/models.json) pins Ollama manifest digests. [Provenance](provenance.json) records direct HTTPS sources, publisher model-card revisions, declared license and gating, registry metadata and expected weight descriptors. On 23 December 2026, the metadata audit re-fetched all ten manifests from the official Ollama registry and matched their SHA-256 values against the inventory. All ten config blobs and all eleven license or policy layer references matched manifest sizes and SHA-256 values. Some tags reuse a license blob. The audit retrieved only public metadata, config and terms, with no new model downloads. The inference runs checked the locally loaded model digest after each request.

Publisher metadata describes the corresponding upstream family. Its repository revision does not establish which training snapshot produced a particular GGUF. The Ollama tag plus manifest digest identifies the tested quantization. Model-card language tags are descriptive and do not establish bilingual performance.

| Inventory index | Publisher model | Terms observed | Decision |
|---|---|---|---|
| 0 | [Qwen3-4B-Instruct-2507](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507) | Apache 2.0 | Retain existing pin |
| 1, 2 | [Qwen2.5-1.5B-Instruct](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct) | Apache 2.0 | Reject Q4 and Q8 |
| 3 | [Gemma 3 1B IT](https://huggingface.co/google/gemma-3-1b-it) | Gemma terms | Incompatible |
| 4 | [Llama 3.2 3B Instruct](https://huggingface.co/meta-llama/Llama-3.2-3B-Instruct) | Llama 3.2 Community License and Acceptable Use Policy | Reject |
| 5 | [Phi-4-mini-instruct](https://huggingface.co/microsoft/Phi-4-mini-instruct) | Microsoft MIT | Reject |
| 6 | [SmolLM2-1.7B-Instruct](https://huggingface.co/HuggingFaceTB/SmolLM2-1.7B-Instruct) | Apache 2.0 | Reject |
| 7 | [Qwen3-1.7B](https://huggingface.co/Qwen/Qwen3-1.7B) | Apache 2.0 | Reject |
| 8 | [Gemma 3 4B IT](https://huggingface.co/google/gemma-3-4b-it) | Gemma terms | Incompatible |
| 9 | [Gemma 2 2B IT](https://huggingface.co/google/gemma-2-2b-it) | Gemma terms | Reject |

The two Gemma 3 configurations both declare `requires = 0.30.0`. The registry refused their pulls on 0.15.6 with HTTP 412. See the [1B job](https://github.com/BitsTested/Mia/actions/runs/51277567844/job/158397019935) and [4B job](https://github.com/BitsTested/Mia/actions/runs/51277567844/job/158397020078). They have no generated answers and no latency scores.

Any future redistribution needs an independent terms review. Apache 2.0 requires appropriate licensing, notices and change identification. MIT includes copyright and permission notice requirements. The Llama terms include attribution, license delivery, use restrictions and separate commercial conditions. Gemma includes downstream restrictions, agreement and notice requirements. Public metadata access does not remove publisher gates.

## Evidence chain

- [Original paired run](https://github.com/BitsTested/Mia/actions/runs/51277567844) at `757384231a25290b8d00660b99d9c12e7118d9a5`.
- [Gemma 2 comparison](https://github.com/BitsTested/Mia/actions/runs/51278194006) at `88d12dfef5c6803221530bad6b89a87035bb722b`.
- The seven artifact ZIP hashes matched GitHub's recorded digests. Each local `screen-N.json` is byte-identical to its archive's `screen.json`. [Workflow](../../../../../.github/workflows/096-model-screen.yml) and [measurement code](../../../../../qa/architecture/screen.py) give conditions and request handling. The committed copies remain available after Actions artifacts expire.
