# Bilingual microphone review in 0.9.8

Fresh profiles use Auto. The 0.9.6 native setup could have saved English as a preference, indistinguishable from a deliberate choice. Check microphone language on each older profile and select Auto to hear both languages. A manual override applies to subsequent recordings. The speech model transcribes locally, independently of the response voice. Review the entire draft before sending, especially numbers, names, negations and language changes.

**Observed fault.** On six constructed recordings, the original decoder selected one language with scores between 0.56 and 0.95 and lost an entire second clause. The old pause check required a score below 0.5 and a recording under five seconds. The candidate can check one dominant pause in a capture up to ten seconds long when English and Spanish compete for the same recording. The existing split path still requires two independently recognized, supported, different languages. Otherwise it falls back to the original stream. No extra Qwen invocation or retained recording. Three of six recovered both clauses. On the others the detector was strongly monolingual or several pauses were ambiguous.

One English reader asked “What was that?” A Venezuelan reader then asked “¿Cuánto tiempo hago de aquí a Santiago de Chile en tren?” The original draft stopped at “What was that?” The new draft includes both questions verbatim. Two readers with inserted silence do not establish real-world accuracy for spontaneous code switching. On one natural Bangor Miami recording both versions heard “There's lavender because it's lavender” instead of “there's lavender que eso es lavanda”. Keep editable review. A separate preliminary run with a bilingual Whisper prompt and fixed temperature increased errors on these ten excerpts from 52 to 55. Forcing Spanish on four ambiguous excerpts produced 31 instead of 22 errors. Neither change shipped.

## Measurements

Two-vCPU shared Linux observations. Other development jobs ran during the second arm, with severe host contention. Raw timing differences cannot be attributed to the code. Three paired probes that recovered the second clause took 4.76–5.53 seconds against 1.25–1.70 seconds for incomplete original drafts. The extra work for those three attempts was two local language checks and two lazy clause decodes instead of one full-window decode. Every single-language recording used a single detector and decoder.

| Human recordings | Exact 097 → 098 | Word errors 097 → 098 | Median seconds to draft or rejection 097 → 098 |
|---|---|---|---|
| English | 5/6 → 5/6 | 1 → 1 of 41 | 1.199 → 3.808 |
| Venezuelan Spanish | 6/9 → 6/9 | 6 → 6 of 73 | 1.417 → 4.132 |
| Natural Miami bilingual excerpts | 0/10 → 0/10 | 52 → 52 of 86 | 1.928 → 5.689 |
| Constructed pairs from the same English and Spanish recordings | 0/6 → 3/6 | 45 → 23 of 78 | 1.337 → 4.941 |

All 15 monolingual clips were labeled correctly in both arms. Both rejected one Miami excerpt. The same single-pass recording of “que tú has entrado en el team de voleibol muchacha” took 27.62 seconds in the second arm. Do not use these timing observations to predict handheld speed. Include rapid code switches, longer pauses and ambient noise in owner checks.

## Method and reproduction

Python 3.12.14 on shared Linux, two vCPUs, faster-whisper 1.2.1, CTranslate2 4.9.4, NumPy 2.3.5, ONNX Runtime 1.32.0, multilingual base int8 (two threads), FFmpeg 7.1.5. The model was already on disk. The harness replaces capture with fixed PCM and calls DesktopSession.listen using temporary native profiles in Auto. No microphone, Qwen, TTS, playback or physical device was tested here. Review drafts were discarded without confirmation. The raw logs include detector scores, timings from capture return to draft or rejection, and unmodified source labels. Run `python -B qa/voice098/replay.py` to compare paired IDs, waveforms, and results. Scoring removes corpus annotation suffixes such as `a_letter` before counting errors. The raw field `errors` uses the original unstripped label. Punctuation, accents and case are ignored. Rejected clips count as missing all words.

For offline replay pass `--replay APP AUDIO MODEL` and redirect stdout to a JSONL file. Use the published 0.9.7 projection 706f065242d0b6b0df25dc893f1983d2511f331a and candidate ASR code 219c2de3c7eaa4e51066f597466e62cc941fedef in separate processes. MODEL is the local Systran/faster-whisper-base snapshot ebe41f70d5b6dfa9166e2c581c45c9c0cfc57b66. Set HF_HUB_OFFLINE=1 and OMP_NUM_THREADS and OPENBLAS_NUM_THREADS to 1. The replay checks PCM and model hashes. Use `replay.py old.jsonl new.jsonl` to rescore fresh runs.

AUDIO must contain these original files, with IDs listed in 097.jsonl. No recording is distributed.

* [OpenSLR 75](https://www.openslr.org/75/), Google Inc., 2018–2019, Guevara-Rukoz et al. (2020). Nine female Venezuelan WAVs, references from line_index_female.tsv. [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).
* [OpenSLR 12](https://www.openslr.org/12/), Panayotov et al. (2015), six English LibriSpeech test-clean FLACs. [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Paired controls concatenate the source recordings in ID order with 700 ms silence after 16 kHz mono conversion, retaining each recording's natural silences. Paired derivatives remain CC BY-SA 4.0.
* [Bangor Miami corpus](https://www.bangortalk.org.uk/), Deuchar et al. (2014), Building bilingual corpora. Use the MP3 bytes of herring17, maria20, sastre8, zeledon4 and zeledon14 from the [mixed split](https://huggingface.co/datasets/BrunoHays/Bangor-Miami-Spanish-English-Corpus/tree/84aea8c6b97addf31a62906eef292bbebfc0a73c/mixed). The reference excerpts were selected from the [CHAT transcripts](https://www.bangortalk.org.uk/downloads/miami_chats.tar.gz), with alignment and language tags removed. Start milliseconds are given in the IDs, ends in replay.py. Timings allow adjacent speech. Excerpt data and derived drafts remain [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/).

Application module SHA-256 identities, in order mia_voice.py and mia_desktop_session.py

```
097 84f3c1f49d1fbae59146d175ab6b8cebeaa7a83532e305b89e33099aeb9263a1 5fe2557af3d28860f6c10bd2aae74a73b09f4e292f8699370552d29eb65a5602
098 be9aa0a241aa12d5ef3acb6b7ca175240848405ffd063b1af5a79dfd2ad86b58 fb3a452bf38cb199853fafbc694856d8380303c547fcd485a705d94b5d043f07
```
