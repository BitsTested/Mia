# Neural voice recognition loopback

This [offline probe](../../../../qa/rc096/loopback.py) measures how well MIA’s speech recognizer transcribes the app’s own synthesized voices. The [individual records](loopback.jsonl) include the exact input text, proposed drafts, failures, timing, and file digests. Results are separate from the [eSpeak probe](recognition.md). The phrases and acoustic conditions differ, so differences in scores do not establish a voice improvement.

## Procedure

Dora rendered five new English phrases. Dora and Claude each rendered an identical set of five new Spanish phrases. The app’s regional option was enabled, with unchanged phoneme mappings and engine speeds. Each single-threaded CPU engine used the voice files verified against [the application manifest](../../../../mia_neural_voice.py). Voice loading, rendering and resampling were timed separately from recognition.

In memory, each mono 16-bit WAV was converted to float32 and resampled to 16 kHz by SciPy polyphase filtering. Unmodified PCM entered [desktop review](../../../../mia_desktop_session.py) at the recording boundary. The ordinary recognizer ran automatic language selection with Whisper Base int8, one CPU thread, beam width five and normal fallback. The probe discarded every draft after checking that no language-model repair, answer call or conversation entry occurred. The test used a disposable profile on Linux with a two-CPU quota and 8 GiB memory limit.

Word errors are edit distance after ignoring punctuation, letter case and accents. The other score checks predefined meaning-bearing phrases in order, including speaker and recipient names, negative actions, object descriptions, and numbers with the objects counted. Each route has eight checks across five sentences. Written and numeric forms of the same count both pass the corresponding field check. Exact phrase matching can reject a harmless rewording and overlook a meaning change outside a checked phrase. The field score only covers the declared targets.

## Findings

All 15 inputs reached review in the expected language. Four matched the full normalized wording. The 93 reference words incurred 24 word errors. Dora produced 24 kHz audio and Claude produced 22.05 kHz audio before resampling.

| Voice and language | Exact wording | Word errors | Matched fields | Key meaning retained | Median synthesis, s | Median review, s |
|---|---:|---:|---:|---:|---:|---:|
| Dora English | 3/5 | 4/31 | 7/8 | 3/5 | 2.521 | 2.312 |
| Dora Spanish | 1/5 | 8/31 | 4/8 | 2/5 | 3.113 | 2.124 |
| Claude Spanish | 0/5 | 12/31 | 1/8 | 1/5 | 0.388 | 2.102 |

The meaning column is a separate post-run software review of the complete draft. It requires identifiable names and roles, actions, negations, objects and counts as applicable, without contradictory additions. It accepts formal Spanish address and digit equivalents and ignores capitalization and punctuation. It is a single judgment per draft without human adjudication. The automatic field scores are preserved as measured.

| Content | Dora English | Dora Spanish | Claude Spanish |
|---|---|---|---|
| Greeting and library opening | Pass | Pass | Fail, “viviroteca” obscures the destination |
| Caller and recipient | Fail, Mateo became “Matejo” | Fail, Gabriela became “Cabriela” | Fail, Gabriela became “Cabridela” |
| Prohibition on erasing a label | Pass | Fail, “borris” corrupts the verb | Pass, “No borre” keeps the prohibition with formal address |
| Two counts and their objects | Fail, “10-16 postcards” introduces a range | Pass, 16 and 60 are intact | Fail, “potales” corrupts the first object |
| Name, prohibition and count | Pass | Fail, “abruno” merges the recipient and “no compres” changes who should refrain | Fail, same recipient and actor errors plus “rentradas” |

The English field check matched “16 postcards and 60 envelopes” inside “10-16 postcards and 60 envelopes”. It missed the added number. The Spanish field check missed a valid formal prohibition. Neither token matching nor the presence of a negative word guarantees a faithful transcript. Preserve explicit review.

This screen cannot separate synthesis errors from recognition errors. One pass on a small fixed set of machine-generated voices provides no human intelligibility, playback, microphone, spontaneous speech, accent or physical device evidence. No production settings changed.

## Reproduction

Use the dependency versions recorded in the first row, the [pinned Whisper cache](../../../cognition/phase2/speech.md), both verified voice asset sets together in one folder, an isolated temporary directory and a new output path.

```sh
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 HF_HUB_OFFLINE=1 \
  python qa/rc096/loopback.py "$WHISPER_CACHE" "$VOICES" "$RESULTS/loopback.jsonl"
```
