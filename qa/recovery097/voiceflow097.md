# Two confirmed voice turns on 0.9.7 development

This check uses a human read recording from Venezuela followed by an English eSpeak control in one fresh owner profile. Input PCM hashes must match [the automatic recognition experiment](audio097.md). The Spanish recording and its transcribed and derived material come from Google Inc., [OpenSLR 75](https://www.openslr.org/75/), under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). This probe resamples the recording and measures both the automatic draft and an explicitly simulated review.

Use the [recognition](audio097.md) and [voice](tts097.md) setup steps first. Set `$development` to the unpacked application directory next to its builder's package-report.json. Use the same local server and weights as [desktop QA](README.md), the isolated Dora home and the prepared reference files. Run on Linux with no existing inference runner.

```sh
export TMPDIR="$work" PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
python -B qa/recovery097/voiceflow097.py "$development" "$server" "$weights" \
  "$scratch/home" "$work" "$cache" > "$work/voiceflow097.jsonl"
```

The script calls DesktopSession.listen on the fixed PCM, verifies a pending editable draft, submits the reference through DesktopSession.confirm, and uses DesktopSession.say with the actual returned answer. The transcript may differ from the confirmed input. Any edit is recorded. The harness does not auto-correct production speech. The final playback sink checks WAV hashes and samples durations silently. All other stages use the local speech, language and synthesis engines. Timing begins at software capture return, excluding recognizer setup and microphone input. Confirmation is immediate, with no human review delay. The first question includes a cold Qwen and Dora startup. No physical speaker, GUI rendering or network delivery is measured.

## Recorded result

[Raw stage records](voiceflow097.jsonl) identify source `d05aa15d4cbf3f4807903f4dc90f202e589e6df0` and projection `706f065242d0b6b0df25dc893f1983d2511f331a`. The two turns used one llama.cpp process and one verified regional Dora worker on the hosted Linux system described in [desktop QA](README.md). Each made one completion request with zero transcript repairs and no ASR retries. The renderer received Spanish then English, and each output matched the bytes handed to the silent sink.

| Turn | ASR, s | Qwen internal first text, s | Confirmation to full text, s | Voice preparation, s | Confirmation to first WAV, s | Capture return to first WAV, s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Spanish, cold | 1.418 | 9.740 | 16.739 | 4.388 | 21.127 | 22.546 |
| English, warm | 1.249 | 2.333 | 7.692 | 2.322 | 10.013 | 11.263 |

The first recognizer load took another 0.750 seconds before capture. Internal first text is a model transport metric, included in full text. Voice preparation includes readiness checks, synthesis, cue preparation and the silent handoff. Playback times in the raw voice metrics measure only the substituted sink. The actual speaker onset field is null.

* The real Spanish draft “¿Quieres que te sirve un café?” marked “sirve” uncertain. Simulated review corrected it to “¿Quieres que te sirva un café?” The model replied “Sí, me encantaría. ¿Tienes café en casa?” This demonstrates language continuity after an edit. It also illustrates a limitation of the character's conversational style, as the answer implies MIA could accept a drink.
* The synthetic greeting “Hi, how are you doing?” was confirmed unchanged. The answer was “I'm doing well, thanks for asking! How about you?”

These examples exercise language switching and editable review. Their cold and warm states differ, so they cannot establish a difference between languages or versions.
