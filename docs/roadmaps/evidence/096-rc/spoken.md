# Desktop RC speech probe on Linux

This run used the [desktop backend](../../../../mia_desktop_session.py) and its native CPU adapter, with an isolated empty profile. The [harness](../../../../qa/rc096/spoken.py) records the [responses, source hashes, dependencies and timings](spoken.jsonl). The first record identifies the working tree by file digest. This test covers the code loaded at run start.

The first six synthetic 16 kHz inputs from the [Phase II run](../../../cognition/phase2/spoken.md) were regenerated using eSpeak at 145 words per minute. All six PCM digests matched. Multilingual Whisper Base int8 used one CPU thread. Desktop review ran with automatic language detection and no model repair. The harness checked that no answer inference occurred before simulated confirmation. It supplied the reference text even for incorrect drafts. Word errors compare the review suggestion with the reference after normalizing case, accents and punctuation.

The host was a Linux x64 EPYC 9V74 VM with a two-CPU quota and an 8 GiB memory limit. The verified local model was Qwen3 4B Instruct 2507 Q4_K_M on one owned llama.cpp b13171 server with four CPU threads, 2,048 context and no GPU layers requested. The workload used a single session and did not retry answers. All Python connections were restricted to loopback during the probe.

Time starts at injected capture, with ASR and server startup reported separately. Text completion includes recognition and simulated review. Voice preparation includes the initial in-process engine load or change. The harness calls the desktop synthesis and waveform cue functions directly with the regional voice option enabled and one synthesis thread. It retains hashes and timings only for audio. A prepared waveform does not establish successful playback. Microphone capture, operator response time, first visible text, pronunciation, audible playback, lip sync and physical Ally performance remain unverified.

## Results

| Turn | Voice | Word errors | Review ready, s | Complete text, s | Voice load, s | Synthesis, s | Waveform and cues ready, s |
|---|---|---:|---:|---:|---:|---:|---:|
| 1 | Dora | 0/5 | 2.226 | 8.452 | 1.630 | 4.766 | 14.849 |
| 2 | Dora | 1/10 | 1.879 | 12.810 | 0.000 | 8.474 | 21.285 |
| 3 | Dora | 8/6 | 1.980 | 23.201 | 0.000 | 4.535 | 27.738 |
| 4 | Dora | 0/6 | 1.939 | 13.276 | 0.000 | 3.154 | 16.430 |
| 5 | Dora | 1/11 | 1.652 | 13.143 | 0.000 | 10.581 | 23.726 |
| 6 | Claude | 3/6 | 1.776 | 15.497 | 1.254 | 1.597 | 18.350 |

Each turn produced one model response and a nonempty waveform with mouth cues. Median time to review was 1.909 s, to complete text 13.210 s and to prepared speech 19.818 s. The six drafts contained 13 normalized word errors over 44 reference words. The different generation thread count, response lengths, regional voice option, voice loading and switch to Claude limit comparisons with earlier runs.

Turn 2 changed “dry” to “right”. On turn 3 the recognizer returned the English initialism “K-O-S-N-B-K-S-A” for a Spanish time question. After the simulated correction, MIA incorrectly equated the host clock with time at the user’s home. The next reply acknowledged it did not know where the person lived. These failures remain open for this build.

Turn 5 changed “bent” to “meant”. The answer to the corrected prompt named refraction indirectly but described light traveling from air into water. Light from the submerged straw travels from water into air to reach an observer above the glass. Turn 6 misrecognized “producen”. After correction the answer accurately described a shadow as the region where an object blocks direct light.

## Reproduction

Use Linux Python 3.12, the dependency versions in the first record, a disposable temporary directory, the pinned [native runtime and model inventory](../../../cognition/ARCHITECTURE.md), the Whisper Base snapshot in the [recognition setup](../../../cognition/phase2/speech.md), and both sets of [verified voice files](../../../../mia_neural_voice.py) together in one test directory. The probe checks the supplied files and never installs dependencies. Pass a fresh output path.

```sh
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 HF_HUB_OFFLINE=1 \
  python qa/rc096/spoken.py "$LLAMA_SERVER" "$MODEL_STORE" "$WHISPER_CACHE" "$VOICES" "$RESULTS/spoken.jsonl"
```
