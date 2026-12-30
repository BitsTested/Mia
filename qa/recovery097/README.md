# 0.9.7 desktop recovery checks

These are reproducible engineering probes using disposable profiles and synthetic personal facts. The application builder excludes this entire directory. Never aim a harness at a personal home or save real transcripts here.

## Matched conversation

Use `desktop.py` with Python 3.12 and an extracted application. The first argument is a directory with `mia_desktop_session.py`, not a repository URL. One invocation uses its own new profile directory, creates two test profiles, closes and reopens the session and releases its runner. Use the same computer, binary and model for every comparison. Stop other inference and voice workers before starting.

```sh
python -B qa/recovery097/desktop.py "$stock" "$server" "$weights" baseline.jsonl
python -B qa/recovery097/desktop.py "$development" "$server" "$weights" candidate.jsonl
python -B qa/recovery097/compare.py baseline.jsonl candidate.jsonl > comparison.json
python -B qa/recovery097/awareness.py "$stock" "$development" --out awareness.json
```

The recorded run used a hosted AMD EPYC 9V74 Linux environment (two CPU quota, 8 GiB cgroup memory cap), b13171 Ubuntu x64 and Qwen3 4B Instruct 2507 Q4_K_M, one local llama.cpp runner with four threads, 2,048 tokens, F16 KV and no GPU layers. SHA-256 identities follow.

| Component | SHA-256 |
| --- | --- |
| Published v0.9.6 application ZIP | `b47e12945ea8dc2e808be970ee52334e872fc170a5a3cd8488bd9eceb71cdcbe` |
| Development application ZIP from d05aa15 | `30c308db162b39b479f90b847327bc31cd74798f8fe12440c5e691c18a01c684` |
| llama.cpp b13171 Ubuntu runtime archive | `9dfd06783e12d2d03db426fa77497f380acea847b8b3ce1c24b9d6b11b401e9b` |
| Local Qwen GGUF | `85e4a5b7b8ef0e48af0e8658f5aaab9c2324c76c1641493f4d1e25fce54b18b9` |

The [raw desktop records](desktop-results/) contain each question, returned text, backend metrics and actual synthetic ChatML sent to the native completion endpoint. An empty prompt array means the question was handled locally or failed before submission. `seconds` ends when the synchronous session returns. It excludes window painting, speech and time spent confirming. `http_first_text_seconds` is internal. Cold startup, five warm ordinary turns and the 14 owner-requested checks are separate. Row numbers are one-based and omit control operations for reopening or switching profiles. Restart resets the model start counter. The filename, hardware metadata and configured city in the 0.9.6 file prompt belong to this synthetic session.

The comparison script checks presence of expected fields for the recorded date and fixture only. Adjust the date and holiday checks for future runs. These are exposed functional checks, not a conversational intelligence score. The clock check only verifies a time zone marker and requires manual time review. Most questions have deterministic local evidence. Inspect every output for incorrect details, language and omissions. The timing runs were sequential, without randomized order, and host load varied. Other host activity and some local QA preparation overlapped parts of the early runs. Five ordinary samples cannot establish a stable p95 or a general speedup. No two model benchmarking jobs ran together.

The intermediate `ec3030f` run is preserved in `preliminary.jsonl` and `first.json`. It exposed a Spanish writing request routed to English, repeated biographical context and another selected-file timeout. The next run on `e2c696a`, retained as `second.jsonl` and `second-comparison.json`, fixed the file timeout and Spanish request. It still claimed to be a “living profile” and introduced a favorite color when the user mentioned an object of that color. The pre-placement records from `ab81e6b` show Qwen misattributing a reported object location to its own observation after the preference distraction was removed. The final comparison uses only `d05aa15` against the public baseline. `awareness.py` measures routing with synthetic OS data and a capture double. It does not measure neural inference.

## Installation, speech and Windows

* [Local transaction](upgrade.py) and [transaction evidence](upgrade.json) use the real 0.9.6 installer with local archive transport and a synthetic native receipt. They check a wrong Git tree, successful update, duplicate refusal, profiles, shared memory, backups and rollback. There is no public 0.9.7 feed.
* [Human speech recognition](audio097.md) covers bilingual decoding, review and known misses. [Dora timing](tts097.md) measures preparation and delivery to a silent sink.
* [Windows workflow](../../.github/workflows/097-windows.yml) uses [the installed worker and window harness](../rc096/windows.py). Its managed installation and rollback of the runtime are separate from the application ZIP transaction. No firmware changes, physical microphones, GPS or private calendar credentials are required.
