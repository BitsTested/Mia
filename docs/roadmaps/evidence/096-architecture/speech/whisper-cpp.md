# Independent CPU decoder check

**Isolated engineering measurement.** This exercise evaluates a second offline ASR engine. No app dependency, active model, speech preference, installer or user profile changed. The direct path never sends a transcript to a model or application action.

The [native runner](cppbench.py.txt) uses the low-level pywhispercpp 1.5.1 binding to whisper.cpp 1.8.5 and GGML multilingual Base Q8_0. It requests CPU execution, one worker thread, beam width five, no prior text, no translation, automatic language detection and token timestamps. A fixed initial temperature of zero and no sampling fallback make this a single-pass control. The Python binding treats an empty language string as automatic, and detect_language must remain false for the native decoder to continue into transcription. One native context stays resident across the test. The [engine record](cpp-engine.json) includes initialization time, CPU flags and process peak before and after load.

The same 27 PCM buffers, order, microphone onset padding, Silero VAD settings and lexical scoring as [the frozen recognition comparison](recognition-comparison.md) were used. The scorer verifies all input hashes. The native arm shares the existing VAD helper and uses no CTranslate2 model. It performs one whole-recording decode for each nonempty post-VAD input. It has no MIA clause probe, unsupported-language retry, draft UI or profile. WER uses raw native text even if the detected language would be ineligible. This compares the practical native decode path with the existing application baseline. It cannot isolate an engine-only speedup because quantization and retry policies differ. RSS includes imported Python libraries and the VAD runtime.

[Every transcript](cpp-results.jsonl) · [Critical terms](cpp-critical.jsonl) · [Summary](cpp-summary.json) · [Scorer](cppscore.py.txt)
## Decision

**Reject this native configuration.** On the hosted AMD EPYC 9V74 at one logical CPU, faster startup and a smaller process peak came with much slower recognition and less accurate transcripts. The comparison uses the same PCM under separate runs. Host load could vary and neither engine was evaluated on the physical Ally.

| Measure | Existing Base int8 | whisper.cpp Base Q8_0 |
|---|---:|---:|
| Initialization | 1.703 s | 0.690 s |
| Peak RSS through 27 matched inputs | 488,688 KiB | 374,932 KiB |
| Median / p95 / max across 23 spoken inputs | 1.941 / 4.629 / 4.717 s | 8.434 / 9.370 / 9.456 s |
| Exact normalized transcripts | 10/23 | 7/23 |
| Overall WER | 42/158 (26.58%) | 55/158 (34.81%) |
| Clean / noisy word edits | 10/40 and 11/23 | 15/40 and 13/23 |
| Mixed / SLR75 word edits | 15/28 and 6/67 | 19/28 and 8/67 |
| Critical terms retained | 39/55 | 35/55 |
| All terms retained | 15/23 | 14/23 |
| Single-language label | 19/19 | 18/19 |
| Label matches final clause of mixed input | 3/4 | 2/4 |
| Nonempty noise drafts after VAD | 0/4 | 0/4 |

Native transcription preserved “Please do not unlock the door” in both conditions. Both versions of “No le des el boleto a Rafael” lost the action, object and name. “¿Quieres un café?” became German “Keine Zoom-Kaffee!” and “Bring a sweater. No tengo frío.” became “Bring us where to not end of the year.” No mixed transcript was exact. Both engines retained all twelve selected terms in the Venezuelan read controls. Term checks can miss material errors such as changing “en tren” to “entre.” Lexical scoring penalizes valid display substitutions such as writing “35” for “treinta y cinco.”

The four extra native VAD-bypass controls produced three literal [BLANK_AUDIO] markers and one empty result. These count as nonempty decoder outputs without invented spoken words. All four VAD-protected controls were empty. Keep the silence guard and explicit review of names, numbers, negations and language switches. No runtime errors occurred.


## Reproduction and provenance

Use Linux x86-64, CPython 3.12 and [the original scratch and fixture preparation](README.md#reproduction-and-scope). Run [verified acquisition](cppacquire.py.txt) in the isolated QA environment. It checks sizes and SHA-256 digests for the exact MIT [binding wheel](https://pypi.org/project/pywhispercpp/1.5.1/) and [GGML snapshot](https://huggingface.co/ggerganov/whisper.cpp/tree/5359861c739e955e79d9a303bcbc70fb988958b1). No external service is needed for decoding. Save the recognition module from [0f64052](https://github.com/BitsTested/Mia/commit/0f6405277c88cbae8b2c44554231f6661e168dd6) under frozen/mia_voice.py inside TMPDIR. Keep clips.json, all 27 matching NPY files and base.jsonl there. Execute the native runner from the project root with single-CPU affinity and OMP_NUM_THREADS=1. Place the scorer beside the resulting trace, base.jsonl and common-critical.jsonl and run it from the project root.

Seven female read controls originate from [OpenSLR SLR75](https://www.openslr.org/75/), Google Inc. 2018–2019. Source IDs are retained and transcripts normalized for scoring. Dataset excerpts and derived data remain under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). See [Guevara-Rukoz et al., LREC 2020](https://aclanthology.org/2020.lrec-1.801/). No human recordings or model weights are redistributed.
