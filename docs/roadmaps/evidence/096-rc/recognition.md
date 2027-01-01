# Paired desktop recognition probe

A Linux CPU run compared the desktop recognizer’s beam width of five against an isolated width-one diagnostic using [the desktop review code](../../../../mia_desktop_session.py) from [b701fa1](https://github.com/BitsTested/Mia/commit/b701fa16a12e1062df76d41a1425dc78162798f5). The [probe](../../../../qa/rc096/recognition.py) records each [draft, failure and timing](recognition.jsonl). These are newly constructed synthetic development examples.

## Procedure

- One verified multilingual Whisper Base snapshot loaded locally in 1.067 seconds with int8 CPU inference and one thread. The host was an EPYC 9V74 Linux VM with an 8 GiB memory limit and a two-CPU quota. The first record gives package versions, revision and SHA-256 digests. No audio or transcript went to a network service.
- eSpeak generated mono float32 PCM at 16 kHz using en-us and es-419 at 155 words per minute. Each language included a clean greeting, the same signal with 200 ms removed at the beginning, a greeting with a hesitation, a name, a negation, two quantities, a question with Gaussian noise at 8 dB signal-to-noise ratio, and a code switch with 600 ms of inserted silence. Two controls supplied two seconds each of silence and zero-mean white noise with standard deviation 0.015. The noise generator used NumPy seed 1731.
- Both arms received each byte-identical PCM array, with the first arm alternating by clip. Separate disposable profiles shared one loaded model. The first baseline clip includes first-use overhead. Automatic language detection, desktop onset processing, voice activity detection with 400 ms padding and 500 ms minimum silence, word timestamps, multilingual decoding and the usual forced-language retry policy stayed enabled. Previous-text conditioning was off. The initial temperature schedule ran from 0 to 1 in 0.2 increments if needed. Forced retries used temperature zero. The diagnostic changed only the beam width.
- Time starts just before the injected capture and ends on review readiness or rejection. The test checked for a pending draft on successful recognition, discarded it, and verified no repair or answer invocation and no conversation entries. No transcript was confirmed or acted on. Word errors compare the proposed review text to the full intended phrase, including clipped words. Scoring ignores punctuation, case and accent marks. Digits and written-out numbers count as different words. An unavailable draft incurs one deletion per reference word. Nonspeech controls are separate.

## Results

| Desktop setting | Exact drafts | Word errors | Median seconds | Maximum seconds | Total seconds | Under 2 seconds |
|---|---:|---:|---:|---:|---:|---:|
| Default width 5 | 2/16 | 47/101 (46.5%) | 2.063 | 5.890 | 38.795 | 6/16 |
| Diagnostic width 1 | 2/16 | 53/101 (52.5%) | 1.947 | 6.796 | 44.470 | 11/16 |

Each arm produced 16 drafts, performed two forced-language retries and correctly withheld drafts for silence and white noise. Neither arm sent a draft for repair or generation. Both exact drafts were English, the greeting with hesitation and the negative instruction.

- Both arms heard “Good evening” as “God Evening”. After clipping, the default draft began “Steven” and the diagnostic draft began “Even”. Neither recovered the Spanish greeting.
- The default preserved Marisol but changed “ask” to “mask”. The diagnostic produced “Mary’s ult”. Neither preserved Nicolás. Both kept the English and Spanish negations, but “No guardes” became “No duértes” in both drafts.
- Both preserved 13 and 30 as digits, adding two formatting substitutions each. Neither Spanish draft preserved 14 or 40. Both noisy questions were corrupted.
- All four mixed-language drafts were labeled English without detecting a switch. Both arms rendered “Luego espera” as “Let us air out”. The reverse switch lost the first Spanish clause.

Keep the current decoder and explicit confirmation. The smaller beam had a lower median, higher overall recognition time and more transcription errors on these clips. A single pass per clip with shared model state and fallback sampling cannot establish a reliable speed change. The deliberately difficult synthetic clips do not estimate real microphone accuracy, regional accent coverage, operator correction time or device performance. This experiment made no production changes.

## Reproduction

Use the dependency versions in the first record and the [pinned local Whisper cache](../../../cognition/phase2/speech.md). Set a disposable temporary directory and a new output path.

```sh
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 HF_HUB_OFFLINE=1 \
  python qa/rc096/recognition.py "$WHISPER_CACHE" "$RESULTS/recognition.jsonl"
```
