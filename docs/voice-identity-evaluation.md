# MIA voice identity evaluation

The installed 0.7.2-dev build (2abf2ea) and the December 3 checkpoint use the same voice assets and routing. Claude English selects Dora's Kokoro `ef_dora` speaker and US English phonemizer. Dora Spanish uses eSpeak NG `es`, which generates a Spain Spanish pronunciation for words such as *gracias*, *Cecilia* and *empezar*. Claude Spanish uses a single-speaker Piper Mexican Spanish model with the Latin American `es-419` phonemizer. Play the exact-engine auditions to hear both Spanish voices and the shared English route.

## Offline synthetic audition

From an environment containing the project's pinned `kokoro-onnx` and `piper-tts` packages, with the four verified voice assets already present, run:

```shell
python evaluate_voice_identity.py voice-review --runs 2
```

Use `--models` for a separate cache of the same files. The evaluator verifies each asset's size and SHA-256, forbids Python network connections during synthesis, and writes conventional 16-bit, mono WAV files and a JSON report to a new directory. It uses fixed synthetic English, Spanish and Spanglish phrases and verifies the resulting audio generates mouth cues. Reported timing ends when WAV creation completes. Playback and power measurements require the physical devices.

The four configurations use the same phrases:

- **Original Dora.** Current Kokoro speaker, pace and phonemization.
- **Original Claude.** Current Piper Spanish and mixed-language path, and the app's Dora fallback for English.
- **Dora regional preview.** Same speaker and pace, with Latin American phonemes for Spanish and US English phonemes for English. The change from `θ` to `s` moves pronunciation toward Latin American usage. Venezuelan accent authenticity and Venezuelan-accented English remain listening and model development goals.
- **Claude phoneme preview.** Same Mexican Spanish Piper speaker using phonemes from the indicated language in each manually annotated phrase segment and a length scale of 1.08. Rejects characters missing from the model's phoneme ID map. English pronunciation still needs listening validation. Listen for uncanniness, omitted or unintelligible consonants, and disrupted timing.

Listen for natural stress and rhythm, intelligibility, whether switch points still sound like the same speaker, and how readily the two voices are distinguished. Use the same headphones or speakers throughout. Native Venezuelan listening and audible base Ally and Steam Deck validation are still needed. The comparisons annotate known language boundaries. Arbitrary code-switch segmentation and production streaming playback require separate testing.

## Asset and engine provenance

- The Kokoro weights are listed as Apache-2.0. The upstream voice card lists `ef_dora` as its sole Spanish female voice, with no Venezuelan dialect or training-data provenance specific to that voice. The pinned ONNX export and voice bank are reused with the application's existing SHA-256 manifest. The Kokoro ONNX wrapper is MIT-licensed. [Kokoro model card](https://huggingface.co/hexgrad/Kokoro-82M) · [Voice card](https://huggingface.co/hexgrad/Kokoro-82M/blob/main/VOICES.md) · [ONNX wrapper](https://github.com/thewh1teagle/kokoro-onnx)
- The Piper Claude voice card identifies Mexico, one speaker, a sample rate of 22,050 Hz and an Apache-2.0 dataset. Piper 1.3.0 includes GPL-licensed components, so the runtime and the voice assets need separate redistribution review. The pinned upstream voice catalog has no Venezuelan locale. [Pinned Claude card](https://huggingface.co/rhasspy/piper-voices/blob/0c9c5d340496a47205a799eb046aab69334a88e9/es/es_MX/claude/high/MODEL_CARD) · [Piper runtime](https://github.com/OHF-Voice/piper1-gpl)
- The eSpeak NG Latin American phonemizer supplies shared regional pronunciation rules. A Caracas voice requires separate model evidence. The phonemizer and voice model have independent release obligations. The audition bundle contains generated WAVs and evaluation reports. [eSpeak NG language files](https://github.com/espeak-ng/espeak-ng/tree/master/espeak-ng-data/lang/roa)
