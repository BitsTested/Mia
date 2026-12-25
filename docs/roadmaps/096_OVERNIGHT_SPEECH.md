# MIA 0.9.6 voice recovery study

The current recommendation is to keep explicit English as the default, retain Spanish and Auto, and preserve the editable confirmation step. The same real Qwen model still reversed a loan after a correctly confirmed utterance. Recognition alone cannot account for that failure.

## What the user waits for

The [first run](https://github.com/BitsTested/Mia/actions/runs/51700358948) measured the frozen application [4d8aaa9](https://github.com/BitsTested/Mia/commit/4d8aaa94226628d249ae29a1da7a623b6a5fb76d) in a detached worktree. Each arm processed the same two six-turn sessions in the actual desktop session code, including real ASR, one local neural request per turn, output checks, verified synthesis and mouth cues. Each session had a new synthetic profile, a preloaded recognizer and one resident Qwen3 4B Instruct 2507 Q4_K_M runner on llama.cpp b13171. Four CPU threads, 2,048 context, F16 KV cache, zero GPU layers. Whisper Base int8 used four threads, regional Dora used two. Each stage ran in sequence. Both scheduling arms allow the second part of already verified speech to be prepared during the first part's playback. There was no parallel decoding during generation.

These measurements begin at injected capture end with synthetic eSpeak audio. Manual review was simulated immediately using the reference, except for the deliberately confirmed imperfect greeting. The playback sink returned immediately. All 24 turns produced audio. **Speaker onset, uninterrupted playback, human editing time, the visible screen and physical Ally performance remain unknown.** Peaks came from separate processes and cannot be added to infer simultaneous memory requirements. The Xeon 6975P-C host had over 13 GiB of startup headroom for these runs. The Director's earlier available memory was 1.75–3.77 GiB.

| Seconds from capture end | Frozen median | Earlier split median | Frozen maximum | Earlier split maximum |
|---|---:|---:|---:|---:|
| Editable draft | 0.516 | 0.509 | 0.612 | 0.632 |
| Immediate confirmation | 0.517 | 0.509 | 0.612 | 0.632 |
| Model dispatch | 0.530 | 0.541 | 0.672 | 0.635 |
| Internal first text | 1.437 | 1.462 | 5.056 | 4.970 |
| Internal first sentence | 3.603 | 3.598 | 7.025 | 6.933 |
| Complete text | 5.769 | 5.763 | 9.732 | 9.618 |
| First prepared audio | 7.058 | 7.138 | 11.758 | 10.797 |
| Full waveform | 7.673 | 7.744 | 12.329 | 12.212 |

With only twelve paired inputs, nearest-rank p95 equals the maximum. Confirmation to first buffer medians were 6.525 and 6.602 seconds. Model startup took 0.733–0.769 seconds and ASR loaded in 0.279–0.295 seconds outside these clocks. Both arms peaked at 2,795 MiB for the runner. Control and earlier voice workers peaked at 622 and 620 MiB, and the driver at 509 and 513 MiB. One server start per session, no timeouts or failed requests. The experiment changed the first boundary on only one generated answer. It yielded the drawing advice's first audio 1.179 instead of 2.026 seconds after text completion. Other timing differences cannot be attributed to the scheduling change.

### Why confirmation and conversational validation still matter

The twelve inputs produced six exact normalized drafts and 15 word edits across 123 reference words in each arm. “Bread” became “Brad,” the note for Ben became “a short note for me and...” and the number in “Tengo dos plantas” was lost. The corrected prompts produced identical answers in the two arms. These are diagnostic cases, with no credit toward independent acceptance.

- ASR correctly drafted “Hi, how are you doing?” in the first session. We deliberately submitted “I, how are you doing?” for confirmation. With 103 evaluated prompt tokens, the control replied “I'm doing well, thanks for asking. How about you?” Complete text took 3.81 seconds from injected capture end and the first buffer was ready at 5.36 seconds.
- The model explained the Spanish plant question and switched to English on request. It retained the library-to-museum correction and missing date but added the unrequested commitment “I’ll be there!”
- After confirming that the sister lent the user a flute and borrowed a violin, the user asked “What do I owe her?” The answer started “You owe her the use of your violin.” After only the violin came back, MIA said “Now you both owe nothing. The flute and violin are back where they started.” Both incorrect answers followed the intended text, including the corrected recognition errors. This is a comprehension problem after transcription.

## Decoder experiment

Would letting Whisper skip segment timestamp tokens reduce work while retaining word alignment? Keep the same detector, onset processing, five beams, VAD and manual review. On an AMD EPYC 9V74 runner we alternated decoder order within each identical PCM pair. Monolingual inputs were 14 US English and 12 Latin American Spanish synthetic clips, six with 10–16 dB synthetic noise. Explicit mode used the correct language. Auto chose for itself. Count case-, punctuation- and accent-insensitive word edits, with numerals distinct from their written equivalents and missed utterances counted as deletions. Clocks end at a pending editable draft or failed recognition.

| Mode | Frozen exact | Trial exact | Word edits, frozen → trial | Median seconds, frozen → trial | Maximum seconds, frozen → trial |
|---|---:|---:|---:|---:|---:|
| Explicit EN or ES | 8/26 | 7/26 | 61 → 66 of 158 | 0.623 → 1.086 | 0.735 → 2.477 |
| Auto | 7/26 | 5/26 | 69 → 95 of 158 | 0.664 → 1.157 | 0.716 → 3.436 |
| Mixed, Auto only | 0/4 | 0/4 | 20 → 17 of 27 | 0.683 → 1.088 | 0.712 → 2.881 |

**Reject timestamp suppression.** The frozen decoder recognized “Switch to English” while the trial heard “Which language?” Both struggled with names and negation. The control misheard “I meant fifteen bottles, not fifty” as “I meant 15 battles at 50.” Of 12 Spanish clips, Auto labeled three English and rejected one in each arm. None of six noisy clips was exact. Neither arm produced any draft for silence or noise alone in the three language settings. Peak process usage across both arms was 604 MiB. The first runner lacked the optional read speech dependency. No natural recordings contributed to these comparisons.

## When an earlier audio buffer helps

The scheduler experiment kept the complete answer check, sentence boundaries, exclusions for structured text and abbreviations, one warm speech worker and at most two pieces. After validation only, the experimental first group may begin at 42 characters and permit a remainder up to 1.5 times the first group's length. The frozen rule requires the remainder to be no longer than the first group. The effect depends heavily on the distribution of sentence lengths.

The first workflow's voice job failed before its separate fixed-text comparison. The timing harness assumed Linux exposed `/sys/fs/cgroup/cpu.max`. The job still collected all four complete conversational sessions. [The follow-up](https://github.com/BitsTested/Mia/actions/runs/51701122222) recorded the unavailable limits and ran just the separate fixed-text comparison plus a new ASR study. It did not rerun conversational inference. Six selected two-sentence texts, three in each language, met only the proposed split rule. We alternated the order of each pair and cleared replay buffers between renders. A cold Dora warm-up and a separate Claude control are excluded from the six pairs. Both arms delivered all text in order with matching rendered-to-sink hashes and lip cues.

| Warm voice timing on eligible fixtures only | Frozen median | Earlier split median |
|---|---:|---:|
| First buffer | 2.075 s | 0.940 s |
| Complete waveform | 2.075 s | 2.144 s |
| Worker CPU | 3.665 s | 3.760 s |

This reduced first-buffer time in all six selected pairs but increased total preparation time in all six. In the least favorable example the first clip's duration exceeded the remaining preparation time by an estimated 1.29 seconds. There is no evidence that the Ally could prepare the suffix in time under load. Applying the rule to the [previous twelve generated replies](evidence/096-experience/final-spoken/paired-qwen-speech) would change the boundary on block 0 turn 2 and block 1 turn 5. On the [30 hosted Windows answers](evidence/096-experience/fixed-windows/rc-windows/soak.json), turns 11 and 18 would gain a split. This is a text-only check, with no new Windows timing. The small reach, lack of end-to-end median improvement and untested playback continuity make this a lab experiment only.

## Pauses and actual read speech

The Auto recognizer already permits one extra check of two clauses across a clear half-second pause when the short clip's detected language probability is below 0.5. Could confident whole-clip language guesses hide a switch? We disabled only that confidence condition in the private study variant, kept each clause's language checks, and crossed eight sentence sets in four orders each on an EPYC 7763. Each pair received identical PCM with a 600 ms inserted pause. The original ran additional clause detection on four clips and the trial on all 32.

| Auto cases | Frozen exact | Trial exact | Word edits per 100 reference words | Median seconds to draft |
|---|---:|---:|---:|---:|
| Same language | 8/16 | 8/16 | 185 → 182 | 0.836 → 1.934 |
| Language changed | 1/16 | 2/16 | 57 → 51 | 0.872 → 1.974 |

**Reject unconditional pause checks.** They recovered “Buenos días. How are you?” but more than doubled median draft time for both groups. In another mixed case the trial still lost the quantity in “Necesito dos.” The edit counts above 100 reflect a real insertion failure retained in both arms. The first pause run finished all 64 observations, then the optional natural recording loader failed because the installed PyAV rejected faster-whisper's `metadata_errors` argument. Neither failed job gets a passing status.

[The read-only rerun](https://github.com/BitsTested/Mia/actions/runs/51701611405) used SciPy WAV decoding and polyphase resampling in the test harness, independent of the application. The EPYC 9V74 ran the ten previously selected [OpenSLR SLR75](https://www.openslr.org/75/) Venezuelan Spanish read clips through both Auto and explicit Spanish. None met the two-clause condition. All ten were labeled Spanish in Auto. Both settings produced 2/10 normalized exact drafts and 22 edits in 111 words (19.82% WER). Explicit Spanish took 0.646 s median and Auto took 0.721 s. No comparison on the Director's microphone or natural English is available.

The SLR75 excerpts and derived data in `read.jsonl` remain under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/), © Google Inc. 2018–2019, [Guevara-Rukoz et al. 2020](https://aclanthology.org/2020.lrec-1.801/). Selected indexed references, removed letter tags, resampled to mono 16 kHz in memory and generated recognition drafts. No recordings distributed.

## A concrete failure and bounded fix

On a 3.274-second Spanish control, “Llama a mamá. No llames a Juan.” Auto ranked Thai first, retried in English and returned 149 words of “Come on, come on...” after 7.75 seconds. This was displayed to the review code, never sent to Qwen. The earlier protection recognized only repetitions of one word.

[Change a775716](https://github.com/BitsTested/Mia/commit/a775716b58ca963a2fb33b363f6467b73f61fe52) keeps the existing limits of over 24 words and over 12 words per second of recorded input on a forced retry. Only a draft repeating the same one to four words across its full length is rejected. A final incomplete repeat is allowed. The user is asked to repeat or select a language. No silent trimming, extra retry or automatic submission occurs. A genuine changed ending or short negative phrase remains editable. An implausibly fast but genuine repeated phrase could be declined. The guard runs after decoding and does not reduce the delay itself.

- [Same-PCM recognition replay](https://github.com/BitsTested/Mia/actions/runs/51701851098) on the frozen application and a775716 produced **4/9 exact drafts in each** and all nine pairs agreed. Median draft time was 0.597 and 0.661 seconds, maximum 1.430 and 1.440 seconds. The confirmed PCM hash matched the long-loop recording. This time the decoder gave only five repeats of “Come on” on each arm. That is still a wrong transcript, remains below the rejection threshold and requires editing. The long loop was not reproduced in this job.
- The [post-decode replay](../../qa/overnight/speech/replay.py) passed the four actual captured forced drafts with recorded lengths through each digest-checked source revision. The original retained all four. The correction declined the 149-word loop and preserved all three shorter drafts verbatim. This tests the guard at the transcript boundary only. It provides no recognition timing or accuracy claim.
- 47 local speech unit tests passed. Two assertions in the first test run expected a trailing space from a synthetic fixture. We removed that space from the fixture to reflect the existing segment normalization. Tests include realistic repetitions, negations, changed names, the minimum count, the rate boundary and whole-draft loops.

**Disposition.** Retain the narrow post-decode protection. Reject both alternate ASR settings and keep the earlier speech split experimental. No general speed, safety or conversational qualification follows from this study. Neither a new voice nor a change to recognition language selection is warranted. The full Qwen and TTS pipeline measurements above apply to 4d8aaa9 and its scheduling experiment only.

## Evidence and reproduction

Set the shell variable `EVIDENCE` to the extracted speech folder. From the repository root with both Git commits available, run

```sh
python -B -m qa.overnight.speech.report "$EVIDENCE"
python -B qa/overnight/speech/replay.py "$EVIDENCE"
python -B -m unittest discover -s tests -p 'test_*speech*.py'
```

Compare the first two outputs with `summary.json` and `replay.json`. The source JSON files record GitHub artifact IDs and original ZIP digests, verified before extraction. The initial empty render file is represented by the failure log. The folder includes the completed render run and both failure excerpts. Workflow sources and artifacts in order are [6b562eb](https://github.com/BitsTested/Mia/commit/6b562ebe171c21af3dd04b66a6d2b8abe7cdcbe9) for decoder and end-to-end sessions, [41cbf44](https://github.com/BitsTested/Mia/commit/41cbf442eb8ee4c3a0842b997c3b89b2e77a480c) for pause and fixed-text renders, [6e4f6a8](https://github.com/BitsTested/Mia/commit/6e4f6a8db1c017ebf67dac6bad849192fc14c700) for read speech, and a775716 for the forced-retry comparison. All are hosted Linux studies. Timing comparisons are within jobs only.

## Final matched speech comparison on 5e81243

[Run 51702910293](https://github.com/BitsTested/Mia/actions/runs/51702910293/job/159828355638) tested **both actual frozen applications** on one Linux AMD EPYC 7763 host, using the unchanged scheduling rule and the same twelve synthetic inputs and immediate confirmations described above. The [instrumentation commit](https://github.com/BitsTested/Mia/commit/38cf2d602d985ace896d21dc657252eca4d7d860) pinned the two detached worktrees separately. It verified a SHA-256 over the sorted application module names and content digests before loading each application.

| Application | Module digest |
|---|---|
| [4d8aaa9](https://github.com/BitsTested/Mia/commit/4d8aaa94226628d249ae29a1da7a623b6a5fb76d) | `8da4e81e5edfd25758ad620236cc1891ece1e79f5d4b462651c588ed30e5b82f` |
| [5e81243](https://github.com/BitsTested/Mia/commit/5e81243bf9a697a7c3e0e8f2573789fb031f4c99) | `86b77b54562c95f80077d34a88414ebb3cbf767845b8b9b10bbf775270a34caa` |

The English session went first on control, then candidate. The Spanish-to-English session reversed that order. All 24 turns completed with a single request per turn, a single runner start per session, validated mouth cues, matching rendered and delivered buffer hashes and no inference failures. Per-session startup headroom was 13.91–14.37 GiB. The runner peaked at 2,790 MiB in both arms. Driver peaks were 495 and 501 MiB and voice-worker peaks were 616 and 620 MiB respectively. The host used the same model, CPU configuration, zero requested GPU layers and voice in both arms.

| Seconds from injected capture end | Control median | Candidate median | Control p95/max | Candidate p95/max |
|---|---:|---:|---:|---:|
| Editable draft | 0.891 | 0.879 | 1.107 | 1.044 |
| Internal first text | 2.779 | 2.830 | 10.272 | 10.465 |
| Complete text | 6.151 | 6.450 | 14.336 | 14.343 |
| First prepared audio | 8.453 | 8.686 | 18.039 | 17.968 |
| Complete waveform | 9.925 | 9.884 | 19.041 | 18.957 |

The roughly 0.23-second increase in median first-buffer time gives no evidence of a speed improvement. From simulated confirmation, first audio preparation took 7.635 versus 7.853 seconds median. The candidate answered the deliberate greeting error correctly in 5.73 seconds and prepared speech by 7.97 seconds after injected capture end. Human editing time and speaker onset remain unmeasured. The earlier scheduling experiment ran on another CPU and cannot be used as this comparison's baseline.

**No measured conversational gain on these voice cases.** Both arms produced identical drafts, output languages, answers and evaluated prompt token counts (median 32.5 and maximum 258). Each had six exact drafts, 14 word edits in 123 reference words. Both versions preserved the museum correction and the unconfirmed date. Both got the loan wrong, concluding “Now you both owe nothing. The violin is back, and the flute is with her. Everything's returned.” Only the violin had been returned.

One engineering reviewer scored the previously exposed examples identically in both arms with seven strict, three partial and two failed. The reviewer marked the ambiguous sender in the two notes signed “MIA” conservatively as partial, along with the Spanish greeting's invented recent activity. The two loan failures remain even with the intended transcripts. These examples do not qualify as independent evidence. The separate `voice-pair` evidence folder contains the pre-read checklist, grades, original rows, artifact digest and transport summary. After extraction, run `python -I qa/overnight/speech/paired.py report "$EVIDENCE/voice-pair"` with `EVIDENCE` set to the parent folder to recompute that summary.
