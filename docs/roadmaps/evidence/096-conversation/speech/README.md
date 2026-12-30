# Whisper Base recognition and confirmation

**Retain beam five and editable confirmation.** Widening the search to eight left the exact match count unchanged and lost both numbers in a previously correct transcript. The control also made serious errors. A greeting in noise became a statement about death. No draft was confirmed or acted upon. The study left the application, English default for fresh native profiles, Spanish and Auto options and playback preferences unchanged.

## Results

| Input language policy | Beam | Exact speech drafts | Word errors | Median review s | p95 s | Max s |
|---|---:|---:|---:|---:|---:|---:|
| Explicit | 5 | 17/34 | 58/205 | 1.210 | 4.082 | 4.524 |
| Explicit | 8 | 17/34 | 59/205 | 1.334 | 3.053 | 3.608 |
| Auto | 5 | 17/34 | 62/205 | 1.272 | 1.596 | 1.641 |
| Auto | 8 | 17/34 | 63/205 | 1.274 | 2.905 | 3.083 |

All 60 control drafts or rejections on the previously used signals matched the prior record. All 136 speech attempts reached pending review without automatic edits. Silence and noise alone produced eight rejections. The median paired time change at width eight was +77 ms in explicit mode and −29 ms in Auto. Model initialization took 1.352 seconds separately. The process peaked at 526 MiB across both widths. The 29 focused software tests passed. Speech reliability remains unproven.

* **Greetings, IDs 1, 11 and 31–36.** All four conditions were exact on both clean greetings at 135, 164 and 205 words per minute. At 6 dB, every condition missed both greetings. English heard “Hi, Mia” as “I'm dead.” at width five and “I'm here.” at width eight. The [reversed-order repeat](noisy.jsonl) returned “I'm here.” at both widths with a reported final temperature of 1.0. Auto retried and returned “I'm dead.” at both widths in both runs, with zero temperature on the repeat. “Hi, how are you doing?” became “I hope I can help you heal him.” across both runs and all settings. The error also occurred at zero temperature.
* **Numbers, IDs 13, 15 and 17.** For “I said fourteen, not forty,” width five returned “I said 14, not 40” and width eight returned “I said forwarding, not forwarding.” Both had two literal word errors. All [eight additional decodes](repeat.jsonl) reproduced this difference with temperature zero. The wrong output had a higher average log probability (−0.713 vs −0.777), so picking the higher score would also fail here. Neither width retained the numbers at 10 dB. Both discarded “not” and rendered “six fifteen, not six fifty” as “650.650”.
* **Names and language changes, IDs 12, 14, 18–20.** Both widths changed Marisol and Ben, lost Maya, and misheard the Spanish part of both mixed recordings in both settings. “No veinte” became “Not ready.” The shorter English negation in ID 7 survived throughout.
* **Spanish, IDs 21–28.** The two synthetic Spanish questions had 5→7 literal errors in explicit Spanish and 9→11 in Auto. Neither mode recovered the time request. Auto returned a sequence of letters for it. The six noisy Venezuelan readings improved from 17 to 15 errors in both modes, entirely on ID 26. “85” became “825” for 8:25, with the booking request still distorted. The food restriction remained garbled. Only one of the six readings matched exactly under each setting, though two more differences involved digits replacing number words.

## Comparison design

[Paired runner](paired.py) · [144 attempts](paired.jsonl) · [Scorer](report.py) · [Summary](summary.json) · [Number repeat](repeat.py) · [Number results](repeat.jsonl) · [Noise repeat](noisy.py) · [Noise results](noisy.jsonl) · [Focused tests](tests.txt)

A single resident multilingual Whisper Base int8 model used two CPU threads on Linux x64, Python 3.12.14, AMD EPYC 9V74 host with two CPU equivalents and 8 GiB cgroup memory. The evidence header records the model digest, snapshot, library versions and source hashes. Model loading was timed separately. The control used `LocalSpeech` unchanged. The experiment changed only `beam_size` from 5 to 8 at the recognizer boundary, widening the set of hypotheses considered at each decoding step. The ordinary temperature fallback, language selection, automatic retry policy, word timestamps and voice activity detection remained enabled as in the application. No hints, supplied answer, hotwords or transcript replacements.

Each of 36 mono 16 kHz signals went to both decoders in both language settings. Explicit means English for English, English-first mixed and nonspeech inputs, Spanish for Spanish inputs. Auto is the existing bilingual option. Position alternated across conditions. Six disposable native desktop profile databases isolated width and mode. Each profile started in English. The Spanish and Auto profiles were configured explicitly with spoken output disabled as in the prior test. Dora and regional voice preferences stayed at their defaults. The experiment used no existing user data. The runner checked preferences after each attempt and verified that the review suggestion matched the recognizer output. It discarded all pending drafts. A guard would fail the test on any attempt to answer or repair a transcript.

The first 30 signal hashes match the [previous qualification](../../096-qualification/speech/README.md), including six exposed Venezuelan readings with added Gaussian noise at 10 dB signal-to-noise ratio. The additional six signals use the same eSpeak US English voice for “Hi, Mia” and “Hi, how are you doing?” at 135 and 205 words per minute, and 164 with 6 dB Gaussian noise. These variations test two phrases with a single synthetic voice. Only the Venezuelan read speech uses human voices. These results cannot establish accuracy on spontaneous Philadelphia-region English, real room noise or a physical handheld microphone.

Timings run from prerecorded signal injection through pending review or rejection, excluding microphone acquisition, human decisions, answer generation and playback. The p95 uses nearest rank. Literal word error uses the repository's tokenization, ignoring punctuation, case and accents and counting digits separately from words. Every rejected speech word is a deletion. The two nonspeech fixtures are excluded from speech accuracy and latency. Differences on these small repeated samples are descriptive.

## Reproduction

Run from the checkout root with the pinned dependencies on the Python import path, ffmpeg, the verified offline Whisper cache, the same ten private SLR75 recordings with their reference file, and a fresh scratch directory. The [prior setup](../../096-qualification/speech/README.md) documents the audio sources. Keep all WAVs outside the checkout. Use ordinary Python with assertions enabled. Normal decoding fallback may vary.

```sh
export PYTHONDONTWRITEBYTECODE=1 HF_HUB_OFFLINE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
export PYTHONPATH="$PWD:$PYTHONPATH" TMPDIR="$SCRATCH"
s=docs/roadmaps/evidence/096-conversation/speech
python "$s/paired.py" "$WHISPER_CACHE" "$PRIVATE_SLR75" "$SCRATCH/paired.jsonl"
python "$s/report.py" "$SCRATCH/paired.jsonl" > "$SCRATCH/summary.json"
python "$s/repeat.py" "$WHISPER_CACHE" "$SCRATCH/paired.jsonl" "$SCRATCH/repeat.jsonl"
python "$s/noisy.py" "$WHISPER_CACHE" "$PRIVATE_SLR75" "$SCRATCH/paired.jsonl" "$SCRATCH/noisy.jsonl"
PYTHONPATH="$PYTHONPATH:$PWD/tests" python -m unittest -v test_speech_boundary_095 test_speech_recovery_096 test_voice_architecture_096 test_native_speech_096 test_bilingual_voice
python "$s/report.py" | cmp - "$s/summary.json"
```

The final command verifies the archived summary and both repeat logs without models or audio. The 16 additional decodes followed up observed errors and are excluded from the main scores.

[OpenSLR SLR75](https://www.openslr.org/75/) Venezuelan Spanish female read speech, copyright Google Inc., 2018–2019. Guevara-Rukoz et al. (2020), [Crowdsourcing Latin American Spanish for Low-Resource Text-to-Speech](https://aclanthology.org/2020.lrec-1.801/), LREC, pp. 6504–6513. Index excerpts and derived dataset portions remain under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). The existing loader removed letter tags and resampled WAVs. The prior QA script added noise. The runner generated and scored recognition drafts. No audio is distributed.
