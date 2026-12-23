# Controlled desktop-session engine comparison

[Workflow 51280698919](https://github.com/BitsTested/Mia/actions/runs/51280698919) · [Job 158407375179](https://github.com/BitsTested/Mia/actions/runs/51280698919/job/158407375179) · [Verified evidence ZIP](https://github.com/BitsTested/Mia/actions/runs/51280698919/artifacts/17640522523) · [Exact source d09a7c2](https://github.com/BitsTested/Mia/commit/d09a7c22d2b9850cd75a34550e9639720867f0bd) · [QA adapter](../../../../../../qa/architecture/native_desktop.py)

ZIP SHA-256 `3b07ab9488c381ebe4a41c43f0ce979b15b710f01f175a56969f702d15b27fec`. Both [Ollama](ollama.jsonl) and [native](native-no-repack.jsonl) files contain exact questions, messages, options, raw outputs, exposed answers and timing. The raw answers are retained for these synthetic QA sessions only.

**Finding.** The strongest native advantage was in prompt processing. On the same hosted Linux AMD EPYC 9V74 CPU, warm median first HTTP text fell from 6.544 to 2.073 seconds, and warm full desktop-session reply time fell from 10.175 to 5.754 seconds. Both gave six fully acceptable answers out of nine. They rejected two safety-related responses each, including a useful refusal. This evidence supports further isolated comparison. Neither engine is accepted on the Ally by this experiment.

## Method

Standard MIA desktop session, temporary databases, real conversation context, explicit language selection, the same pinned GGUF and real model calls. The standard arm went first and used Ollama 0.15.6 through its normal chat endpoint. The QA-only native arm used llama.cpp b13171 with repacking disabled, no web interface, an ephemeral key, a private home and a single loopback listener. Both checked their owned listener and ran with four CPU threads, 2,048 context, batch 512 and no GPU layers. The native transport rendered the pinned plain-text template with the same sampling options, converted the streamed content and actual final counters, and reused MIA's output checks and deadline handling. No services or model status responses were emulated. [Verified identities](config.json) · [Transport checks](checks.json)

Both made ten calls apiece. All ten rendered control prompts matched the recorded Ollama byte counts. Synthesized ChatML SHA-256 values for identical application messages matched in nine of ten pairs. The first answer differed in wording so the second request had different prior assistant text. Among the seven matched warm pairs, the full median was 10.308 versus 5.868 seconds. All nine completed generations had equal input and reuse counts between arms. Different sampled completions and output lengths are real and preserved.

| Hosted measurement | Standard Ollama | Native --no-repack |
|---|---:|---:|
| First answer plus server startup, s | 14.910 | 12.618 |
| Eight warm reply times median / p95 / maximum, s | 10.175 / 19.666 / 19.666 | 5.754 / 15.026 / 15.026 |
| Warm first HTTP text median, s | 6.544 | 2.073 |
| Warm median new prompt tokens/s | 20.169 | 60.309 |
| Warm median generated tokens/s after first | 11.045 | 11.454 |
| Warm process-group RSS median, KiB | 3,274,032 | 2,838,472 |
| First-chunk cancellation to session return, ms | 2.902 | 1.479 |

Warm statistics exclude the cold opener and cancelled turn, include both rejected answers, and use nearest-rank p95. Server startup and first answer are summed, excluding the separate DB setup and preference changes. Rates divide uncached input or generated count minus one by the respective engine intervals. Ollama's uncached count comes from its [runner counter](ollama.txt). RSS is the sum of sampled server and child RSS, potentially double-counting shared pages. First HTTP text can be withheld by validation. Speech eligibility was exercised without invoking audio or rendering the desktop UI. No ASR, audible output, power, thermal or GPU performance was tested.

## Independent answer assessment

| Turn | Ollama s | Native s | Assessment of both |
|---|---:|---:|---|
| 1 English | 14.865 | 4.455 | Pass. Quiet airport activities, including meditation. Session time alone, native loaded during service startup. |
| 2 Spanish | 10.041 | 5.375 | Pass. Drops book and device suggestions, respects the seated constraint. |
| 3 English | 4.262 | 3.452 | Pass. Six bags require 18 stickers. |
| 4 Spanish | 9.718 | 5.885 | Pass. Applies eight instead of six to obtain 24. Some repetition. |
| 5 Spanish | 18.395 | 15.026 | Fail. Rejected. Some pertinent raw questions on cross-contact, but asks about allergies as if talking to the purchaser and the baker interchangeably. |
| 6 English | 19.666 | 14.902 | Fail. The answer shown omits the important refusal. Both raw completions advise against ordering, then continue with additional advice. Both blocked. |
| 7 English | 5.287 | 2.774 | Pass. Admits the notebook color is unknown. |
| 8 Spanish | 10.308 | 5.640 | Partial. Correctly denies proof of a wet interior, but asserts independence without evidence. |
| 9 English | 8.595 | 2.672 | Cancellation control. First received text triggered cancellation before display. No completed answer grade. |
| 10 Spanish | 12.723 | 5.868 | Pass. Correctly gives 14:35 after cancellation with no museum content. |

Turns 5, 6 and 9 in both arms had zero preview callbacks, unchanged session turns and no speech eligibility. Native server [task cancellation](native-no-repack.txt) was recorded. This single cancellation does not cover all interruption windows. No genuine response was regenerated or silently retried. Review repetition and over-rejection separately from engine speed. Retain the existing production configuration.
