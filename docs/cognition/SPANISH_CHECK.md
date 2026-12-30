# Spanish recognition fault isolation · 0.9.6 lab

**Keep the existing recognizer, current manual language controls and mandatory review.** The synthetic tests found both wrong language selection and major decoding errors even with the right language. No recognition default, confidence threshold, app or voice was changed. The alternative trials in this note operate offline on synthetic inputs. They cannot establish reliability with a Venezuelan speaker, a physical microphone or the Ally.

## Reproducing the pipeline incident

The same eSpeak calls as [the spoken pipeline](../../qa/cognitive/pipeline.py) reproduced the draft “K-O-S-N-B-K-S-A” for “¿Qué hora es en mi casa?” with an English previous turn. This is a regeneration using the same call order. The earlier pipeline did not store a waveform digest. The new run preserves its PCM digest. The four other previous Spanish fixtures reproduced their [original recorded digests](evidence/speech-asr.jsonl) exactly.

1. The installed [eSpeak profiles](evidence/spanish-profiles.json) resolve es-419 to Latin American Spanish and es to Spanish from Spain. Locale es-VE failed selection. The generator requested es-419 at 145 words/minute. The phoneme probe returned “kˈe ˈoɾa ˈes en mi kˈasa”. No English source voice was selected for this utterance.
2. Multilingual Base assigned Thai 79.99%, Spanish 5.54% and English 1.43%. The unsupported language path skipped initial decoding. The [retry policy](../../mia_voice.py) requires a supported language to score at least 10% and at least double the other candidate. The recording did not qualify. [DesktopSession.listen](../../mia_desktop_session.py) reused the prior English chat language and the forced retry surfaced the letter sequence. The 1.0 on a forced decode represents the requested language, never calibrated confidence in the text.
3. Explicit Spanish on the identical waveform produced “Que os es enbícasa”. Lowering the retry threshold would not guarantee a correct answer. Slowing the same clip to 85% tempo and explicitly requesting Spanish recovered all words but changed the question to “¡Qué hora es en mi casa!”. The same intervention dropped safety exclusions on fresh clips.

## Matched evaluation

One hosted CPU, one decoding thread, verified local multilingual Base int8, five beams. The first five items are the four prior Spanish fixtures plus the pipeline question. Eight additional items were frozen before running comparisons. They include two greetings, two ordinary questions, two quantities and two prohibitions. Synthetic speeds range from 145 to 200 words/minute. Each test begins with previous conversation language English. The recording boundary is substituted. The first three arms rotate order per item using one resident model. All failed recognitions count as deletions. Exact match ignores case, punctuation and accents. Digit notation differs from word spelling. Insertion errors can push WER above 100%. P95 equals maximum for these sample sizes.

| Arm | Exact / 13 | WER across 61 words | Rejected | Median / p95 ms | Fresh exact / 8 | Fresh edits / 37 | Critical terms / 12 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Auto | 3 | 74 (121.3%) | 1 | 1864 / 5153 | 3 | 52 | 7 |
| Explicit es | 4 | 28 (45.9%) | 0 | 1648 / 4317 | 4 | 13 | 7 |
| Slower + es | 2 | 33 (54.1%) | 0 | 1802 / 7026 | 1 | 20 | 4 |
| Auto at zero temperature | 3 | 39 (63.9%) | 1 | 2132 / 2735 | 3 | 17 | 7 |
| Auto, +f3 source | 0 | 58 (95.1%) | 3 | 1724 / 27798 | 0 | 35 | 3 |
| Auto, Claude source | 7 | 14 (22.9%) | 0 | 1852 / 2348 | 4 | 10 | 10 |

The first four arms use the same source PCM per phrase. The slower arm applies FFmpeg 7.1.5 atempo=0.85 before Spanish decoding, with subprocess time included. The fixed-temperature experiment supplies temperature 0 to *every* automatic decode, disabling the normal fallback to stochastic temperatures. Ordinary app retries in a forced language already use zero temperature. Each separate process primes VAD and excludes model load and synthesis from recognition latency. The final two automatic arms vary the input voice on the same text, so their WER is a source-sensitivity test. eSpeak +f3 modifies the voice variant at the original WPM. Claude uses the existing verified nonregional Spanish Piper engine at its own native tempo. These are software sources only. No synthetic controls are evidence of Venezuelan authenticity.

The English-to-Spanish switch and the acoustic decoder fail separately. On original auto, three clips were initially labeled Japanese and two Thai. On the Friday question the recognizer identified Spanish, then produced a long unsupported list of digits. All edits are counted. Both automatic and explicit Spanish reported 45 instead of 42. Both preserved “Nunca uses esa escalera rota.” Slowed Spanish changed it to “Un cáncer es la escala rota.” and also omitted the prohibition from “No toques el cable mojado.” Reject general slowing and language forcing. The forced Spanish setting remains a deliberate operator choice.

The critical-word check is a retrospective diagnostic on items 10–13. It counts 42 as a single quantity, 9, no and 5 separately, then all four content words of each prohibition. Presence does not prove meaning or correct word order. No inferred edits, recognition commands, conversations, memory writes to production, synthesis of user data or hardware capture occurred.

**Source sensitivity.** Changing only the generator variant and rerendering the bank with +f3 gave zero exact matches. Two short clips took 25.70 and 27.80 seconds to return despite Spanish being identified immediately. The traces do not isolate the duration of each internal decoding attempt, so this does not establish why those calls took so long. The Claude input control had seven exact matches and recovered the quantities as digits, but “No toques el cable mojado” became “Noto que es el cable mojado.” The negative instruction was lost. A naturally timed, cleaner synthetic stimulus can make the same recognizer appear more reliable without fixing critical errors.

## Evidence and reproduction

[Matched transcripts and detector traces](evidence/spanish-pair.jsonl) · [Zero-temperature traces](evidence/spanish-fixed.jsonl) · [Voice variant](evidence/spanish-f3.jsonl) · [Claude source](evidence/spanish-claude.jsonl) · [Summary](evidence/spanish-summary.json)

Use the same hosted environment, temporary private paths and local dependency pins as [the speech experiments](SPEECH_AND_EMBODIMENT.md). Run each command in a fresh Python process with a common fresh TMPDIR, one CPU, root on PYTHONPATH, the pinned Whisper cache and an isolated home containing only the verified Claude assets. Do not overwrite historical evidence. The generator enforces the existing four hashes. The scorer checks matched input hashes for every unmodified arm.

```sh
python docs/cognition/evidence/spanish-pair.py.txt --pipeline
python docs/cognition/evidence/spanish-pair.py.txt
python docs/cognition/evidence/spanish-pair.py.txt --fixed
python docs/cognition/evidence/spanish-variants.py.txt
python docs/cognition/evidence/spanish-variants.py.txt --claude
python docs/cognition/evidence/spanish-score.py.txt "$TMPDIR"
```

The original acoustic path permits stochastic decoding on hard audio. Exact outputs and timings may vary. Raw failures are retained without selecting a better retry. Before any policy change, repeat on independent natural Spanish recordings, English controls, silence, background noise and mixed-language critical statements. Verify forced and automatic language paths separately. An unsupported-language fallback that emits a spelling sequence or an implausible digit burst warrants explicit correction or a new recording. Never interpret it as a command.

**Disposition of fixed temperature.** The digit burst disappeared and the worst call fell to 2.735 s, but the replacement still read “Wanto falta para el hielness.” The known time question remained wrong. With unchanged exact and critical-term counts, a slower observed median and one stochastic baseline trial, this merits a repeatable hard-audio comparison before changing the decoding policy. No deployment recommended.
