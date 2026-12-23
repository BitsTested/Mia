# Workstream D · Shared memory and engine comparison

[Four-thread follow-up with all 28 generated answers and independent assessments](four-thread.md)
[DesktopSession streaming, validation and cancellation evidence](desktop/README.md)


**Decision.** Keep the existing managed runtime and automatic CPU fallback. A direct native CPU server with weight repacking disabled merits a larger matched examination. None of these hosted trials establishes AMD Radeon execution or an Ally latency result.

## Measured Linux process comparison

[Every question, answer and timing](runs.jsonl) · [Binary, model and prompt identity](config.json) · [No-repack configuration](native-no-repack-config.json) · [Reproduction harness](../../../../../qa/architecture/backend_pair.py)

On 23 December, the same hosted AMD EPYC 9V74 VM had a two-vCPU quota and an 8 GiB cgroup. The experiment used the pinned Qwen3 4B Instruct 2507 Q4_K_M. The harness verified the manifest, all five blobs and the exact 2,497,280,480-byte GGUF before starting an isolated local server. Archive provenance is from the [previous validation](../../../092_1EF3_VALIDATION.md), with SHA-256 values checked against official [Ollama](https://github.com/ollama/ollama/releases/tag/v0.15.6) and [llama.cpp](https://github.com/ggml-org/llama.cpp/releases/tag/b13171) release metadata. The measured binary digests are in the configuration records.

Each arm processed the same four independent raw ChatML inputs in the same order, one slot, two threads, context 2,048, batch 512, Flash Attention requested, greedy sampling, seed 42, 128 generation tokens allowed. None hit the budget. Each first turn includes an isolated server start and load. The harness advised eviction of clean GGUF file pages separately before each engine. OS and disk caches were uncontrolled. Warm turns kept the same model loaded. Measurements end at the terminal HTTP stream frame and exclude desktop work, speech and playback. This tests the model without MIA's context, arithmetic checks, output guards or persona conditioning.

| CPU arm in execution order | Cold first / full, s | Warm first median, s | Warm full median / p95 / maximum, s | Warm new prompt tokens/s median | Warm generated tokens/s after first, median | Complete |
|---|---:|---:|---:|---:|---:|---:|
| [Ollama 0.15.6](ollama.txt) | 16.625 / 17.809 | 4.217 | 8.954 / 15.986 / 15.986 | 9.487 | 5.375 | 3/4 |
| [llama.cpp b13171](native.txt) | 7.373 / 8.594 | 2.126 | 8.160 / 11.742 / 11.742 | 17.158 | 7.260 | 3/4 |
| [Same native, --no-repack](native-no-repack.txt) | 5.213 / 6.485 | 1.717 | 5.738 / 12.817 / 12.817 | 22.181 | 6.217 | 3/4 |

Four prompts per arm give only three warm samples. Nearest-rank p95 is the maximum. New prompt counts were 64, 38, 34, 38 on all arms. Warm inputs reused 37 tokens each. Ollama reports the entire prompt in its API count, so these new-token rates use its runner log's remaining count. The JSONL records include both generated count divided by decode duration and the conservative after-first convention, count minus one over duration. Timing boundaries differ by implementation. The archived two-thread results normalize these counters from the original captures. The four-thread version of the harness now records them directly.

- All three got the bus fare change and remaining nails right. All three gave **15:30** for a 16:20 meeting, a 25-minute walk and ten minutes of buffer. Correct departure is 15:45. The faster answer was still wrong.
- All got the Spanish discount question right. Default native used 45 generated tokens on that turn against 26 on the other two. Ollama and native without repacking produced identical output strings and generated token counts on all four questions. These are greedy completions. Equal text and counts do not prove internal token IDs were logged or application parity.
- The native CPU library selected was [Zen 4](native-loaded.txt) in [both configurations](native-no-repack-loaded.txt). Ollama loaded the Ice Lake CPU module and reported 0/37 GPU layers. Hardware conditions, libraries, startup behavior and memory mapping all matter. This does not establish that an HTTP wrapper alone caused the difference.

**Memory.** The [process-group snapshots](sample.jsonl) cover only part of the second half of the Ollama run and the default native arm. The server plus Ollama runner totaled 3,226,012–3,231,440 KiB RSS in those samples. Ollama also reported 3,193,119,744 model bytes. The per-turn server RSS field by itself omits Ollama's child because this VM lacks the task children file. The revised CI harness enumerates the private process group instead. Direct native [mapped and anonymous snapshot](native-memory.txt) was 4,543,520 KiB RSS, including 2,094,672 KiB anonymous. Disabling repacking [reduced the observed sample](native-no-repack-memory2.txt) to 2,821,388 KiB, including 370,988 KiB anonymous. RSS can include shared or reclaimable pages. The samples are neither peak nor guaranteed private memory. The no-repack run decoded more slowly than default native and its longest warm response took 1.075 s longer.

**Failed preflight.** An [initial Ollama attempt](preflight.txt) ended HTTP 500 at layout fitting before any generated answer. The runtime saw 2.8 GiB available immediately after reading and hashing the full model. The exact error body was unavailable. Advising eviction of only that file's clean pages after verification coincided with 5.2 GiB available and a successful load on a new isolated server. No application setting or system-wide cache was changed. The preflight failure is outside the twelve completed calls above. The first no-repack harness launch also hit a Python binary-lookup key error before server creation. That configuration error was corrected before timing. No generation was silently retried.

**Runtime limitations.** See the [native startup warnings](native-bootstrap.txt). The loopback-only QA server warned about permissive CORS and a token-type override. It was terminated with its owned group after the experiment. No persistent listener, application integration or distribution of this build is approved. Listener access control, managed ownership, Windows binaries, model/stream compatibility, profile isolation, cancellation and rollback require separate verification before any migration. The timing trial is a reason to examine the option, not authorization to ship it.

## Base Ally admission and evidence

[Physical 0.9.5 counters](../../095-ally-correction/physical-counters.json) · [Reference software allocation, four layers](../../095-ally-correction/allocation.json) · [Reference 16 and 37 layers](../../095-vulkan/software.json) · [Pinned source findings](runtime-source.md)

The owner reported 16 GB installed. Windows reported 10,413,916,160 bytes visible and 4,047,654,912 available immediately before the battery-powered cold call. The first call ran on CPU in 7.917 s. The second had 1,875,775,488 bytes available and moved from 2,048 to 8,192 context with 1,974 new prompt tokens and an eventual 180.032-second timeout. The integrated Radeon was discovered. Both the recorded placement and the new safety replay support CPU at that pressure. Even the smallest measured software allocation of 3,162,449,920 bytes for four offloaded layers would leave only 0.824 GiB from the initial budget. Battery reserve alone is 3.5 GiB. Installed-minus-visible RAM cannot be assumed available or attributed to one cause.

[BoundedLayerTrial](../../../../../mia_acceleration.py) is an explicitly instantiated research policy using the existing LocalModel request gate. Nothing attaches it during normal use. Its separate observer must revalidate model digest, owned Ollama 0.15.6 process lifetime, power, CPU slots, one unambiguous hardware Radeon, visible memory, free RAM, commit and a verified current adapter budget applicable to that runner. Generic shared memory or another process's DXGI budget does not qualify. No qualifying physical budget was available. The ordinary application does not populate this additional evidence and remains unchanged.

| GPU layers | Batch | Free RAM GiB AC / battery | Remaining commit GiB AC / battery | Additional adapter headroom test MiB |
|---|---:|---:|---:|---:|
| 2 | 128 | 5.625 / 6.625 | 6 / 7 | 704 |
| 4 | 128 | 5.625 / 6.625 | 6 / 7 | 896 |
| 8 | 512 | 5.75 / 6.75 | 6 / 7 | 1,280 |
| 12 | 512 | 5.75 / 6.75 | 6 / 7 | 1,664 |
| 16 | 512 | 5.75 / 6.75 | 6 / 7 | 2,048 |
| 37 | 512 | 8 / excluded | 8 / excluded | 4,352 |

Only fitting 2,048-context requests with four CPU slots or more can start a GPU arm. Compare against four CPU threads at the same batch. The default experimental ceiling is 16, and 37 requires a separate AC-only ceiling. The first qualifying unloaded sample chooses the highest count within the specified ceiling and both budgets. The adapter threshold is an additional conservative heuristic of 256 MiB plus 96 MiB per partial layer, or 4 GiB for full placement, plus 256 MiB dispatch margin. The measured software-only GPU allocations were about 322 MiB for four layers, 1,224 MiB for 16 and 3,135 MiB for full placement. These figures give no guarantee about a physical Windows driver. No discounts are taken against the whole model or OS reserve. Missing or stale data, software adapters, power changes, incorrect allocations, failed transport, expired leases, oversized inputs and restarted runners disable that arm. An unverified owner or model stops submission. The policy never retries an answer.

[96 synthetic combinations](synthetic-grid.json) yielded 48 CPU, 8 two-layer, 16 four-layer, 6 eight-layer, 6 twelve-layer, 11 sixteen-layer and one full request. These are eligibility outcomes only. [Regression log](tests.txt) records 71 passing tests and the existing Windows Job Object skip. This includes actual adapter serialization with a simulated terminal reply, ten consecutive reuse checks per count and a separate simulated comparison of placement, activity, quality and speed.

**Physical evidence requirement.** A future authorized examination should compare matched four-thread controls and eligible trial arms from separate unloaded starts on AC, then on 15 W battery. Skip any arm without verified driver headroom. Record one cold call separately and at least five distinct paired warm inputs. Preserve every answer, timeout and fallback. Use a current observer to bind compute-engine activity to the same owned runner PID, engine lifetime, generation, adapter, turn and interval. A display or copy engine, generic GPU percentage, old sample, model bytes or a requested layer count cannot establish this. [Review helper](../../../../../qa/architecture/layer_trial.py) separates placement from time-matched activity and withholds a speed comparison if stability, power, budget, arm identity, prompt matching or quality fails. A lower warm median without worse p95 is only a candidate signal. Never enable based on this synthetic grid. Operator judgment, sustained stability and actual thermal and battery measurements remain mandatory.
