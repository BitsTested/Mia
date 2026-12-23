# Phase II · Bilingual recognition, intent and audio preparation

**Experimental.** Keep the current detector, mandatory transcript review and intact voice choices. The lab can recognize a complete check-in despite a clipped opening syllable. The intent signal leaves the authorized text unchanged and supplies no answer. Both “Hi, how are you doing?” and “I, how are you doing?” pass the intent test. “How are you doing with my report?” stays a substantive question. The paused and continuous synthetic greetings were both recognized correctly. This does not reproduce the Director's microphone error acoustically. The exact erroneous transcript was injected separately and passed the text gate.

## One alternative, same 51 inputs

[Transcripts and waveform hashes](speech-asr.jsonl) · [Group statistics](speech-summary.json) · [Paired runner](../../../qa/cognitive/phase2_speech.py) · [Tests](../../../tests/test_phase2_speech.py)

The inherited detector considers a single pause only when clip-level language confidence is low. It can interpret a complete sentence in the wrong language despite a high score. PauseSpeech tests a clear break before whole-clip decoding. Two separate language detections must pass existing checks and disagree on language. Otherwise it decodes the complete clip. No reference word, prior correction or generated replacement reaches the decoder. No draft was dispatched.

Hosted Linux AMD EPYC 9V74 VM, two-vCPU quota, one logical CPU by affinity, one recognition thread. Whisper Base int8 multilingual, pinned by SHA-256, internal VAD and five beams. Alternate arm order within each clip using the same warmed model. Observe DesktopSession.listen through mandatory review with PCM injected after capture. Model load 1.758 s. Peak process RSS 524,492 KiB across both arms. The 39 earlier fixtures retain their exact [input hashes](../../roadmaps/evidence/096-architecture/speech/README.md). Twelve further synthetic fixtures include four same-language pauses, four code switches and four short controls. The last category includes one added-noise recording. Noise-only, silence and hum controls were rejected 4/4 by each path.

| Group | Original edits / words | Pause-first edits / words | Original median ms | Pause-first median ms |
|---|---:|---:|---:|---:|
| Synthetic clean | 10/40 | 10/40 | 1527 | 1631 |
| Synthetic noisy | 11/23 | 11/23 | 1910 | 1620 |
| Previous synthetic switches | 15/28 | 13/28 | 1737 | 3511 |
| SLR75 female read | 6/67 | 6/67 | 1713 | 1594 |
| SLR75 male read | 6/50 | 6/50 | 1964 | 1803 |
| Same male recordings with noise | 6/50 | 6/50 | 1661 | 1819 |
| Fresh same-language pauses | 1/25 | 1/25 | 1784 | 4877 |
| Fresh switches | 14/26 | 14/26 | 3027 | 4063 |
| Fresh short controls | 5/27 | 5/27 | 2009 | 1689 |

**Reject as default.** Among 47 speech clips, literal WER moved from 74/336 (22.0%) to 72/336 (21.4%), strict word matches 21 to 22 and critical term hits 97 to 96 of 121. Median / p95 / maximum rose from 1.777 / 3.997 / 6.483 to 1.809 / 5.205 / 10.719 seconds. Under two seconds fell from 33 to 30. The slowest clip had no qualifying pause and used identical code in both arms. Stochastic decoding and host variation preclude assigning this outlier or the noisy term difference to the split. On the fresh switches both arms scored zero exact. One older “Boy in Camino” recovered as “Voy en camino”, preserving “Do not wait for us.” Both lost José and Fernando from the same correction, and changed “Tengo dos libros” into “Then do not leave us.” Keep human review and test independent bilingual speakers before considering further deployment. Letter-for-digit spellings are distinct in WER. Term matching allows declared numerical alternatives. Fresh term scoring is retrospective and does not establish semantic accuracy.

The SLR75 excerpts use [Google Inc., 2018–2019](https://www.openslr.org/75/) under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). Source IDs and derived transcript portions retain these terms. Earlier speech preparation resampled to mono 16 kHz and added noise in paired controls. No speaker audio or weights redistributed.

## Verified sentence delivery experiment

[Renderer](../../../qa/cognitive/phase2_speech_voice.py) · [Audio readiness, waveform hashes and speed-specific cues](speech-tts.jsonl) · [Scorer](../../../qa/cognitive/phase2_speech_score.py)

A synthetic model fixture supplied fixed prose through the actual lab verification path. There was no microphone, chat inference or playback. Only accepted complete E responses may enter the experimental pull generator. A signal before, during or between buffers suppresses further delivery. The caller must recheck cancellation at the sink. It only attempts one boundary on ordinary prose and leaves recognized protected text intact. It cannot guarantee a sensible sentence break on arbitrary text.

A local verified renderer prepared each identical reply as a whole and as two parts. One resident voice per process, one thread, two replies per voice-language combination, order reversed on the second. Each value below is the median in milliseconds from accepted reply to PCM plus visemes, before rate changes.

| Voice | Whole | First buffer | Both buffers |
|---|---:|---:|---:|
| Dora English | 3530 | 1093 | 3551 |
| Dora Spanish | 4424 | 1455 | 4813 |
| Claude Spanish | 629 | 205 | 661 |

Cold Dora verification and load took 549 and 3804 ms. Claude took 65 and 1669 ms. Process peaks reached 566,160 and 263,696 KiB. At 1×, 1.5× and 2× we checked all 824 recorded PCM cue transitions and idle closure. A first buffer is earlier, yet for all four Dora replies the remaining synthesis alone exceeded first-buffer playback length by 726–1772 ms at 1× and 1386–2580 ms at 2×. This is a timing estimate using actual buffer durations, excluding scheduling, sink and retiming costs. **Do not stream these buffers by default.** Even immediate overlap could leave a perceptible gap. Both Claude samples had spare time at each rate, insufficient to establish seamless playback. No voice swap, new model or verified Venezuelan-accent English. The inherited regional settings remain separate from the recognition language.

## Reproduction and failed setup

Use the [previous isolated dependencies](../SPEECH_AND_EMBODIMENT.md) and a fresh private TMPDIR, one CPU via affinity, repository root on PYTHONPATH, HF_HUB_OFFLINE=1, OMP_NUM_THREADS=1 and OPENBLAS_NUM_THREADS=1. Supply the [earlier prepared PCM bank](../../roadmaps/evidence/096-architecture/speech/recognition-comparison.md) including IDs 0–26 and 100–111. Run the commands from the checkout with variables pointing to disposable directories. Ensure the correct verified voice cache is visible in each isolated process. No new weights are acquired.

```sh
python qa/cognitive/phase2_speech.py "$PCM" > "$RESULTS/speech-asr.jsonl"
python qa/cognitive/phase2_speech_voice.py Dora > "$RESULTS/speech-tts.jsonl"
python qa/cognitive/phase2_speech_voice.py Claude >> "$RESULTS/speech-tts.jsonl"
python qa/cognitive/phase2_speech_score.py "$RESULTS"
```

The initial synthetic fallback test double omitted the parent's setup timing field. The corrected double models the actual interface. Seven new and eight existing speech tests passed. The initial synthesis harness pointed Dora at Claude's isolated cache, then passed an incompatible dictionary in place of Monitor on the Claude path. Both attempts stopped before rendering. The final runner used verified separate caches and the actual Monitor interface. No completed audio trial was discarded or retried.
