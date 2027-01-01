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

## 0.8.1-dev regional pronunciation trial

Use **Speaking voice → Preview regional pronunciation** to audition Dora or Claude in English, Spanish or Spanglish. The previews use the identified speaker and keep the chat, profile settings and replay clip intact. **Use regional pronunciation in replies (trial)** saves an opt-in setting for the active profile. In this mode Claude uses Piper for English and Spanish. The established routes remain the defaults, including the separate approved Claude English greeting preview. The featured Spanglish clip uses fixed, annotated language boundaries. Ordinary replies still use the conversation language.

Dora's English baseline already uses eSpeak NG `en-us`. A side-by-side `en-gb` phoneme probe yielded different word-final R pronunciations. Both original English routes use the same Kokoro speaker vector, so two voice names can lead to the same voice quality. Dora's Spanish trial changes `es` to `es-419`, giving an S sound in *gracias*, *Cecilia* and *empezar*. Both English trials start from US English pronunciation. They project selected consonants and R-colored vowels into forms common among Spanish speakers. The speaker models still determine vocal tone and intonation. This recipe requires native Venezuelan listening before it can be described as Caracas speech.

Claude's English and mixed trial reuse the configuration from the approved greeting. Controlled sentence gaps, boundary fades and reduced Piper noise avoid blank chunks and sharp joins. The Spanish trial uses the model's normal rate with intermediate noise settings. Dora maintains her original Kokoro vector and speaking speed. Both trials are CPU-only and use the existing model assets. Native playback can use Windows audio or, on Linux, an installed `pw-play` or `aplay`. Synthesis and playback stay in memory, with no saved chat audio.

The Piper catalog lists voices for Argentina, Mexico and Spain. Its Argentine female option has a different vocal identity and regional pronunciation. The pinned eSpeak backend rejects `es-ve`. The current work therefore preserves the Dora and Claude models and measures the pronunciation trial. A validated Venezuelan bilingual model or voice dataset with documented consent remains a separate requirement for dialect-specific timbre and prosody.

The evaluator accepts repeated `--configuration` options. Use `dora-original`, `claude-original`, `dora-regional-trial` and `claude-regional-trial` for the current side-by-side comparison. The Windows real synthesis job exercises all six new voice/language combinations through the retained worker as well as the four installed voice checks. Physical speaker tests remain separate.

The Claude Spanglish audition uses an explicit primary stress and preserves the English R in “I'm ready.” Whisper Small recovered the complete sentence in three of three trial renders with this pronunciation, compared with two of three for the original short-switch projection and one of three for a stronger R. This change applies to the fixed audition. The approved English greeting and the ordinary English trial use their established phoneme projection.

## 0.8.2-dev default accent profiles

Select **Dora** or **Claude** under **Speaking voice**. The Venezuelan-influenced profiles now apply to everyday English and Spanish replies for new and existing profiles. Claude’s English uses the Claude Piper model. Dora’s English uses the Dora Kokoro model. An older saved trial setting does not prevent adoption of this default. If you turn off **Use Venezuelan-influenced pronunciation** in this build, that choice is saved for the active profile. **Preview Venezuelan-influenced voices** provides the side-by-side auditions. **Preview legacy voices** includes the fixed original Claude greeting.


Dora keeps the Kokoro `ef_dora` speaker, uses Latin American Spanish pronunciation, and uses tapped R, more open vowels and a slightly brisker pace in the trial. Claude keeps the Mexican Spanish Piper speaker, keeps the English R at word onsets, and projects other selected R and dental sounds. The trial varies sentence pacing and uses less acoustic noise in English. The approved fixed Claude greeting retains its original recipe. The models still supply each voice's learned timbre and prosody. The installed eSpeak backend does not provide `es-ve`. These trials target Venezuelan-influenced speech and require a Venezuelan listener to judge authenticity. The bundled Spanglish comparison uses annotated switches.

The offline renders used Kokoro ONNX 0.6.1, Piper 1.3.0, ONNX Runtime 1.32.0 and the unchanged verified asset hashes. On the shared Linux CPU proxy, the English-conversation render took a warm median of approximately 4.72 s for Dora and 0.89 s for Claude across two warm syntheses each. Those measurements end at WAV creation. A physical device is required to assess speaker output, audible artifacts and playback latency.

| Comparison | Order |
| --- | --- |
| [English WAV](voice-evidence/0.8.2/english-comparison.wav) | Shared standard English route, Dora trial, Claude trial |
| [Spanish WAV](voice-evidence/0.8.2/spanish-comparison.wav) | Dora trial, Claude trial |
| [Spanglish WAV](voice-evidence/0.8.2/spanglish-comparison.wav) | Dora trial, Claude trial |
| [Microphone cues WAV](voice-evidence/0.8.2/microphone-cues.wav) | Start tone, Done boop |

The Done cue plays after the input stream stops and closes. It plays once for a manual Done action, including when the captured audio later fails recognition. The start and Done cues use the local audio output. Playback failure remains nonblocking.

### Intelligibility and approval

Whisper Small recovered the complete English greeting and explanation from both trials, ignoring punctuation. It recovered all three monolingual Spanish scripts from both. Claude's fixed Spanglish audition recovered the complete line. Dora's clip kept the English and Spanish switch but the recognizer heard “Y pa'” for “Epa.”

Both held-out English renders preserved “do not” and “14 messages.” Dora's passed the full sample. Claude's was transcribed with the wrong ending on “Gabriela.” Across repeated Claude renders, “before Friday” was sometimes transcribed as “for Friday.” An exploratory fuller vowel substitution did not improve the two held-out directives, so the packaged Claude profile keeps the more conservative rules. These clips are for listening and feedback. The names and deadline pronunciation still need review on the development default.

[Speech recognition transcripts](voice-evidence/0.8.2/transcription-checks.jsonl) · [Claude alternate vowel probe](voice-evidence/0.8.2/claude-pronunciation-probe.jsonl) · [Synthesis report](voice-evidence/0.8.2/synthesis-report.json)

The local regression ran 279 Python tests with one Windows-specific test skipped on Linux. The native Tk desktop smoke verified that both accent selections persist through the worker, and the microphone stream test verified that the boop follows stream closure. Audible sign-off on the Ally and native Venezuelan review remain outstanding.

The default-routing check reopened a profile with the older trial setting saved as off, then sent ordinary English and Spanish replies through both named voices. All four renders completed with their own verified model assets. The probe captured the WAVs at the playback boundary. It did not measure audible output on an Ally.
