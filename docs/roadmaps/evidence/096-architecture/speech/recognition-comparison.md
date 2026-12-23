# Recognition comparison under the 0.9.6 freeze

**Keep Base.** Multilingual Small did not improve the complete shared bank. Its single-core median exceeded five seconds, and one switch took 16 seconds. The smaller Tiny competitor lost substantially more critical language. All weights remained isolated in engineering scratch. No application default or installer changed.

## Matching the alternatives

The existing [Base](base.jsonl) and [Tiny](tiny.jsonl) traces and the [Small](small.jsonl) follow-up use the same 27 PCM buffers under the [baseline](https://github.com/BitsTested/Mia/commit/0f6405277c88cbae8b2c44554231f6661e168dd6) speech recognition path, one pinned CPU, int8 and automatic language. All PCM hashes matched. Each run used an isolated process and model with a fresh profile and a deliberate opposite-language prior. Host loads varied between runs. No live microphones, playback, neural correction calls, observed Radeon work or Ally results were involved.

[Summary](common-summary.json) · [All term judgments](common-critical.jsonl) · [Scoring script](critical.py.txt)

| Metric | Base | Tiny | Small |
|---|---:|---:|---:|
| Init, seconds | 1.703 | 0.442 | 2.905 |
| Process peak, KiB | 488,688 | 349,072 | 685,720 |
| 23 spoken turns, median / p95 / max seconds | 1.941 / 4.629 / 4.717 | 0.921 / 2.204 / 2.922 | 5.230 / 8.235 / 16.016 |
| Word errors / 158 | 42 (26.58%) | 65 (41.14%) | 45 (28.48%) |
| Clean / noisy / mixed / prior native edits | 10 / 11 / 15 / 6 | 12 / 9 / 23 / 21 | 12 / 11 / 13 / 9 |
| Nominated terms retained / 55 | 39 | 33 | 39 |
| All nominated terms present / 23 | 15 | 11 | 15 |
| Monolingual output language correct / 19 | 19 | 18 | 19 |
| Four switches, last language correct / mixed detected | 3 / 1 | 2 / 0 | 3 / 1 |
| Nonspeech returned text / 4 | 0 | 0 | 0 |

Language refers to the resolved automatic review label, including supported retries. Tiny abstained once. The reviewed end language is insufficient evidence that both clauses survived. Critical hits check designated negations, names, quantities and key terms after case and accent normalization. Some digits count as equivalents in that separate metric. A hit does not establish the correct relation, order or meaning. Terms were chosen by the evaluator and only applied in scoring. All critiques should be read alongside the actual transcripts. Literal WER keeps digits distinct, charges deletions for abstentions and excludes silence.

Small heard “No debes el monitor Rafael” for the noisy ticket prohibition. A negation and the name survived while the action and object failed. “La última vez. I bought two books.” became “La ultima res. I bought 2 bucks.” The ending language and count are correct, but the statement changes materially. No model recovered all words on any of the four code switches.

## Independent native speech

Six new Spanish utterances from the Venezuelan male read subset had distinct source IDs. The held-out material was chosen for prohibitions, names of places, time, dates and quantity. Each clean clip has an identical twin with deterministic Gaussian noise added at 15 dB global RMS signal-to-noise ratio. The 12 rows represent six independent source recordings. This modest sample does not establish spontaneous, rapid or far-field speech performance. The earlier seven female clips are separate reused controls.

[New Base rows](male-base.jsonl) · [New Small rows](male-small.jsonl) · [Term audit](native-critical.jsonl) · [Summary](native-summary.json)

| Metric | Base | Small |
|---|---:|---:|
| Word errors, six clean clips | 6/50 | 4/50 |
| Word errors, six 15 dB variants | 6/50 | 3/50 |
| Exact words, twelve clips | 6/12 | 6/12 |
| Terms retained, clean plus noisy | 34/34 | 34/34 |
| Spanish review label | 12/12 | 12/12 |
| Median / p95 / maximum seconds | 1.721 / 1.987 / 1.987 | 5.732 / 7.053 / 7.053 |
| Process peak, KiB | 385,592 | 689,276 |

Small made fewer literal word edits on these male read controls across both acoustic conditions. This did not translate into more fully correct turns or a critical-term advantage. Both preserved the negations and the Monday, date and month of the badminton sentence. Small recovered the sport while Base produced “Batminton” and “Batonton.” Both failed the noisy reservation verb while preserving the quantities. The mixed-language failures, larger peak and slower response outweigh the modest lexical improvement on this subset. Keep the per-turn human review even when language detection appears confident.

## Reproduction

Use the [shared setup](README.md#reproduction-and-scope) and the [new comparison runner](compare-small.py.txt). Copy the two speech modules mia_voice.py and mia_desktop_session.py from 0f6405277c88cbae8b2c44554231f6661e168dd6 into a private frozen directory inside TMPDIR. The runner imports these ahead of other sources and verifies the recognition module. The same backend wrapper receives each actual model through explicit test injection.

[Isolated model acquisition](getsmall.py.txt) takes [local metadata](small.json) in TMPDIR and verifies the exact MIT [Systran multilingual Small revision](https://huggingface.co/Systran/faster-whisper-small/tree/536b0662742c02347bc0e980a01041f333bce120). The 483,546,902-byte weight file has SHA-256 `3e305921506d8872816023e4c273e75d2419fb89b24da97b4fe7bce14170d671`. It is used only for this experiment. Run [native recording preparation](native.py.txt) with the repository root as the working directory. After acquisition, use the offline runner with each of `small`, `male-base`, `male-small`. Run [critical scoring](critical.py.txt) from the repository root with the script and recorded JSONL files together. Existing Base/Tiny traces remain intact. Every failure is retained.

Venezuelan Spanish source material from [OpenSLR SLR75](https://www.openslr.org/75/) © Google Inc., 2018–2019. Guevara-Rukoz et al., [Crowdsourcing Latin American Spanish for Low-Resource Text-to-Speech](https://aclanthology.org/2020.lrec-1.801/), LREC 2020. Excerpts and derived dataset portions remain under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). Audio was resampled to 16 kHz, with noise added to the paired variants. Transcript excerpts and source IDs are retained. No human audio or model weights are redistributed.
