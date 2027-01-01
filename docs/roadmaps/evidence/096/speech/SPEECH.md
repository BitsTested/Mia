# 0.9.6 speech verification

Application [1c9a768ad7cd6e53bf29dafc9a94ee09e739c720](https://github.com/BitsTested/Mia/commit/1c9a768ad7cd6e53bf29dafc9a94ee09e739c720) · Linux AMD EPYC, two-vCPU quota · no device microphone or speaker. All prompts use fictional information or licensed corpus lines. Retain transcript review and explicit confirmation.

## Recognition

[Official 0.9.5 versus candidate](asr-results.json) · [Earlier experiment](asr-experiment.json) · [Fixture recipe](audio-fixtures.py.txt) · [Evaluation](desktop-pairs.py.txt)

Each transcript used the real desktop listen method, an isolated profile and identical prerecorded 16 kHz PCM. The pinned Whisper base int8 checkpoint was resident, with two CPU threads. Wall time begins on listen and ends on review. Capture, model initialization, neural repair and human confirmation are separate. The two arms ran in alternating order in the same process. Shared peak RSS was 515,680 KiB. VAD and the allocator had an unscored silent initialization. Additional preparation of trusted TTS files overlapped part of this run. No ASR case was discarded. Exact scoring removes accents, punctuation and case, with digit/spelling differences retained as word edits.

| Group | Literal exact, stock → candidate | Edits / words | Median review, seconds |
| --- | --- | --- | --- |
| Challenging switches | 0 → 4 of 10 | 28 → 21 / 25 | 1.802 → 1.000 |
| New synthetic phrases | 6 → 7 of 16 | 41 → 30 / 63 | 1.936 → 1.063 |
| New mixed utterances | 1 → 1 of 3 | 7 → 7 / 18 | 1.972 → 1.027 |
| Venezuelan read speech | 4 → 4 of 7 | 6 → 6 / 67 | 1.831 → 1.184 |
| Whole set | 11 → 16 of 36 | 82 → 64 / 173 | 1.852 → 1.033 |

Nearest-rank p95 went from 6.214 to 1.517 s and maximum from 6.266 to 1.650 s. Word error rate fell from 47.40% to 36.99% on this deliberately difficult collection. The switch set was selected for previous failures and cannot estimate everyday accuracy. Some improvements over the published version came from the December 18 correction already present at recovery.

The pinned faster-whisper 1.2.1 detector encoded one padding hop more than the actual first segment. Matching those windows lets each request reuse an encoder result only after exact array equality. A second desktop listen never gets the previous result. Decoder beam, waveform and VAD are unchanged. In the instrumented prototype the number of encoder executions fell from 72 to 36. Two noisy Spanish clips worsened under randomized retry sampling, from 1 to 3 and 7 to 9 edits. An early case overlapped separate inference. Keep that experiment separate from the selected code. On an automatic language retry the selected revision uses the five-beam result with no further temperature sampling. Explicit manual language mode remains unchanged. Retry confidence remains zero.

“No quiero” and “No sé nada” recovered, and “Muchísimas gracias” stayed in Spanish. “Do not buy thirteen boxes” still lost its negation and “My name is April” ended with “A. Pro”. The noisy “La taza está encima de la mesa” hallucinated “Let's see if we can find anything else.” Both versions scored nine errors here. One mixed question dropped the second language. None was sent. A request involving names, critical values or a language switch still requires particular attention. The seven regional clips scored 6/67 edits in both arms, including digit formatting, one omitted repeated word and an incorrect substitution. This sample cannot certify natural Venezuelan conversation or voice authenticity.

## Playback and cancellation

[Actual synthesis and pitch-preserving playback controls](tts-results.json) · [Timing harness](speech-and-replay.py.txt) · [Focused regressions](focused-tests.txt)

Using verified local assets, the 0.9.6 CPU renderer prepared a cold English Dora reply in 3.595 s, a warm Spanish Dora reply in 2.298 s, and a cold Spanish Claude reply in 1.657 s. Voices and utterance lengths differ. These times are individual observations. The Claude fallback now verifies cold assets once. No new background model was launched. Each reply played into a substitute sink at 1.5× and 2× twice after the first adjustment. Each adjusted waveform matched its control digest exactly, with cues independently regenerated from the received PCM. Stop on readiness prevented the next playback. Across 12 **replayed** clips per build, the median from play_prepared to readiness fell from 46.915 ms to 0.0074 ms against the December 18 code. This saves repeated time compression only. The original WAV remains available for speed changes and the one extra adjusted waveform is capped at 2 MiB. Peak child RSS was 503,584 KiB. No physical audio output, lip-sync or accent claim follows.

## Reproduction notes

Use [the same tests](focused-tests.sh.txt) in a disposable QA environment. The scripts assume the repository root on PYTHONPATH and an isolated TMPDIR, without production profile writes. Use the published d53717296b456734664fc4b4b40e536d349d085f versions of mia_voice.py and mia_desktop_session.py as published.py and ui095.py alongside the paired script, and b630d32 mia_neural_voice.py as voice_before.py for the replay check. The live package retains the original model and voice provisioning. The fixture generator uses espeakng-loader and local OpenSLR samples via SLR75_DIR. Set WHISPER_CACHE to the existing verified base cache for the evaluation. No raw human audio is included.

Native clips come from [OpenSLR SLR75](https://www.openslr.org/75/), Venezuelan Spanish female read speech, licensed under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). Source IDs and quoted references are retained for attribution and checking. Original indexed samples are selected via qa/1ef7/asr.py. The English and mixed synthetic fixtures do not represent native human speakers.

Corpus attribution · Copyright Google Inc., 2018–2019. Guevara-Rukoz et al. (2020), [Crowdsourcing Latin American Spanish for Low-Resource Text-to-Speech](https://aclanthology.org/2020.lrec-1.801/), LREC, 6504–6513. The referenced excerpts and any derived dataset portions carry the same CC BY-SA 4.0 terms. Processing consists of in-memory rate conversion for recognition and case, punctuation and accent normalization for word scoring. There is no endorsement or speaker imitation.

## Additional held-out controls under load

[18 further matched pairs](asr-additional.json) · [Additional audio generation](extra-fixtures.py.txt). Use the same pairing method, now substituting the December 18 b630d32 corrective source for the published comparison arm. Both arms were evaluated under variable concurrent regression, packaging and desktop load. The last two cases additionally overlapped a separate Ollama job. All results are included. These timings are an observation during contention, with no causal speed claim.

Both arms produced 5/18 exact utterances, including the two new greetings. Literal errors went from 45 to 44 per 95 reference words. Median review was 4.072 → 1.971 s. P95 and maximum were 12.138 → 6.199 s. The four mixed phrases scored zero exact in both builds. One gained a Spanish clause while hallucinating the English. One name and number case worsened from four to five edits. “Carolina quiere ocho vasos” survived neither arm. Both missed the intended verb in “Please do not send that.” The first 36 pairs and extra 18 have different baselines and workloads. Keep their timings separate. Critical wording is not reliable enough to bypass review.

## Integrated delivery under animation load

[Combined timings and full responses](endtoend.json) · [QA procedure](integrated.py.txt)

Hosted Linux, two vCPUs, packaged source 1c9a768ad7cd6e53bf29dafc9a94ee09e739c720. Use the extracted application first on PYTHONPATH with a fresh temporary session, verified speech assets, and isolated, initially unloaded Ollama 0.15.6 on port 19365. The integrated harness takes arguments 19365 14 31. Both turns used the 2,048 context, two CPU threads, the same pinned Qwen digest, and one neural answer call each. Ollama reported zero bytes in VRAM. A separate instance of the Tk desktop animated concurrently. The first clip was English synthetic speech, the second a native Venezuelan read recording from SLR75. Both transcripts matched, then a test driver immediately confirmed each. Timing begins with the prerecorded PCM available.

| Stage in seconds | English cold | Spanish warm |
|---|---:|---:|
| ASR initialization | 1.717 | 0 |
| Transcription excluding initialization | 1.531 | 0.992 |
| Review ready, cumulative | 3.250 | 0.992 |
| First text after HTTP request | 11.312 | 7.722 |
| Whole model request | 15.704 | 17.728 |
| Complete answer, cumulative | 18.979 | 18.725 |
| Dora synthesis | 4.724 | 7.223 |
| Ready for playback, cumulative | 24.445 | 25.968 |

The Ollama cache log recorded 0 of 64 prompt tokens retained on the greeting, 3 of 71 on the language change. The English reply was friendly but asked two opening questions. The Spanish reply gave usable meditation guidance in the requested language. The longer answer consumed more synthesis time despite engine reuse. Two different inputs illustrate pipeline costs only. These two observations do not establish an everyday latency distribution. Microphone capture, user deliberation, physical audio onset, speaker playback and handheld GPU execution remain unmeasured. The playback sink accepted real WAV bytes without producing sound.
