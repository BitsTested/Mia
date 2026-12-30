# Conversational qualification · speech lab

**Keep explicit transcript review and the existing two-thread voice renderer.** A forced language alone did not recover critical words. Preserve English on fresh native profiles, intentional Spanish and explicit bilingual Auto, independently of the selected playback voice. This is a component study of the foundation speech code. It offers no physical microphone, listener or acceptance score. The files record source hashes, model IDs, package versions and synthetic trial inputs. Linux x64, two CPU equivalents, 8 GiB cgroup, offline execution. No user conversations or audio were used.

## Failure attribution

[J · E4 audio errors](../../096-foundation/speech/E4.jsonl) occurred before correction and generation. In source turns 2 and 5 the recognizer substituted “right” for “dry” and “meant” for “bent.” In turns 3 and 6 it converted a Spanish time question to English letters and mangled “producen.” The historical probe then supplied the correct references as simulated review. These failures cannot explain mistakes in the separate typed examination. Both Spanish prompts were synthesized again here with new PCM, with one identical signal shared across both modes for each trial. Explicit Spanish stopped the English letters on the time question but still lost the time request.

## Paired recognition

[Raw 60 attempts](recognition.jsonl) · [CPU control](threads.jsonl) · [Calculated results](summary.json)

The pinned multilingual Whisper Base int8 ran at beam five, one CPU thread for the language comparison. Each pair shared an identical 16 kHz signal. The desktop used three isolated profiles and alternated the order of modes. Each time covers injection through pending review or rejection. It excludes initial load, user decisions, response generation and playback. Word error uses the repository's case, accent and punctuation normalization. Digits and number words differ. No output was inferred or submitted. All four silence and noise-only checks rejected without a transcript. No original text changed in the proposed review text in these 60 attempts.

| Group | Explicit mode | Literal word errors, explicit / Auto | Exact drafts, explicit / Auto | Median seconds, explicit / Auto |
|---|---|---|---|---|
| Clean synthetic US English | English | 12/76 · 12/76 | 11/15 · 11/15 | 1.679 · 1.819 |
| US English with 10 dB noise | English | 7/14 · 7/14 | 1/3 · 1/3 | 1.561 · 1.612 |
| Synthetic English followed by Spanish | English | 7/11 · 7/11 | 0/2 · 0/2 | 1.845 · 2.218 |
| Synthetic Latin American Spanish | Spanish | 5/12 · 9/12 | 0/2 · 0/2 | 3.124 · 2.053 |
| Native Venezuelan read speech with 10 dB noise | Spanish | 17/71 · 17/71 | 1/6 · 1/6 | 2.006 · 2.166 |

Both modes matched the ten requested English prompts and “Hi, how are you doing?” exactly after normalization. This small synthetic result cannot establish Philadelphia English accuracy. There was no approved Philadelphia-region human test bank available. Both modes changed Marisol and Ben, lost Maya, and dropped “not” in a time correction. In contrast, “14, not 40” preserved the correction despite two literal scoring errors. Both mixed examples lost the Spanish clause. In the Venezuelan set all six automatic language labels were Spanish. Two number changes were formatting only. One 8:25 time became 85. The food restriction was distorted. The [previous clean set](../../096-playtest/speech/review.md) already showed both of those errors. The noisy experiment uses six previously exposed clips from distinct speaker prefixes with fresh Gaussian noise. It establishes neither independent speaker generalization nor spontaneous conversational reliability.

## Thread allocation

A fresh process used the automatic Linux allocation of two CPU threads on the identical 30 signal hashes. Each input used the corresponding dedicated language or Auto on mixed and nonspeech fixtures. The 28 speech references had identical drafts between one and two threads, including the numeric mistakes, with 48/184 literal errors (26.09%) and 13 exact. Both nonspeech samples stayed empty. Median speech review fell from 1.767 to 1.267 seconds, while p95 grew from 2.395 to 2.885 seconds. Maximum was 4.891 versus 2.955 seconds. Peak process memory rose from 521 MiB to 540 MiB. Model initialization of 1.408 and 0.463 seconds is separate. The one-thread pass always ran first, allowing warm filesystem caches to favor the second. This does not select a thread count for a physical Ryzen Z2 A. Keep the current automatic policy until actual battery and AC evidence exists.

## Same-answer voice timing

[14 real offline renders](voice.jsonl) used the six complete E4 answers per arm, plus a repeated greeting immediately before changing voices. One verified regional Dora worker handled the five distinct Dora answers and repeated greeting. The Claude Spanish control then replaced it. Each arm started cold, first with two ONNX threads then with one. Cache entries were cleared before each turn. Each segment produced mouth cues and a checked complete waveform. The WAV hashes matched the data received by simulated playback within each trial. No generated drafts were spoken. No ASR or LLM ran concurrently.

| Seconds for the six distinct answers | Two threads | One thread |
|---|---:|---:|
| First ready median | 3.044 | 4.398 |
| Full waveform median | 4.047 | 5.249 |
| Full waveform maximum | 4.940 | 7.657 |
| Cold Dora greeting | 4.589 | 6.090 |
| Same greeting resident | 2.551 | 2.621 |
| Cold Claude control | 2.945 | 3.035 |

The one-thread worker saved under 1 MiB at peak and was slower overall. The two-thread arm peaked at 543 MiB and took a median 3.91 seconds in synthesis with 0.9 ms for mouth cues. Prioritize keeping the validated worker resident only where memory permits. The two grouped replies had enough measured first-clip duration at 1× to cover remaining preparation. At 2× the one-thread arm would run short in both and the two-thread margin fell to 0.26 seconds in Spanish, before actual playback or retiming overhead. The single ordering, changing warm caches and small set limit precision. Waveform readiness is internal. Audible onset, sustained playback and physical interruption remain unmeasured. Do not add speech-only times to unrelated inference medians to infer end-to-end performance.

## Reproduction

Run from the repository root using a new private scratch folder, verified model caches, installed speech dependencies and Python import paths including this checkout. Use the existing [SLR75 acquisition helper](../../../../../qa/rc096/venezuelan_review.py) with an empty private directory before the offline phase, or reuse the exact ten-clip directory if already present. No output may overwrite an earlier trial.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 HF_HUB_OFFLINE=1 PYTHONDONTWRITEBYTECODE=1
s=docs/roadmaps/evidence/096-qualification/speech
python "$s/recognition_probe.py" "$WHISPER_CACHE" "$PRIVATE_SLR75" "$SCRATCH/recognition.jsonl"
python "$s/voice_probe.py" "$VOICE_ASSETS" "$SCRATCH/voice.jsonl"
python "$s/thread_probe.py" "$WHISPER_CACHE" "$PRIVATE_SLR75" "$SCRATCH/recognition.jsonl" "$SCRATCH/threads.jsonl"
python "$s/report.py"
```

The last command recalculates the archived report using evidence beside the script. For a new calculation reproduce the relative evidence layout in a separate checkout. Keep the same prior E4 answers and script bytes there. Normal decoder fallback can vary. No audio is distributed.

[OpenSLR SLR75](https://www.openslr.org/75/) Venezuelan Spanish female read speech, copyright Google Inc., 2018–2019. Guevara-Rukoz et al. (2020), [Crowdsourcing Latin American Spanish for Low-Resource Text-to-Speech](https://aclanthology.org/2020.lrec-1.801/), LREC, pp. 6504–6513. Reference excerpts and derived dataset portions remain [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). The source index tags were cleaned, WAVs resampled, noise added and recognition drafts scored. No license change to MIA code is implied.
