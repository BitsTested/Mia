# Integrated synthetic speech check

The [harness](integrated.py.txt) uses the verified application ZIP at source 4718ab1c5065c06e27998442e9a182062da54db9. It runs the desktop session over the first two fresh PCM fixtures from `docs/roadmaps/evidence/096/speech/extra-fixtures.py.txt` (IDs 36 and 37, eSpeak NG at 140 words per minute). Both are deliberately known-good recognition controls. This check measures the complete path **from PCM available to WAV ready**, including ASR initialization if necessary, review, simulated confirmation, local neural reply, synthesis and visemes. It excludes microphone operation, human delay, audio device output and application startup.

The harness requires an outstanding review and exact agreement between reference text, transcription, proposed text and language. It calls the normal confirmation method only on a match. The production confirmation policy remains intact. The application receives consecutive English and Spanish inputs without injecting a language between turns. The real renderer produces WAVs at 1× using Dora with regional pronunciation enabled. An in-memory sink replaces hardware playback. The playback times in the trace measure the sink call. Actual audible latency and Venezuelan accent quality remain unmeasured.

[Raw trace and asset hashes](endtoend.json) · [Isolated Ollama launch and shutdown](launch.sh.txt)

Hosted Linux ran on AMD EPYC 9V74 with a two-vCPU quota. The local process used its own owned loopback port, a fresh synthetic profile, a preinstalled model and two CPU threads. Whisper base int8 also used two threads. The harness disables Hub downloads and limits Python connections to that loopback port. This is a software exercise with no test of physical Radeon hardware. Memory peaks for the application and child process in the trace do not include the separate Ollama runtime.

For reproduction, set ROOT to private scratch containing the harness as integrated.py and a results directory. Use TMPDIR inside ROOT, isolated HOME with verified Dora packs, MIA_REPO for the existing QA helper, PACKAGE for the verified ZIP, APP for the unpacked projection first on PYTHONPATH, PCM for fixtures, WHISPER_CACHE for the pinned local snapshot and OLLAMA_BINARY and OLLAMA_MODELS for the verified 0.15.6 runtime and model cache. Set HF_HUB_OFFLINE=1, OPENBLAS_NUM_THREADS=1, OMP_NUM_THREADS=2 and OMP_WAIT_POLICY=PASSIVE. Use the evidence launcher only in an isolated Linux test environment.

## Results

The first isolated run at port 19376 hit a real [memory guard](memory-guard.log.txt) twice. Ollama reported 3.0 GiB free on a hosted 8 GiB limit and rejected its required allocation. Both values round to 3.0 GiB. The [failure trace](memory-guard.json) shows accurate transcription and correct confirmation in each language, one unsuccessful generation attempt per turn and localized memory messages without any playback. The generation attempts failed in 350 and 359 ms. These are failures and must be excluded from successful response speed estimates.

For a separate full-path run the harness operator evicted clean cached pages for the isolated QA model file with Linux POSIX_FADV_DONTNEED. Duplicate engineering scratch was also being cleared. The process did not edit weights or change any application memory guard. The old QA port was still in TCP TIME_WAIT on first launch, so the launcher chose a fresh port (19377) before running the new pair. The [runner log](load.log.txt) shows 5.3 GiB available, two CPU threads, one 2048-token context and 0/37 offloaded layers.

All times below are seconds. Review includes ASR initialization. The first-text column starts at HTTP dispatch. Full text and WAV readiness both start at PCM availability.

| Turn | ASR init | ASR pass | Review | Model load | Prefill | First HTTP text | Generation with context | Full text | Dora synthesis | WAV ready |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| English cold | 2.352 | 1.747 | 4.100 | 13.279 | 26.134 | 39.619 | 49.780 | 53.881 | 7.998 | 62.657 |
| Spanish resident | 0 | 1.351 | 1.352 | 0.103 | 13.461 | 13.616 | 19.504 | 20.856 | 4.771 | 25.642 |

Both turns reached the WAV sink exactly once with no cached audio. The two model requests generated 50 and 31 tokens respectively. Cache records show 0 of 259 prompt tokens reused in English and 11 of 140 in Spanish. English exceeded 60 seconds through WAV readiness. Two different turns in one order cannot establish a language effect, acceleration or reliable latency. This observation applies specifically to 4718ab1.

English answered the question but invented a just-completed workout and volunteered a distracting qualification. Spanish returned a relevant greeting in the correct language but used masculine self-reference (“estoy listo”) and generic service phrasing. Both have persona defects. See the raw trace for the complete responses. No human listener assessment was conducted.
