# MIA 0.9.4 performance and reliability recovery

Active branch `integration/mia-092-application`. This is a corrective development pass. The published 0.9.3 installer succeeded on the base Ally. Physical conversation and walking acceptance failed. The [previous release evidence](092_FROZEN_RELEASE_ACCEPTANCE.md) remains part of the record.

## Immutable 0.9.3 physical baseline

The Director supplied these results for the base white ASUS ROG Xbox Ally, AMD Ryzen Z2 A, Windows x64, Python 3.12, 16 GB shared RAM, on battery with a 15 W target. Canonical application `42fe8f99a49c6df40d2ed80af1aa60f4246123ce`; owned Ollama 0.15.6; Qwen3 4B Instruct 2507 Q4_K_M. All three turns requested `num_gpu=0`. Radeon Vulkan discovery and the Vulkan request were both false.

| Setting or observation | Value |
| --- | --- |
| CPU inference threads | 4 of 8 logical CPUs |
| Context and batch | 8192 and 512 |
| GPU offload and allocated bytes | 0 of 37 layers, 0 bytes |
| CPU model allocation | 4,105,380,864 bytes |
| Available RAM and OS-visible RAM | 2,019,749,888 bytes and 10,413,916,160 bytes |

| Physical turn | Final reply time | Result | Repair | Runner cache retained / remaining |
| --- | ---: | --- | ---: | ---: |
| Basic spoken greeting | 180.144 s | Timeout | 17.972 s | 4 / 1917 |
| “Hello, can you hear me?” | 123.554 s | Success | None | 920 / 938 |
| Identity and personal memory | 180.073 s | Timeout | 13.495 s | 4 / 1900 |

Successful turn details from the Director's diagnostics. Model load **0.273 s**. Prefill **117.504 s**, **1858 tokens**, **15.81 tokens/s**. Generation **5.663 s**, **25 tokens**, **4.41 tokens/s**. Request **9794 bytes**. Prefill was approximately 95% of that turn. The association between prior transcript repair and low cache retention in the failed turns requires a controlled experiment.

The hosted comparison uses the published archive retrieved from GitHub, SHA-256 `c449bff83c5b7a3bc6622a67c80b79e82a3845d7408f780f3570fa3fa13dc5f7`, Git tree `924a4127c65e0ae433b8cd6e3c29fdf5e259d3a8`. Its ZIP CRC and all 253 canonical paths were verified. Hosted hardware allocation differs from the Ally.

## Implementation order

1. Measure the exact published source. Shorten independent conversation and preserve full evidence for context-dependent requests. Run held-out neural semantic comparisons and isolate deterministic recall in the reports.
2. Compare typed and confirmed voice with the same transcript, controlling repair and cache history. Preserve review and critical words. Record actual synthesis and playback readiness separately.
3. Distinguish runtime failure categories, bound retry and health probes, and verify cancellation without duplicate or stale output.
4. Validate automatic backend safety, receiver/backend attribution and matched CPU options. Actual Z2 A Vulkan, power and memory behavior require the Ally.
5. Identify the walking atlas used by 0.9.3 by default. Measure native timer cadence under work and preserve all approved pixels.
6. Reconcile the 0.9.3 preflight fix into the authoritative delivery builder. Verify direct upgrade and rollback from the released baseline.
7. Run the complete regression, publish evidence to the engineering branch and return for independent review. Stable publication and physical acceptance have separate Director gates.

## Recovery

The base Ally follow-up uses application source `03642dc99bb241dba9f6bcd1eaa99a547aa1fbaf`. It adds ordinary topic continuity, bounded recovery of the verified managed runtime after timeout, and the controlled test kit. Use the current candidate report for staged evidence and the remaining gates. [Base Ally candidate report](094_ALLY_CANDIDATE.md)

Start from the active branch tip. Preserve locally unfinished work and the exact physical results above. Application source `33ea4eb2d29c41e8aa0301355ebcd993e02dc0ad` passed the exact-source controlled Windows and Linux update and rollback from 0.9.3. Review the recorded semantic failures first. The next unaudited acceptance gate is the controlled 15 W Ally run after Director authorization. [Worker handoff](094_WORKER_TO_MANAGER_HANDOFF.md) · [Completed examinations](094_VALIDATION.md) · [Physical protocol](094_PHYSICAL_PROTOCOL.md)
