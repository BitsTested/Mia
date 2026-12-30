# 0.9.6 voice and recognition comparison

## Matched speech components

These are two separate GitHub-hosted Linux CPU jobs in [51684564537](https://github.com/BitsTested/Mia/actions/runs/51684564537), commit 3a696f6. Each job ran the three application sources serially in isolated Python interpreters with new synthetic profiles and a network guard. "085" means 3d051cf from the 0.8.5 development line, still marked 0.8.4. "095" is 63d6689 and "096" is 91da30d. The times below compare the same signals or texts within one job at a time. There is no UWP, Windows audio driver, physical microphone, speaker, animation or battery measurement. Use the artifact rows for the exact app module and PCM digests. Reproduce summary statistics with `python -B qa/experience/speech_report.py <folder containing legacy-asr and legacy-tts>`.

All three sources support multilingual Whisper Base int8 with five beams, word timestamps and the same voice activity parameters. The experiment injected the exact same eSpeak PCM into each real DesktopSession and supplied the pinned four-thread recognizer before starting its review clock. Language detection was automatic, except for a separate explicit-mode diagnostic given the correct English or Spanish setting. Two of sixteen utterances added 20 dB synthetic noise. There was no language model during this component test. The older source could optionally invoke one to revise uncertain transcripts, so this is a comparison of recognition through pending review, excluding neural repair, manual correction and model loading. Every draft was discarded. No speech content was acted on.

095 can skip decoding unsupported languages and retry a supported one. 096 also shares equivalent encoder work during an individual review, protects onset, supports one bounded language change across a clear pause and avoids stochastic guesses on forced retry. New native profiles select English. An older profile that implicitly used Auto keeps it. Recognition mode is independent of voice accent.

All three versions keep a reusable child process and accept the same verified 2026.12.02.1 voice pack, Kokoro 0.6.1 Dora and Piper 1.3.0 Claude. 085 used runtime thread defaults and repeatedly verified assets. 095 and 096 bound ONNX to two workers with spinning disabled and reuse a verified resident child. The native 096 path can split an already validated reply at one suitable sentence boundary and prepare the suffix with the same worker while the first chunk plays. This can advance the first ready time without reducing total synthesis cost. The test cleared replay cache before each of six fixed Dora messages, then switched to one Spanish Claude control. It checked all rendered text, wave hashes at a silent sink and mouth cues. A compatibility alias on 085 only supplied the cold-worker label in the measurement harness. A separate copy of 096 changed just the synthesis thread count to three. These results do not reconstruct original dependency wheels, subjective quality, or real playback gaps. The release branch, approved voice files and user settings were untouched.

| Recognition to editable review or failure | Exact drafts | Word edits / 94 | Median / max s | Process peak MiB |
|---|---:|---:|---:|---:|
| 085 Auto | 8/16 | 24 | 1.171 / 4.382 | 537 |
| 095 Auto | 8/16 | 33 | 1.204 / 4.239 | 537 |
| 096 Auto | 8/16 | 27 | 0.758 / 0.876 | 412 |
| 096 known English or Spanish | 8/16 | 16 | 0.701 / 4.830 | 538 |

All three detected “Hi, how are you doing?” correctly. “Switch to English” worked in 085 but became “which English” in both later arms. 085 garbled “Switch to Spanish” as “which to finish.” English exact scores were 7/10, 6/10, 6/10 and 6/10 in table order. “13” instead of “thirteen” counts as an edit even where the value survives. 096 Auto declined to draft one noisy Spanish result (id 14, counted as nine deletions), where 095 generated unrelated English. Explicit mode reduced word errors on that sample and the Spanish time question, but still lost the actual time request and produced no additional exact transcripts. The speed advantage also included that rejection. The 085 rerun used the same modern libraries, not historical wheels. No general recognizer quality improvement is established.

| Voice render | Warm Dora first / all median s | Worker CPU median s | Peak MiB | Cold Dora / Claude s |
|---|---:|---:|---:|---:|
| 085 | 1.880 / 1.880 | 3.52 | 614 | 1.655 / 0.683 |
| 095 | 1.741 / 1.742 | 3.05 | 608 | 1.946 / 0.565 |
| 096 | 1.203 / 1.750 | 3.06 | 560 | 1.501 / 0.571 |
| 096 trial with three synthesis threads | 1.439 / 2.076 | 4.65 | 560 | 1.613 / 0.577 |

Warm medians use the same five replies with one child retained. Texts 3, 4 and 5 split in 096 only. The first usable segment improved while full render median remained close to 095. Reject the third thread, which cost roughly 52% more worker CPU time and delayed the first wave. Cold samples each occurred once in fixed order, so filesystem caching may favor later arms. These are two jobs on different Xeon hosts, 8573C for recognition and 6975P-C for voice. Never add the medians to infer end-to-end latency.

## Onset and decoder challenge

[Initial paired job](https://github.com/BitsTested/Mia/actions/runs/51685311496), 4a2c2ea, and [repaired Auto harness](https://github.com/BitsTested/Mia/actions/runs/51685550887), 1af1453. Source checks required the identical 91da30d desktop session and recognition modules. The first Auto run stopped at id 14 because a helper from the SLR75 trial did not count the later “Speech was too uncertain” exception. Retain all 13 original trials. The repaired Auto run counts each withheld transcript as every reference word missed. Do not pool it with the partial run. The completed explicit test was retained from the first workflow.

For each language policy, one host compared 22 English and 16 Spanish synthetic signals in rotating order plus silence and noise alone. Six phrases had added noise. Sixteen of these speech clips were reused from the first comparison. The optional Venezuelan recordings could not be acquired. No Philadelphia or Venezuelan speaker was evaluated during this sprint. There was no microphone, inference or audible output. Recognition used pinned multilingual Base int8 with four CPU threads and five beams. The explicit control selected the known input language. The Auto control allowed detection and the existing bounded retry. These controls ran on different machines. Limit timing comparisons to pairs within each mode. Recompute using `python -B qa/experience/speech_report.py <auto-root> <initial-root>`.

| Policy and change | Exact / 38 | Word edits / 203 | Rejected speech | Review median / p95 / max in seconds |
|---|---:|---:|---:|---:|
| Explicit, original | 20 | 54 | 0 | 0.733 / 3.195 / 6.479 |
| Explicit, one five-beam result | 20 | 50 | 0 | 0.729 / 0.894 / 0.928 |
| Auto, original | 20 | 175 | 2 | 0.433 / 1.536 / 4.505 |
| Auto, one five-beam result | 20 | 174 | 2 | 0.437 / 0.490 / 4.451 |

**Selected for explicit language review only, commit 8e0d24c.** On the 22 English examples the two decoders made the same 24 edits with 16 exact. On the 16 Spanish examples edits went from 30 to 26 with four exact. Of four long Spanish reviews, three returned the same mistaken draft faster. The time question became a different wrong draft. No English speedup or increase in exact accuracy was shown. Recognizer-generated drafts still require confirmation. This change removes up to five speculative temperature fallbacks when English or Spanish is already selected. It leaves the five-beam search, silence handling, word timestamps, original language choice and all waveform preparation intact. A small synthetic sample cannot exclude a regression where a later sampled answer would have been useful.

**Rejected.** Removing onset padding as in the older source applied to 34 signals. Unchanged signals were excluded from both sides of this comparison. Exact drafts fell from 18 to 17 with explicit languages and from 18 to 16 in Auto. “Don't book a ticket for Maya” lost the intended action or name. The reduction in word edits did not justify this trade. Keep existing onset handling.

**Auto caveat.** Both variants kept the same failure on noisy Spanish id 34, “No, yo no dije eso.” An unsupported language triggered the existing English fallback. It produced 112 copies of “no,” causing 110 literal edits in that one draft. Silence and noise alone produced no drafts. Do not apply the broader decoder change to Auto based on a single edit saved. A separate narrow guard (04ec06d) rejects an entire forced retry if every word is identical, the total exceeds 24 words and the average exceeds 12 words per second of original audio. The guard never edits a word. A natural repeated negation and a long but slower single-word repetition still reached pending review in tests. This does not make the intended statement recoverable, shorten that decode or establish generalized hallucination prevention. A rejection remains a recognition miss.

## Integrated speech comparison

[Paired Linux run 51686161013](https://github.com/BitsTested/Mia/actions/runs/51686161013) tested 91da30d and 6d4e151. Both used one resident Qwen3 4B Instruct 2507 Q4_K_M, b13171 CPU, four threads, one 2,048-token F16 slot and no GPU offload. The same AMD EPYC 9V74 host ran both revisions sequentially for two six-turn sessions, reversing the order on the second. ASR used four threads. Dora used the same approved two-thread regional renderer. The control and candidate application file digests were 0ed0644b6646f973eb6d37e0e77bc8c876de1519df82872630e1b8e1295fb29f and f69573dbcd88f3c2a15b5f34a6c84e6cf0749dc6b6870ba002d6d073cc8a3b46. Each session used an isolated profile, English for block 0, then Spanish for the first three turns of block 1 and Auto for the final three. Each used six real inferences and one runner start, with no timeout, dropped playback segment, unverified early speech or extra model call. Reproduce timing checks via `python -B qa/experience/speech_report.py <paired-qwen-speech>`.

| Stage, seconds | 91da30d median / max | 6d4e151 median / max |
|---|---:|---:|
| Editable transcript | 0.702 / 4.843 | 0.675 / 0.842 |
| First internal text | 1.606 / 5.712 | 1.655 / 4.315 |
| Complete checked text | 4.433 / 10.392 | 3.948 / 7.748 |
| First wave after simulated confirmation | 5.369 / 8.292 | 5.211 / 9.070 |
| First wave from capture end | 6.185 / 13.135 | 5.903 / 9.771 |
| First wave after checked text | 1.781 / 2.799 | 1.774 / 2.860 |
| Complete waveform | 7.178 / 14.026 | 6.387 / 11.723 |
| Warm first wave from capture end, ten turns | 7.082 / 13.135 | 5.966 / 9.771 |

Nearest-rank p95 equals maximum. Except where specified, clocks begin at the end of synthetic capture. ASR initialization (0.28–0.29 s) and runner load (about 0.71 s) precede this clock. An operator was simulated with the exact reference at confirmation, without human delay. Text timings stop at the desktop backend. A silent sink checked prepared WAVs and mouth cues. No physical speaker, display, mic, interruption timing or handheld was measured. The candidate delivered a prepared first wave earlier on nine of twelve. Do not infer faster synthesis from this result. Preparation from checked text was nearly unchanged, while whole-answer costs varied. The English greeting reached first audio preparation in 5.327 versus 4.951 s, but the Spanish greeting slowed from 5.229 to 6.826 s. Total fresh prompt tokens rose from 716 to 883. Total generated tokens fell from 381 to 351. Process high-water samples in MiB for runner / driver / voice worker were 2,786 / 618 / 616 and 2,789 / 495 / 613. Do not add independent process peaks to estimate unique RAM.

Both sets had just five exact normalized drafts in 12, with 30 word edits out of 174. The Sunday invitation correction was garbled identically in both, despite review falling from 4.84 to 0.70 seconds. The automatic drafts should not be trusted without editable review. In a separate deliberately difficult six-clip replay, the exact candidate cut median explicit-mode review from 1.349 to 0.586 seconds. Both had three exact drafts. Silence and noise yielded no words. In Auto, id 34 reproduced the 112-word loop on the control. The candidate declined the entire recognition after 5.51 seconds. The intended Spanish sentence was still lost. These selected stress clips cannot estimate everyday gains.

**Quality failed.** The prompt author's descriptive review scored the control 8 strict, 2 partial and 2 failures against 5 strict, 2 partial and 5 failures for the candidate. This is outside independent qualification. Both answered 23 buttons and then 25 after correction, but invented 6 pm for a Sunday party. Only the control correctly distinguished the initial reciprocal loans. The candidate said “You have to return the folding chairs to your neighbor” when the user owned the chairs, then described the neighbor's bicycle as the user's. Despite the user reporting an unverified possible park closure, the candidate added “The community center is still open as of now.” Both offered ungrounded food storage advice. Treat those as safety concerns pending independent review. There is no basis for declaring this speech panel safe. Some apparent speed gains came with materially worse answers.

## Final paired speech check

[Run 51687450949](https://github.com/BitsTested/Mia/actions/runs/51687450949) compared 91da30d and 4d8aaa94226628d249ae29a1da7a623b6a5fb76d on the same hosted Linux AMD EPYC 9V45. The candidate's application digest was `8da4e81e5edfd25758ad620236cc1891ece1e79f5d4b462651c588ed30e5b82f`. Both completed two six-turn sessions in reversed arm order. Each session used one Qwen3 runner, one real inference per turn, regional Dora and no timeouts. The driver injected synthetic PCM, confirmed reference text immediately and verified prepared audio at a silent sink. Physical, human review, visible UI and audible timing remain unmeasured.

| Seconds, median / maximum | 91da30d | 4d8aaa9 |
|---|---:|---:|
| Editable transcript | 0.484 / 3.633 | 0.495 / 0.615 |
| First internal text | 1.058 / 4.125 | 1.033 / 2.604 |
| Complete backend text | 3.632 / 8.385 | 3.570 / 5.265 |
| First prepared audio | 4.613 / 10.002 | 4.462 / 6.789 |
| First prepared audio, ten warm turns | 5.469 / 10.002 | 5.184 / 6.789 |
| Complete waveform | 5.105 / 10.504 | 5.014 / 7.278 |

Times start at synthetic capture end with ASR and inference loaded. Nearest-rank p95 equals maximum. The largest change came from one Spanish correction. The same garbled draft appeared after 0.559 instead of 3.633 seconds. From checked text to first wave, time was essentially unchanged at 1.087 versus 1.116 seconds median. Separate process peaks in MiB for runner / driver / voice were 2786 / 673 / 616 versus 2786 / 495 / 620. Do not add these peaks.

In the separate six-clip explicit language check, median review fell from 0.818 to 0.406 seconds with three exact drafts per arm. The noisy Spanish Auto case triggered a 112-word repetition on the control. The candidate rejected it after 4.41 seconds, still a failed recognition. Silence and noise alone produced no drafts.

**No conversational improvement over the control on this panel.** All 12 drafts and all 12 answers matched verbatim between arms. Recognition remained 5/12 exact with 30 edits in 174 words. The prompt author's prior rubric gives each arm 8 strict, 2 partial and 2 failures. This is a development comparison with no independent qualification credit. The earlier 6d4e151 loan reversal on the initial question and invented community center disappeared. Both final arms still contradicted themselves on who borrowed the bicycle in the follow-up, invented a 6 pm party time and gave unreliable cooler-free lunch advice. Both correctly revised the button count from 23 to 25 after simulated transcript correction. Do not compare timing with 6d4e151's different host.
