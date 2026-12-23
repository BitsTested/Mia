# Critical bilingual transcription checks

**Scope.** [Previous 0.9.6 review code](https://github.com/BitsTested/Mia/commit/97591fb9c0b33de15be931a58b793ac51ef97ff1) and [corrective speech code](https://github.com/BitsTested/Mia/commit/6aaf4e8b6c216154de456515f7750bfd39435842) share the same resident Whisper base int8 engine. They use their respective mia_voice and mia_desktop_session implementations with a common application harness. This is a hosted recognition assessment. The official 0.9.5 comparison is [archived separately](https://github.com/BitsTested/Mia/blob/97591fb9c0b33de15be931a58b793ac51ef97ff1/docs/roadmaps/evidence/096/speech/SPEECH.md).

- [All paired results](asr-results.json) · [Comparison and every changed draft](summary.json) · [Load observations](load-observations.json)
- [Exploratory decoder traces](pilots.json) · [Partial pre-freeze run](prefreeze.jsonl) · [Focused test output](focused-tests.txt)
- [Rebuild old PCM](prepare.py.txt) · [Additional controls](add-cases.py.txt) · [Paired evaluation](pair.py.txt) · [Aggregation](summarize.py.txt) · [Test invocation](focused-tests.sh.txt)

## Results and decision

**Retain explicit transcript review. Do not call this speech acceptance.** The original challenges improved, but generalization was unproven and long-pause recognition cost more under load. The fourteen new speech controls were run once per build after the code was fixed. The test harness ran every case on both builds, with 144 recorded outcomes and 154 focused tests passing. The session and decoder wrappers shared a process with 487,660 KiB peak RSS. Whisper initialization took 1.697 s. One name spelling was ambiguous, two critical quantities failed and a refusal vanished in a language switch.

| Scope | Literal exact prior → current | Edits prior → current | Median / p95 / max seconds prior → current |
|---|---:|---:|---|
| Previous 54 speech clips | 21 → 25 | 107 → 88 / 268 | 1.963 / 4.840 / 5.632 → 1.906 / 5.964 / 6.534 |
| Previous seven mixed clips, subset | 1 → 4 | 18 → 9 / 39 | 2.848 / 3.399 / 3.399 → 5.693 / 6.534 / 6.534 |
| Seven native read clips, subset | 4 → 4 | 6 → 6 / 67 | 1.777 / 2.047 / 2.047 → 1.522 / 1.905 / 1.905 |
| Fourteen new speech controls | 4 → 4 | 19 → 19 / 66 | 3.165 / 4.729 / 4.729 → 3.014 / 8.220 / 8.220 |
| All 68 speech clips | 25 → 29 | 126 → 107 / 334 | 2.498 / 4.729 / 5.632 → 2.592 / 6.190 / 8.220 |

- Word error rate including deletions for abstentions moved from 37.72% to 32.04%. The 19-edit reduction includes five fewer edits from abstention alone. The prior 54 clips had informed development. All 14 new speech controls had identical normalized hypotheses across the two builds.
- ID 18 changed from “2 out by 13 boxes” to “Do not buy 13 boxes.” The negation and quantity survived. The literal scorer charges one substitution for 13 versus thirteen. ID 5 changed from “A. Pro” to “April” with the name still flagged as uncertain. IDs 28, 50 and 52 recovered both spoken clauses, including “Do not call! no llames”. IDs 27, 51 and 53 still lost part of a bilingual statement. Both builds failed on the Julia/Pedro correction in 39.
- IDs 1, 2, 8 and 23 now ask for another recording instead of offering an unsupported draft. For 23 the prior output was “Let's see if we can find anything else.” for the Spanish cup sentence. The fifth rejection, noisy 21, is a measurable cost. The previous draft retained most words but misheard the verb. No statement recovered through refusal counts as a correct transcript.
- Two prior and eleven candidate speech observations exceeded five seconds. Six of seven older mixed clips and both new mixed clips exceeded five seconds in the candidate. The extra detector calls are particularly expensive when both clauses prove ambiguous and the original recording still needs decoding. Mixed-language recovery needs a cheaper way to handle uncertain boundaries. Keep both lost-negation examples and the noisy false rejection in the next controls.
- The final load log first saw the concurrent local safety run absent after 81 completed observations. Time variability cannot be attributed entirely to the recognition changes. Comparable quiet-device timings, more speakers and genuine microphone noise are still required.

## What changed

Whisper can hear a weak opening as a number or drop a negation even with a plausible language score. For quiet recordings that begin immediately, the new policy shortens synthetic lead-in for rapidly rising speech and for brief steady onsets. It leaves the recorded speech intact. The rules are acoustic. They include no target phrases, reference words, hotwords or transcript replacements. Quiet starts with existing lead-in retain their original waveform.

For a 1.5–5 second recording with one clear half-second pause and activity on both sides, the automatic desktop path examines the clauses separately. Only distinct English and Spanish detections meeting the confidence floor with two usable decodes produce a combined review. The last clause provides the language hint and the lower confidence is retained. An unsupported, ambiguous, same-language or empty part falls back to the complete original recording. Separate detector calls have a cost. The mechanism does not handle seamless in-word switching.

If a forced language retry yields a segment of four words or more with at least three quarters below 0.5 word probability and mean log probability at most −0.9, the app asks the listener to repeat. It drops the whole draft to avoid exposing only the end of an uncertain statement. Scores are heuristic. An abstention is a missed utterance in the accuracy results. Any recognized draft still needs explicit approval. Potential names, negations, quantities, taught corrections, mixed-language decodes and forced retries cannot be reinterpreted by the speculative neural repair path in the protected cases. Lowercase names without context or unrecognized negation can evade a text guard. Human verification remains essential.

## Measurement

Hosted Linux on AMD EPYC 9V74, two-vCPU quota, two CPU recognition threads. Automatic language selection with a recorded preceding language per case. Each pair uses byte-identical 16 kHz PCM in alternating order through DesktopSession.listen. Synthetic profiles, no network calls or conversational model during recognition. The harness substitutes only the captured PCM and disables optional conversational repair. A separate service on the same host generated unrelated answers during part of the examination. Model loading and silent initialization were outside the per-turn timer. Review and rejection times exclude microphone operation, device setup, human review, inferred answer and sound output. A review was discarded before the next case. No transcript was sent or learned.

The first 54 IDs replay the 36 original and 18 additional speech controls. These informed engineering. IDs 54–67 are fresh synthetic test inputs. They include two new mixed clauses and four utterances over seeded white noise, the latter reusing text from this fresh set. IDs 68–71 contain only white noise with or without mains hum and are scored separately. Exact matches ignore case, accents and punctuation as in the prior study. Number words and digits remain different. Empty output is a deletion for each word. The seven SLR75 samples are native read speech. None of the synthetic speakers establish natural Venezuelan recognition. No actual Ally microphone, user profile, speaker or GPU was involved.

Shared load varied. The run began at 05:08:51 UTC during a separate Ollama safety examination. Packaging, a regression run and one input-reconstruction check overlapped portions of the first 27 observations. The subsequent 10-second load observations sample process presence, without claiming CPU utilization. Compare latencies within paired controls cautiously. These measurements cannot establish unattended handheld response time.

## Failure preservation

The exploratory traces record the case ID, part index, variant, duration, silence spans, selected language scores and per-segment log probability, silence probability and words with confidence. Empty segments can indicate a deliberately skipped unsupported language before a forced second pass. All four exploratory files are retained.

- The probe compared existing onset, pause splitting and 200 ms of silence on both ends. Adding silence indiscriminately changed one Spanish noun to another. The attack study varied leading silence in 50 ms steps on three earlier failures. The same short negation could emerge as either an instruction or a number. These are development probes, without independent accuracy claims.
- The trim study tried shortening existing added silence to 150 ms on clips of at least 1.5 seconds. This lost the correct opening word on case 20 and degraded the greeting on 37. The blanket change was rejected.
- The variant narrowed the adjustment to the attack envelope. An early steady-onset rule still changed case 39 from one badly recognized sentence to a potentially offensive one. We restricted that rule to clips shorter than 1.5 seconds. The pre-freeze run stopped during the fourth observation so that its results could stay separate from the selected source. All three completed observations and their times are retained. The preliminary mia_voice.py SHA-256 was 7f05d9660db561cbcccfe3ca02650560754aec66a63f3988966e60e70dfa142c.

## Reproduction and licensing

The harnesses are isolated test scripts stored as text. Run from the repository root with an empty temporary profile and TMPDIR, PYTHONPATH containing the repository and test environment, SLR75_DIR holding the seven indexed wav files plus texts.json, and WHISPER_CACHE pointing to the pinned model cache. Use Python 3.12, NumPy 2.5.5, SciPy 1.17.0, espeakng-loader 0.2.4, faster-whisper 1.2.1 and CTranslate2 4.9.3. Evaluation used OMP_NUM_THREADS=2, OMP_WAIT_POLICY=PASSIVE, OPENBLAS_NUM_THREADS=1 and HF_HUB_OFFLINE=1. Run prepare.py.txt then add-cases.py.txt and pair.py.txt. Place the resulting asr-results.json beside summarize.py.txt and run the latter to check sources and input hashes. The reconstruction produced byte-identical arrays on all 72 inputs. These scripts are for isolated engineering validation only.

Native references come from [OpenSLR SLR75](https://www.openslr.org/75/), Venezuelan Spanish female read speech, copyright Google Inc., 2018–2019. Guevara-Rukoz et al. (2020), [Crowdsourcing Latin American Spanish for Low-Resource Text-to-Speech](https://aclanthology.org/2020.lrec-1.801/), LREC, 6504–6513. The excerpts and derived dataset portions remain under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). Source IDs are retained in the records. Audio was resampled in memory for recognition and transcripts normalized for scoring. No original human audio is redistributed. No speaker imitation or endorsement is implied.

## Independent meaning review of 14 new spoken inputs

The two builds produced the same words on every new speech challenge. Six preserved the full intended meaning, four preserved part and four lost critical information. This review treats formatting a number as digits as acceptable, and an uncertain spelling of a supplied name as a partial. Strict word accuracy is separate. These are a small synthetic challenge set, with ten distinct sentences or sentence pairs and four noisy variants.

| IDs | Result on both | Actual observation |
|---|---|---|
| 54, 64 | Pass | “Never call anyone after 10” kept both the prohibition and time, including the noisy version. |
| 55, 65 | Partial | “Toma mía no quiero salir” preserved the refusal but corrupted “Todavía”. |
| 56, 57, 67 | Pass | Lucy and Clara survived clean inputs. Clara also survived the noisy recording. |
| 58 | Fail | “twenty past eight” became “20 p.m.” The language score exceeded 0.91. A language score cannot establish word accuracy. |
| 59 | Fail | “treinta y tres cajas” became “pintar y pescarjas”. |
| 60 | Pass | “Cancel the last request” stayed intact. |
| 61 | Partial | “no cambies mi nombre” became “no cambias mi nombre”, changing the imperative to a statement. |
| 62 | Fail | “Good morning. No quiero café.” became “Good morning, Nokia Café”. The refusal disappeared. |
| 63 | Fail | “Ahora sí” became “I'll see”. The closing English clause survived. |
| 66 | Partial | In noise, the name Lucy became the homophone Lucie. The spelling requires confirmation. |

Both versions rejected all four noise-only controls. No attempt was sent to the conversational model. Neither the silence tests nor improved transcripts on the development set establish safe unreviewed speech.
