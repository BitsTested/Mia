# Recognition in fresh native profiles

In the published 0.9.6 desktop, a new native profile writes `en` as its recognition preference. Whisper then receives an explicit English decode even for a Spanish recording. The task is already transcription. The synthesis voice never selects the decoder language. The tested 0.9.7 session leaves new profiles on automatic per-recording detection. Existing saved choices are preserved because 0.9.6 did not distinguish a user choice of English from its automatic initialization.

**Existing installations** can choose **Settings → first drop-down beside the microphone → auto** on each affected profile. Choose **es** to force Spanish when needed for short utterances. Review the draft before sending.

## Method

Each run opens a fresh temporary owner profile through the real `DesktopSession.listen` with review-first enabled. A model stub exposes the native-runtime flag and has no answer or repair methods. A fixed PCM source replaces microphone capture. Real CPU int8 multilingual Whisper base produces every draft offline. The harness rejects socket connections and discards each transcript without sending it. The three arms use the published application projection `5855e912cf433bed1b17484b923ec40930bd2cbe` with its defaults, the speech code of `b84fd7896b0a38d0964b274da443ee56d5347430` with its defaults, then the same published application with Auto explicitly selected. Exact module and waveform hashes are recorded in [the evidence](audio-results/).

The 12 Spanish recordings and six English controls are volunteer read speech. We alternated Spanish and English inputs in a fixed sequence. They do not reproduce the Director's voice, spontaneous conversation, microphone noise or mixed speech within one recording. Four eSpeak NG controls are scored separately. The harness measures capture return through editable draft on a two-vCPU Linux container, with the recognizer already loaded. One pass per configuration gives indicative times. Recognition excludes physical capture, user confirmation, Qwen inference, synthesis and playback.

Word error rate is summed token edit distance divided by reference word count. It can exceed 100% because insertions count. Exact means zero edits after ignoring accents, case and punctuation. Digits and words remain distinct. A language label is a decoder output or forced setting, not independent proof of recognition. Every recording and failed utterance contributes to the result.

## Results

| Fresh native desktop profile | Human read speech | Expected label | Exact | Word errors | Median to draft | Max |
|---|---|---:|---:|---:|---:|---:|
| 0.9.6 default en | Spanish | 0/12 | 0/12 | 97/91 (106.59%) | 1.484 s | 2.806 s |
| 0.9.7 default auto | Spanish | 12/12 | 3/12 | 12/91 (13.19%) | 1.956 s | 3.825 s |
| 0.9.6 explicit auto | Spanish | 12/12 | 3/12 | 12/91 (13.19%) | 1.796 s | 4.588 s |
| 0.9.6 default en | English | 6/6 | 5/6 | 1/41 (2.44%) | 1.486 s | 1.998 s |
| 0.9.7 default auto | English | 6/6 | 5/6 | 1/41 (2.44%) | 1.727 s | 2.473 s |
| 0.9.6 explicit auto | English | 6/6 | 5/6 | 1/41 (2.44%) | 2.159 s | 2.747 s |

Manually selecting Auto on 0.9.6 produced identical drafts and labels to 0.9.7 on all 22 recordings. These results isolate a configuration problem, with a median cost of roughly 0.47 seconds on Spanish and 0.24 seconds on English in this run. Manual Auto timings also varied. No changes to Whisper weights were needed. All 66 drafts required confirmation. None invoked a retry or a language model.

A Venezuelan speaker asking “¿Me puedes mandar unas imágenes de tu gato?” yielded “You can send me some images of your cat.” with forced English and “Me puedes mandar unas imágenes de tu gato.” in Auto. Mistakes remain. “¿Me puedes explicar el libro?” became “Me puedes aplicar el libro.” All three runs substituted “Poiser” for “Poyser.” In separate synthetic controls “Hi, how are you doing?” passed, but “¿Qué hora es?” became “Okay, okay.” in every arm. Selecting Auto addresses one demonstrated failure mode. We cannot determine the Director's actual profile setting or diagnose every reported misrecognition from examples without the corresponding recording and settings.

## Data and reproduction

* [OpenSLR 75](https://www.openslr.org/75/), [Venezuelan volunteer recording description](https://www.openslr.org/resources/75/about.html), Google Inc., 2018–2019. Guevara-Rukoz et al., [Crowdsourcing Latin American Spanish for Low-Resource Text-to-Speech](https://aclanthology.org/2020.lrec-1.801/), LREC 2020. The Spanish transcript excerpts and derived data remain [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). Selected six female and six male WAVs and associated references by ID before decoding.
* [OpenSLR 12 LibriSpeech](https://www.openslr.org/12/), Panayotov, Chen, Povey and Khudanpur, ICASSP 2015. English reference excerpts from six test-clean readers and derived data are [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
* Changes include excerpt selection, decoding and resampling to mono 16 kHz float PCM with FFmpeg 7.1.5, and producing recognition drafts and metrics. No source audio, user recordings, personal data or model binaries are distributed. eSpeak NG controls used espeakng-loader 0.2.4 at 160 words per minute.

Use a temporary folder indicated by `$work` and Python 3.12 with the library versions in each results header, SciPy and FFmpeg on PATH. Set `$stock` to the unpacked 0.9.6 application folder, `$candidate` to the development tree and `$cache` to the directory containing the cached Systran/faster-whisper-base Hugging Face snapshot `ebe41f70d5b6dfa9166e2c581c45c9c0cfc57b66`. The harness checks its model hash. Network is needed only for acquisition. From the checkout root run

```sh
curl -fsSL https://openslr.elda.org/resources/12/test-clean.tar.gz -o "$work/eng.tar.gz"
echo "39fde525e59672dc6d1551919b1478f724438a95aa55f874b576be21967e6c23  $work/eng.tar.gz" | sha256sum -c -
testscript=qa/recovery097/audio097.py
python "$testscript" "$work" --fetch
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 HF_HUB_OFFLINE=1 TMPDIR="$work"
python "$testscript" "$work" --app "$stock" --whisper "$cache" --output "$work/stock.jsonl"
python "$testscript" "$work" --app "$candidate" --whisper "$cache" --output "$work/candidate.jsonl"
python "$testscript" "$work" --app "$stock" --whisper "$cache" --mode auto --output "$work/auto.jsonl"
python "$testscript" "$work" --summarize
```

To verify and summarize existing evidence without downloading the corpora, run `python qa/recovery097/audio097.py qa/recovery097/audio-results --summarize`.
