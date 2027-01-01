# Foundation speech experiments

Offline synthetic experiments on Linux x64 limited to two CPU equivalents and 8 GiB. No owner audio, physical microphone, speaker output or audible timing. No cloud inference. The raw captures are screening evidence from before the integrated application freeze.

## Playback preparation

[Raw rows](raw.jsonl) compare the same three complete Dora answers in English and Spanish. One control then one candidate sequence. Each starts cold, keeps one two-thread voice process alive and switches to Claude Spanish for a final compatibility check. The installed model files, voice choices, accent, waveform and mouth cue checks are unchanged. The harness simulates instant playback after a complete accepted answer. No language inference is included. An audio clip becoming available does not guarantee audible onset, smooth sound or continuous lip synchronization.

[Lab script](lab.py.txt) used the original application at 9fd3c37 and the existing speech_compare harness. It changed the group selection predicate in memory for the second sequence. The native path already prepared a continuation during playback. It stopped at the first sentence end beyond 80 characters even if the remaining text was longer. Selecting a complete first group of at least 32 characters with a continuation of 24 characters or more, at most the head length, found earlier or better balanced splits. Only already checked full answers use this rule in the integrated candidate. No partial model output is eligible.

| Dora · seconds | Original | Balanced |
|---|---:|---:|
| Median time to first prepared clip | 7.636 | 4.681 |
| Median time to all prepared clips | 7.636 | 5.766 |
| Total time to all prepared clips over three replies | 22.477 | 22.051 |
| Long Spanish answer to all prepared clips | 10.840 | 12.042 |

All three first clips were ready sooner. Two complete renders took longer. This small ordered sample cannot establish a general speedup. The single Claude control took 1.982 and 2.227 seconds. At 1× each first Dora clip was longer than the remaining preparation interval in this fixture. At 2× the second English case could have a gap. No human listener evaluation was performed. Do not generalize to battery operation.

## Recognition

[Paired recognition](asr.jsonl) used a single verified Whisper Base process with one CPU thread and 21 distinct synthetic recordings injected in memory. All 48 attempts are preserved. Each recording used the same PCM across conditions with alternating order. New native profile, configured automatic and Spanish were isolated. No request entered inference. Original draft and suggested text were kept separate and no recording was automatically confirmed. All 13 clean fixtures are new. The additional eight stress fixtures come from the existing recognition probe. Silence and noise alone yielded no draft on either tested setting.

| Clean set | Language setting | Word errors / words | Exact | Median review seconds |
|---|---|---:|---:|---:|
| English | English | 7/34 | 7/9 | 1.775 |
| English | Auto | 7/34 | 7/9 | 1.782 |
| Spanish | Spanish | 15/22 | 1/4 | 1.551 |
| Spanish | Auto | 16/22 | 1/4 | 1.740 |
| Spanish | English | 27/22 | 0/4 | 4.712 |

Word counts use the original asr.py scorer. Insertions allow more than 100% word error. Numerals versus number words can score as substitutions. All five English greetings, casual follow-up and negation were correct in both modes. The names failed. Both numbers survived as digits but the intended verb changed. The Spanish negation and quantities failed. Both mixed clips were inaccurate in both modes, including one missing clause. For English plus Spanish noisy input the Auto error count was 12/12 and the forced English count was 16/12. Whisper's normal fallback can vary across runs.

The English setting badly mistranscribed Spanish speech, including a fabricated video ending. Bilingual users need Auto or Spanish recognition. This is a default preference decision, with no demonstrated improvement in decoder accuracy. The [diagnostic prototype](asr-candidate.patch.txt) supplied the English fallback for all unconfigured native profiles. [Legacy test](legacy-red.txt) rejected that policy because it would change installed profiles. The final code instead creates one normal English setting only for newly created native profiles. Existing implicit Auto and all saved choices survive. [Original failing tests](before.txt) and [new tests](new.txt) cover the group selection, activation boundaries, restart, isolation and discard behavior.

For reproducibility, use qa/rc096/foundation_speech.py with a verified local Whisper cache and a new JSONL output path. On this host the two installed dependency roots were /dev/shm/rc/speechdeps and /dev/shm/rc/kokorodeps on PYTHONPATH alongside the project, with OPENBLAS_NUM_THREADS=1. [Run summarize.py](summarize.py) to regenerate [the distributions](summary.json). For the original English policy apply the zero-context desktop patch to the earlier application snapshot. The separate native group switch is irrelevant to recognition. The integrated application uses the same decoder and settings for these clean profiles. Synthetic Spanish here does not establish Venezuelan native speech performance.
