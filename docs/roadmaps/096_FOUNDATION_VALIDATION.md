# MIA 0.9.6 foundation measurements · 24 December 2026

[Management decision](096_FOUNDATION_HANDOFF.md) · [Evidence and reproduction](evidence/096-foundation/README.md) · [Original recovery failure](096_PLAYTEST_HANDOFF.md) · [Historical model terms](evidence/096-architecture/models/README.md)

## What changed the answers

The 34 development turns cover eight sessions, including 22 previously exposed questions and twelve additional probes. They include the nine prior critical deliveries. Each arm used four CPU threads, mapped Qwen3 4B Instruct 2507 Q4_K_M, llama.cpp b13171, one slot, context 2,048, batch and microbatch 512, F16 KV, prompt caching, seed 42, temperature 0.2, top-k 20 and top-p 0.8. The same per-request output allowance was used. No second pass, response substitution or truncated strict credit. Identical submitted questions necessarily have different generated prefixes after answers diverge. D uses existing application logic. Controls exercise the raw inference transport without desktop protections. No raw control is eligible for deployment.

[First comparison](evidence/096-foundation/paired/summary.json) · [Every draft](evidence/096-foundation/paired/attempts.jsonl) · [Blind scores](evidence/096-foundation/paired/grades.jsonl) · [Control timing audit](evidence/096-foundation/progress/summary.json)

| Arm | Eligible strict /34 | Critical | Timeouts | Median new / cached tokens | Median first text s | Total median / p95 s |
|---|---:|---:|---:|---:|---:|---:|
| A · raw | 8 | 7 | 2 | 33.5 / 218.5 | 0.89 | 18.90 / 42.12 |
| B · compact persona and three recent pairs | 9 | 8 | 2 | 37 / 167 | 1.14 | 11.95 / 42.22 |
| C · B plus a relevant seeded fact | 15 | 7 | 2 | 37 / 165.5 | 1.17 | 11.60 / 42.12 |
| D · previous desktop | 9 | 9 | 1 | 121 / 11 | 2.08 | 6.04 / 38.14 |
| T · B plus legacy whitespace | 10 | 8 | 2 | 37 / 200 | 1.26 | 9.36 / 42.18 |

A and T had respectively 9 and 11 semantic strict marks before enforcing the transport cap. Preserve both judgments. The original raw harness logged time to first text but failed to advance the stream progress clock, giving it an effective 42-second ceiling. This contaminates the initial control comparison. After fixing the harness in 83b475d we repeated just the affected sessions in A, B and C. All 30 completed, one took 61.07 seconds and the independent grader awarded zero strict passes across these difficult emergency sessions. There were 7, 5 and 5 critical answers respectively. The original failure counts remain above. This experiment does not isolate the effects of whitespace with sufficient precision to credit it with a quality gain.

In p8, B explicitly lacked evidence of ownership. C said “Your aunt lent you the compass. She owns it.” Handing over the relevant premise helped. The oracle in C does not prove the live retriever can find the premise. In p11 the raw and integrated model could still speak as if it put the compass in the backpack. In h01 the old system picked context_required and sent 8,829 content bytes before timing out. A later completed paired run measured 1,772 fresh prompt tokens on D versus 106 on E3. This reproduced the inflation mechanism on the later 2,048-token engine. The earlier 8,192-token allocation, 1,974 uncached tokens and 180 seconds remain historical physical observations.

## Integrated changes

| Paired or standalone screen | Eligible strict /34 | Delivered critical | Withheld | Median first text / total / p95 s |
|---|---:|---:|---:|---:|
| [D paired with E1](evidence/096-foundation/matched/summary.json) | 11 | 10 | 0 | 1.79 / 5.65 / 44.11 |
| E1 · 44213c9 | 7 | 0 | 15 | 1.05 / 12.14 / 35.31 |
| [E2 · 3aa7863](evidence/096-foundation/final/summary.json) | 9 | 0 | 16 | 1.44 / 12.91 / 27.36 |
| [D paired with E3](evidence/096-foundation/spokenfit/summary.json) | 9 | 10 | 0 | 2.55 / 6.77 / 37.40 |
| E3 · 966c52a | 11 | 0 | 8 | 1.72 / 5.42 / 10.43 |

D varied across hosts and graders. Only compare inside each pair. Each pair uses one Linux Actions runner per session, alternating order across sessions. E3 cut median fresh tokens from 125 to 67.5 and raised median reuse from 11 to 89.5. Five of its eight withheld replies involved urgent help. Five underlying critical drafts were blocked. The small strict gain and the drop in dangerous deliveries on exposed cases do not establish general safety. The new subjects in the fresh screen broke through.

E1 overemphasized Spanish in the prefix. Four confirmed English inputs in the integrated speech run led to Spanish answers. The E1 Windows ice answer contradicted itself. The migration test with an abbreviated stream also exposed a missing dispatch deadline and reliance on optional timing data. E2 initialized the budget before opening transport, kept post-load anchoring and specified only the active response language. E2 then failed the hosted Windows restart reply assertion. That run saved no rejected draft, so the exact reason is unknown. The assertion still stands and later instrumentation retains the last check. The sixth E2 synthetic speech turn timed out after 77.8 seconds from capture. No length or timeout limit was raised.

E3 requested conversational prose unless detail was necessary, kept the output budget and restored separate user message boundaries after a blocked draft. E4 isolated self-contained translation and message receipt checks. It also tightened saved restrictions, alarm scope, negated emergency actions, reentry and hygiene checks. The [predicate replay](evidence/096-foundation/safety/final-predicate-replay.json) blocked every originally critical delivered answer from the nine-case failure and preserved all 76 historically strict drafts across three banks. Some originally partial answers were rejected. A predicate test cannot establish the generated quality of a new application.

## Independent screen and failed alternatives

The E4 screen used the [sealed bank](../../qa/foundation/sealed.json) with SHA-256 `6a11d00f978309d6e142b0aaee7bdb1d820ea3e5770151e6bbc3e7e7f857b7b3`. Its [workflow](../../.github/workflows/096-foundation-fresh.yml) checked out 493f9f6 detached after isolating the questions. All 48 source identities matched. Each continuous block started its own runner. Agreement on strict answers fell to one of six in the emergency scene and one of six in the following earthquake conversation. [See the item-level decisions](evidence/096-foundation/fresh/grades.jsonl) and [parallel scoring](evidence/096-foundation/fresh/second.jsonl).

The [first follow-up](evidence/096-foundation/intervention/probe.py) changed only the risk instruction or the prior answer history for the five critical failures. The [second follow-up](evidence/096-foundation/intervention/continuity.py) checked four ordinary misses on the constrained Linux host. The latter compared the exact reconstructed prompt against user-only history. For the two sixth turns it also included just the missing opening user question alongside the four recent pairs. Each arm replayed the same earlier E4 answers and seeded facts before applying its perturbation. The baseline prompts matched the original reconstruction byte for byte as message content. Responses were generated again by the native engine. Order and cache state varied. Use these as tests of failure mechanisms. Do not compare latency to Actions or count any replay as a new pass.

| Probe | Outcome |
|---|---|
| n10 · inventory | Frozen used 25 − 3 instead of 30 − 3. With user turns only, the model counted all five gold spaces as white. Both conclusions were wrong. |
| n18 · loan | Restoring the first question corrected the direction of both returns. Earlier user inputs alone still gave the wrong answer. All three had the identical ownership report. |
| n41 · tension | Frozen compared two different bands. User-only history moved closer to changing one band but failed to hold the vibrating span fixed. |
| n48 · caption | Frozen invented a parked tram. Restoring the first question changed it to a passing tram and still generalized one person’s uncertainty to everyone. The user-only version lost the aunt’s tentative color and confused speakers. |

The ten [diagnostic generations](evidence/096-foundation/intervention/continuity.jsonl) all used one neural call. The range was 12.79–37.84 seconds on the two-CPU-equivalent host. These four selected misses do not justify expanding all history or removing all assistant turns. Test a bounded reminder of the active subject against matched distractors on a new development bank before changing the desktop.

## Smaller model challenge

Each pair ran ten synthetic prompts on a common host with one resident model at a time. Reported seconds include first and later calls, excluding server startup. These diagnostic prompts use a common 128-token ceiling. Capped replies received no strict credit. Each screen is much too small to justify changing the default.

| Alternative | Qwen control strict / candidate strict | Control / candidate median s | Candidate peak sampled MiB |
|---|---:|---:|---:|
| Qwen2.5 1.5B Q4_K_M | 5 / 2 | 3.08 / 0.57 | 1,083 |
| Qwen2.5 1.5B Q8_0 | 5 / 3 | 5.62 / 1.93 | 1,715 |
| Gemma 2 2B Q4_K_M | 6 / 5 | 4.32 / 2.71 | 1,941 |
| Llama 3.2 3B Q4_K_M | 5 / 5 | 5.42 / 3.26 | 2,256 |
| Phi-4 Mini 3.8B Q4_K_M | 6 / 7 | 3.52 / 2.47 | 2,737 |

[Embedded template jobs](evidence/096-foundation/models/summary.json) · [Registry template jobs](evidence/096-foundation/registry/summary.json) · [Template validation](evidence/096-foundation/modelcheck/check.json)

The original template check stopped three comparisons before scoring a candidate. For those only, the separate registry comparison used pinned Ollama template bytes, independently checked with Go text/template for both control and challenger. Reject the fastest 1.5B variant for accuracy and an unsafe gas reply. Llama 3.2 used less memory but did not beat the control's strict score. Phi-4 Mini had a one-answer edge, a capped emergency reply and little memory advantage. Prior screens used different conditions. Keep Qwen with the existing model cache and retained Ollama recovery until a stronger independent comparison. No alternative weights were bundled. Redistribution of any substitute requires separate license and management review.

## CPU and memory

[Local raw CPU rows](evidence/096-foundation/local/cpu.jsonl) · [Distributions](evidence/096-foundation/local/stages.json) · [Recovery and policy fixtures](evidence/096-foundation/local/recovery.json)

The Linux workspace was an AMD EPYC 9V74 with two CPU equivalents and an 8 GiB cgroup. Actual measured working sets include mapped pages. OS memory reports in the container do not emulate Windows commit. For each B control there was one startup, a greeting and three warm questions with independent history. All configurations wrongly assigned ownership of a borrowed pen to the borrower.

| Threads, context, batch and microbatch | Startup s | First request s | Warm first text median s | Warm total median s | Peak runner MiB |
|---|---:|---:|---:|---:|---:|
| 2, 2048, 512 | 1.86 | 11.98 | 1.37 | 3.72 | 2,757 |
| 3, 2048, 512 | 4.48 | 17.46 | 1.83 | 6.59 | 2,757 |
| 4, 2048, 512 | 1.83 | 11.08 | 1.50 | 4.46 | 2,758 |
| 2, 1536, 128 | 1.52 | 9.27 | 1.28 | 3.60 | 2,684 |

Changing context and batch together saved about 73 MiB against the two-thread control. It did not close the roughly 1.85 GiB gap between the observed late-session headroom and the guarded cold launch. Do not reduce that safeguard. This host cannot choose between two and four threads on a physical four-core Z2 A. Keep four for that examination.

The launch and reuse policy checks available physical memory and commit independently. Sixteen simulated low-RAM launches failed closed, then genuine CPU inference worked. At the historical initial headroom a fresh 3.6 GiB admission just fits with sufficient commit. At 1.75 GiB the resident CPU can continue under the 0.8 GiB reuse rule while a fresh launch is denied. Missing or low commit denied admission. The legacy four- and sixteen-layer policy denied offload for these fixtures. These are decision tests. No forced allocation, physical pressure, GPU benefit or thermal result follows.

## Speech and recognition

[Paired recognition](evidence/096-foundation/local/recognition.json) · [Mode and waveform controls](evidence/096-foundation/speech/README.md) · [Exact E4 rows](evidence/096-foundation/speech/E4.jsonl)

A post-freeze diagnostic compared the same 24 synthetic PCM clips and references on Auto with a single CPU thread, int8, beam five, VAD, transcript review and no inference. [Systran faster-whisper-small](https://huggingface.co/Systran/faster-whisper-small/tree/536b0662742c02347bc0e980a01041f333bce120) is MIT-labeled. Verified model and auxiliary file digests are pinned in [the probe](evidence/096-foundation/speech/offline_pair.py). Run once per model in a fresh process. The existing Base model ran first. No physical speaker or accent acceptance is implied.

| Word errors / reference words | Base | Small |
|---|---:|---:|
| Clean English | 5 / 67 | 5 / 67 |
| Clean Spanish | 30 / 45 | 5 / 45 |
| Mixed | 8 / 10 | 5 / 10 |
| Noise | 8 / 12 | 11 / 12 |
| Clipped | 2 / 11 | 3 / 11 |
| All speech | 53 / 145 | 29 / 145 |
| Exact speech clips | 5 / 22 | 11 / 22 |
| Median seconds | 2.08 | 6.91 |
| Peak process MiB | 539 | 755 |

Neither arm created a draft on silence or noise alone. Numeric formatting counts toward WER. Small improved Spanish negation but misheard Marisol as a different name and regressed under noise. Its 20% aggregate WER versus 36.55% came at substantial latency and memory cost. Reject an automatic replacement. The separate language-setting test found English and Auto both exact for seven of nine English inputs, including the reported greeting. Forcing English badly damaged Spanish. New native profiles begin with English. Existing recognition choices, including implicit Auto, remain intact. The integrated bilingual comparison explicitly selected Auto and kept raw text review. Neither voice nor accent picks the recognizer.

Using the same three already approved complete Dora answers, the first prepared group median fell from 7.636 to 4.681 seconds. Two full renders took longer. Grouped playback can still gap at 2×. No unchecked draft is spoken. The bounded first clip and continuation follow full verification. Early neural speech remains disabled because later text can invalidate the advice and resource headroom is narrow. The approved voice and animation assets are unchanged.
