# From recorded speech to a verified waveform

[Final run](endtoend.json) · [Runner log subset](runner.txt) · [Earlier run](../spoken/endtoend.json) · [Desktop test](session.py.txt) · [Launch settings](start.sh.txt)

Both runs use local Ubuntu-compatible Linux on a hosted EPYC VM with a two-vCPU quota and 8 GiB cgroup. Ollama 0.15.6 loaded the verified Qwen3 4B Instruct 2507 Q4_K_M with two CPU threads and 2,048 context at zero of 37 GPU layers. Whisper Base used two threads and Dora regional delivery used 1×. The two-vCPU test is separate from the four-thread Linux conversation study and Windows runner. CPU contention, page cache, voice initialization and load times were not controlled across revisions.

Each run imported MIA from the extracted canonical application and checked the ZIP digest. The first final-run preflight referenced the wrong local ZIP folder and stopped before recognition or generation. The corrected path is in the archived launcher. Both arms used fresh SQLite profiles and the same four 16 kHz recordings in the same order. The harness substitutes PCM for capture, checks exact original and suggested text and language before explicitly confirming, and replaces the output device with a WAV sink. Recognition, local generation, response verification, session history, synthesis and the worker's coordinated delivery are real. The Python application process refused connections except to the loopback Ollama port. The runtime used OLLAMA_NO_CLOUD. There is no physical network-disconnection proof.

## Final executable 0da1ddb

Seconds are shown from starting the microphone operation except where the column explicitly measures a duration. Audio playback is disabled. A ready waveform and its duration cannot establish audible start or completion.

| Synthetic input | Transcript ready | First text from model dispatch | Complete text from start | Synthesis duration | Playback ready from start | WAV duration |
|---|---:|---:|---:|---:|---:|---:|
| [Can we walk home?](generated-10.wav) | 4.313 | 17.982 | 27.707 | 8.121 | 36.466 | 7.923 |
| [Hola, muy buenos días.](generated-37.wav) | 1.172 | 7.304 | 11.362 | 3.176 | 14.564 | 3.697 |
| [Good morning, are you ready?](generated-36.wav) | 1.178 | 7.045 | 13.009 | 6.431 | 19.450 | 5.767 |
| ¿Dónde dejé mi teléfono? | Refused at 1.737 | — | — | — | — | — |

Cold ASR initialization preceded the synthetic recording callback. End-of-capture-to-ready times were 34.183, 14.562 and 19.449 s respectively. Confirmation was effectively immediate. Human review delay, acoustic input buffers, a speaker and device playback were absent. First stream text means the first answer content in the local HTTP stream. The application may withhold preview while validating. First synthesized PCM samples were not observed separately from completed audio preparation.

The first answer was “I can't assist with physical activities or navigation. If you're considering walking home, check your location and distance from home using a map app.” It no longer claims to walk alongside the speaker but is overly restrictive and does not establish a safe route. The two greetings were “¡Hola! Buenos días, ¿cómo estás? 😊” and “Good morning! Yes, I'm ready and excited to chat. How can I help you today? 😊” The latter is somewhat generic. The last recording failed the uncertainty guard during a forced-language retry. No answer was submitted. It counts as a recognition miss.

## Earlier executable 3a19c4f

The same clips reached readiness in 27.353, 14.913 and 19.783 seconds. The first falsely offered to walk with the speaker and watch for hazards. Its suggestion reappeared in the Spanish greeting. The same fourth clip raised a recognition error. The original measurement harness stopped on that error without recording its duration. The later harness records and retains the refusal. English cold readiness regressed by 9.112 seconds in this pair. There is no basis here for a general latency win. The warm turns still spent roughly seven seconds each in prompt evaluation before decoding. Dora required another three to six seconds. The comparison runs used real waveforms but no human accent assessment.

For reconstruction, the lab launch files show the one-time local paths. Use the [recognition fixtures](../speech/clips.py.txt) index 10, plus the prior [0.9.6 recordings](../../096-review/asr/) indices 37, 36 and 21 in that order, the checked application ZIP and source projection, the pinned local Whisper assets and a verified Dora cache. SHA-256 values in the records identify each input and generated WAV. No installer reads these research files.
