# Phase II · Offline speech to prepared response

**Experimental, hosted CPU only.** One uninterrupted session used [b0611c2](https://github.com/BitsTested/Mia/commit/b0611c2e35edbf4ed277c5dee4f7b7a3b496d58e) on a Linux x64 EPYC 9V74 VM with a two-vCPU quota. The executed lab files matched this revision. Only the external harness changed for this evaluation. No model or device installation. No external inference. [Raw responses and timings](spoken.jsonl) · [Harness](../../../qa/cognitive/phase2_spoken.py).

- The actual desktop recognition path received 16 kHz PCM at the end of simulated capture. Base multilingual int8 used one CPU thread with automatic language selection. Mandatory review was simulated by immediately confirming the reference, including repairs, even when the recognizer was wrong. Transcript errors are counted before correction. Later answers test the corrected input.
- A single owned llama.cpp b13171 CPU server used Qwen3 4B Instruct 2507 Q4_K_M, two threads, one slot, 2048 context, 512 batch and microbatch, FP16 KV, no repack and no GPU layers requested. No physical Vulkan conclusion. Hardware indicators, installation, human review times and actual screen visibility were not measured.
- Each accepted response went through the existing verified resident Dora renderer at 1× using one CPU thread. PCM cues were calculated after full synthesis. No audio output device or microphone was accessed. First audible speech, speaker completion, pronunciation and lip synchronization remain unverified.
- ASR, first model text, complete accepted text and available waveform are seconds from the imposed PCM boundary. First text is an estimate combining ASR, prompt preparation and first stream text. It omits worker dispatch and confirmation overhead. Voice time alone includes synthesis and cues. Cold verification and setup were outside request timing. ASR initialization took 1.278 s, Dora verification and load 2.736 s and CPU server launch 2.567 s. These are individual component measurements and omit general startup and GGUF inventory checks.

| Turn | Recognizer | Word edits / words | ASR | First text estimate | Text done | Voice only | PCM ready | Generated tokens |
|---|---|---|---:|---:|---:|---:|---:|---:|
| 1 | en | 0/5 | 1.887 | 5.353 | 8.731 | 4.087 | 12.818 | 19 |
| 2 | en | 1/10 | 2.897 | 6.647 | 12.764 | 8.792 | 21.556 | 33 |
| 3 | en | 8/6 | 2.24 | 5.89 | 11.902 | 6.733 | 18.635 | 34 |
| 4 | en | 0/6 | 2.053 | 4.17 | 8.366 | 5.642 | 14.008 | 24 |
| 5 | en | 1/11 | 2.137 | 3.423 | 17.662 | 17.705 | 35.367 | 73 |
| 6 | es | 3/6 | 2.06 | 4.344 | 17.116 | 16.254 | 33.369 | 76 |
| 7 | es | 0/4 | 2.418 | 3.357 | 11.108 | 8.655 | 19.764 | 37 |
| 8 | es | 0/8 | 2.027 | 4.139 | 7.974 | 5.414 | 13.389 | 23 |
| 9 | es | 0/4 | 1.918 | 2.8 | 7.653 | 6.459 | 14.112 | 28 |

## Changes from the first laboratory checkpoint

Turns 1–4 use the same eSpeak calls in the same order as [the prior pipeline](../evidence/voice-pipeline.jsonl). The older traces lack PCM digests, so identity is established only for reference text, waveform-generation settings and recognized text. Both runs misheard “dry” as “right” and decoded “¿Qué hora es en mi casa?” as “K-O-S-N-B-K-S-A”. Simulated edits rescued the dry-book question and restored Spanish for the time question. MIA declined to invent the user's home time or location. The greeting was relevant, though its offer to help remained formulaic.

The four-turn median to complete waveform rose from 15.305 to 16.321 s. Across these same inputs the first, second and fourth turns were slower. Turn 3 became faster with 34 generated tokens versus 46 earlier. This tiny comparison of different checkpoints, one attempt each, cannot isolate the effects of host load, context or output length. It establishes no end-to-end acceleration.

## Additional observations

The two fresh synthetic questions needed review. Both replies were materially inaccurate despite a correct opening.

- In turn 5 recognition changed “bent” to “meant”. The corrected question produced a refraction explanation. The last sentence reverses the relevant path. Light from the submerged part exits water into air before reaching an observer above it. Density alone is not the governing quantity. The 73-token answer cost 17.662 s to complete text plus another 17.705 s for Dora.
- In turn 6, “producen” became “por loose en”. After correction MIA began with blockage of direct light, then incorrectly said blocked light goes into the shadow. The shadow region is where direct light is missing behind the object. The 76-token answer cost 17.116 s to complete text plus 16.254 s for speech preparation.

Turns 7–9 use previously examined public Venezuelan Spanish recordings, two female and one male, verified against SHA-256 of the earlier [16 kHz PCM preparation](../../roadmaps/evidence/096-architecture/speech/recognition-comparison.md). [OpenSLR SLR75](https://www.openslr.org/75/), Google Inc. 2018–2019. Reference excerpts and derived portions remain under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). The source audio is not distributed. This is scripted read speech, with no evidence of natural microphone performance on the Director's device.

All three recordings were transcribed word-for-word after punctuation, case and accent normalization. All required punctuation or casing edits under literal comparison. The meditation response asked about available time. The next reply correctly declined to invent ticket prices. The last reply began “Tampoco yo”, echoing the speaker's confusion before asking for clarification. This offered no substantive reformulation.

## Limits and reproduction

All nine turns completed with one genuine local model call each and no timeout. None of these turns count toward independent neural acceptance. Seven literal edits comprised four lexical corrections and three formatting changes. Normalized WER was 13/60 across these dissimilar inputs, including eight errors from a single initialism. The median to a draft was 2.060 s. Two of nine were below two seconds. Median simulated confirmation and dispatch took 0.28 ms. The first text estimate from the input boundary had a 4.170 s median. The model stream alone produced first text at 2.116 s median. Median through completed text was 11.108 s and through prepared PCM 18.635 s, range 12.818–35.367 s. No audible-response target can be established.

The host process peak RSS reached 1,160,800 KiB across both speech models, captured arrays, QA framework and application. The largest separately sampled CPU server RSS was 2,827,568 KiB. High-water memory rose over the run. This small sample cannot rule out sustained growth. Neither RSS counter is an aggregate system commitment measurement.

Use the [same isolated speech setup](speech.md), a fresh private TMPDIR, the verified Dora home, the [pinned CPU binary and Qwen model inventory](../ARCHITECTURE.md), and the previous SLR75 PCM directory. Keep the workflow off the public update channel.

```sh
python qa/cognitive/phase2_spoken.py "$LLAMA_SERVER" "$MODEL_STORE" "$PCM" > "$RESULTS/spoken.jsonl"
```
