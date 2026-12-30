# Offline speech recognition and delivery

**Keep multilingual Whisper base and mandatory review.** The smaller model was faster and materially less accurate. Keep both existing voices. The changes address empty captures, CPU work for mouth cues, stale worker buffers and damaged audio. They leave recognition on speech-bearing audio, model selection, playback rates and streaming admission unchanged.

[Tested source hashes](source.sha256) · [Speech implementation 3a19c4f](https://github.com/BitsTested/Mia/commit/3a19c4f0d186879320569f65b4272bb6c6bc3fc2) · [161 focused tests passed](focused-tests.txt) · [Aggregates](summary.json) · [Review baseline 0f64052](https://github.com/BitsTested/Mia/commit/0f6405277c88cbae8b2c44554231f6661e168dd6)

## G · Recognition

[Independent whisper.cpp CPU comparison](whisper-cpp.md) found lower memory use with slower decoding and worse word and critical-term retention on the same 27 inputs.

[Stronger model comparison, term retention, language detection and new Venezuelan male controls](recognition-comparison.md) covers multilingual Small. Small improved one held-out read subset but regressed on the common bank and took longer. Keep it out of the default delivery.

The measured speech modules match 3a19c4f. The delivery fixture used mia_desktop.pyw from 0f64052. The later desktop change was confined to a timeout status message, leaving Worker.play_reply unchanged. These results apply to the speech paths only.

Hosted Linux on AMD EPYC 9V74, two-vCPU quota. All speech experiments were restricted to one logical CPU by affinity. Whisper used one int8 CPU thread. The same PCM and language prior went through DesktopSession.listen in automatic mode with selective repair and a fresh synthetic profile per run. Test scripts bypassed microphone capture and discarded every unconfirmed draft. Silero VAD and recognition were real. Each model ran in a separate process with VAD primed on silence. Host load varied. These results cannot predict the four-core Ally.

| Measure | [Base](base.jsonl) | [Tiny](tiny.jsonl) |
|---|---:|---:|
| Model initialization | 1.703 s | 0.442 s |
| Process peak RSS | 488,688 KiB | 349,072 KiB |
| 23 spoken inputs, median / p95 / max to review | 1.941 / 4.629 / 4.717 s | 0.921 / 2.204 / 2.922 s |
| Exact words, 23 inputs | 10 | 5 |
| Word error, all speech | 42/158 (26.58%) | 65/158 (41.14%) |
| Eight new clean synthetic clips | 10/40 (25.00%) | 12/40 (30.00%) |
| Four noisy variants | 11/23 (47.83%) | 9/23 (39.13%) |
| Four new English–Spanish switches | 15/28 (53.57%) | 23/28 (82.14%) |
| Seven prior Venezuelan read controls | 6/67 (8.96%) | 21/67 (31.34%) |
| Silence or noise producing text | 0/4 | 0/4 |

New clips include negations, a name, quantities and switches, chosen before comparing the engines. Timing percentiles use nearest rank. Literal word edits include deletions for rejected speech and ignore accents, punctuation and capitalization. Digits and spelled forms differ. “Forty pounds” became “40 pounds” on clean Base, a literal error that retained the number. The currency symbol on noisy audio adds an unsupported interpretation if weight was meant. Both models preserved “Please do not unlock the door” under noise. Neither reliably kept the action in “No le des el boleto a Rafael” or the count correction in “Pidió dos panes, no tres.” On one switch Base produced “Bring us wetter. Not end of the year.” Neither model reproduced any of the four switches exactly. Tiny dropped the coffee question and transformed “No abras la puerta” into “No, I'm not aware of that.” **Reject Tiny for this build.**

[Wider pause probe](pilot.jsonl) exercised the existing two-clause path up to 0.85 language confidence, retaining the same acoustic checks. It recovered “Voy en camino. Do not wait for us.” at 5.208 s versus the previous 1.986 s for an incorrect draft. Four ordinary same-language pairs took 3.806–5.120 s. Unsupported first clauses and high-confidence missed switches remained. Reject the broader trigger. No answer text, forced language or pronunciation was added to the application.

**Implemented.** In the pinned faster-whisper 1.2.1 wrapper a single feature column means the padding hop is all that remains after VAD. The backend itself derives zero decodable frames. Skip language encoding and a futile retry on this exact condition. Preserve the bounded bilingual check and fall back to the full clip if an individual clause has no content. Four empty or noise captures still yielded no text. Their median / p95 / maximum fell from 1,393 / 1,673 / 1,673 ms to 6.28 / 6.59 / 6.59 ms. [Guard check](guard.jsonl) reproduced all ten nonempty control drafts exactly, including the wrong ones. One noisy Spanish recording took 5.008 s. The ordinary microphone RMS gate already catches pure silence earlier. This saves work on VAD-empty recordings that reach the recognizer. It establishes no speedup on speech.

## H · Delivery

[Actual synthesis traces](voice.jsonl) compare ONNX Runtime 1.32.0 with its ordinary CPU memory arena against disabling that arena. The worker retained one engine per run with the normal two-thread session under single-CPU affinity. Each pair received identical utterances in the same order, including one longer sentence pair. RTF is total synthesis time divided by output audio duration. Smaller than one means generation outpaced playback.

| Voice and allocation | Load | Median / p95 / max synthesis | RTF | Peak RSS |
|---|---:|---:|---:|---:|
| Dora, default, five English/Spanish utterances | 2.485 s | 1.795 / 7.565 / 7.565 s | 1.185 | 567,120 KiB |
| Dora, arena off | 1.412 s | 2.273 / 8.886 / 8.886 s | 1.370 | 880,000 KiB |
| Claude, default, three Spanish utterances | 1.451 s | 0.373 / 1.342 / 1.342 s | 0.207 | 233,264 KiB |
| Claude, arena off | 1.091 s | 0.261 / 1.161 / 1.161 s | 0.164 | 239,132 KiB |

**Reject a global allocator change.** Dora used materially more peak memory and took longer. Claude's three outputs varied in duration and the process peak rose slightly. Sequential runs with a warm filesystem and variable load cannot justify changing either voice. The models and regional pronunciation settings remain unchanged. These measurements do not establish Venezuelan authenticity.

**Implemented.** Use an already loaded NumPy to accumulate signed 16-bit PCM energy in 64 bits, with the standard-library fallback when unavailable. All 60 ms cue decisions, channel handling and cancellation points stay intact. In [nine alternating pairs](cues.jsonl) per format, all cue arrays matched. Median time for a 20 s clip plus short tail fell from 27.74 to 2.27 ms at 24 kHz mono, 28.34 to 2.38 ms at 22.05 kHz mono and 106.48 to 4.36 ms at 48 kHz stereo. This is a small part of total readiness. Reject truncated final PCM windows before playback. Release the worker's references to its last request and WAV immediately after transfer. The active session retains its existing one-reply replay cache. A weak-reference regression reproduced the extra retained buffer before the fix. This is a bounded lifetime improvement, with no claim of a particular RSS reduction.

### Delivery boundaries

[Real ASR and Dora with simulated model frames](delivery.jsonl) exercised explicit harness confirmation only after exact agreement, local response validation, warm renderer reuse, synchronization cues and a memory sink. A cold English turn reached review at 3.284 s and WAV readiness at 8.505 s. The resident Spanish turn reached review at 1.962 s and WAV readiness at 4.299 s. The harness supplied NDJSON responses instead of running the conversational model. The session counter records adapter invocations. These are **not conversational latency or physical playback results**. For genuine earlier Qwen measurements see the [prior isolated run](../../096-review/spoken/README.md).

The separate coordinated fixture used a verified warm worker, synthetic final approval and no active LLM. The first group was ready privately at 5.058 s. Both segments were ready at 6.141 s before either reached the sink. A changed final text failed prefix matching. A low-memory admission fixture refused overlap. Stopping another active preparation reaped the renderer in 39.6 ms with no delivery. Early preparation remains opt-in and resource-gated. No measurements here establish safe overlap on battery or actual audible output.

## Reproduction and scope

Run from the project root on isolated Linux with a private TMPDIR and HOME. Keep all model assets outside Git. Set WHISPER_CACHE to the local pinned base snapshot cache and PRIOR to a private directory containing the [previous PCM](../../096-review/asr/prepare.py.txt) and [additional cases](../../096-review/asr/add-cases.py.txt). Use Python 3.12 with faster-whisper 1.2.1, CTranslate2 4.9.3, NumPy 2.5.5, espeakng-loader 0.2.4 and the existing scientific dependencies. Set PYTHONPATH to the source root and installed speech libraries, HF_HUB_OFFLINE=1, OPENBLAS_NUM_THREADS=1, OMP_NUM_THREADS=1 and OMP_WAIT_POLICY=PASSIVE. Use taskset with one permitted logical CPU. Each script writes to a fresh TMPDIR or reads an existing fixture directory. Preserve the files between steps. The scripts append traces, so begin each experiment with no preexisting result file.

1. Use [fixture generation](clips.py.txt). For isolated comparison only, save [Tiny metadata](tiny.json) as tiny.json in TMPDIR. [Verified acquisition](gettiny.py.txt) uses [Systran's MIT snapshot](https://huggingface.co/Systran/faster-whisper-tiny/tree/d90ca5fe260221311c53c58e660288d3deb8d356), checks exact lengths, Git blobs and the SHA-256 for the model. No app dependency changed.
2. On the baseline run the [recognition harness](bench.py.txt) first with argument `base`, then `tiny`. With the source matching [these hashes](source.sha256), use argument `guard` and the independent [pause experiment](pilot.py.txt). The latter modifies only the test wrapper's trigger for intermediate confidence values.
3. For [direct synthesis](voicebench.py.txt), use pinned verified Dora and Claude assets, kokoro-onnx 0.6.1 and piper-tts 1.3.0. Run separate baseline processes for each voice with arguments `Claude stock`, `Claude noarena`, `Dora stock`, `Dora noarena`. Compare the [initial cue experiment](pulse.py.txt) and [pilot results](pulse.jsonl) with the [implemented cue check](cues.py.txt). Use the updated source for [integrated delivery](delivery.py.txt) and [focused tests](verify.sh.txt). Use the [summary script](report.py.txt) beside the JSONL traces.
4. Remaining acceptance requires actual microphones, rapid spontaneous mixed speech from consenting speakers, noisy handheld operation, native Venezuelan listener review of both voices, audible onset, Stop and replay, and measurements while running actual Radeon inference. No physical or release acceptance is inferred.

Seven female read controls use [OpenSLR SLR75](https://www.openslr.org/75/), copyright Google Inc. 2018–2019. See Guevara-Rukoz et al., [Crowdsourcing Latin American Spanish for Low-Resource Text-to-Speech](https://aclanthology.org/2020.lrec-1.801/), LREC 2020. Source IDs are retained. Audio was resampled to 16 kHz locally. Reference excerpts and derived dataset portions remain under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). No source speaker audio or weights are redistributed.
