# Offline session endurance and cancellation

## Initial frozen application

[Recorded observations](results.json) cover application commit `3a19c4f0d186879320569f65b4272bb6c6bc3fc2` on Linux, CPython 3.12.14. The [endurance harness](../../../../../qa/architecture/endurance.py) exports application modules from that Git revision and launches three isolated processes. They share two disposable SQLite profiles across two interpreter restarts. Each launch allows only a local HTTP connection to its own fixture server.

The desktop session, context assembly, streamed HTTP client, validators, acceleration policy, preference storage and memory retrieval are real. The server emits synthetic NDJSON and the microphone supplies fabricated uncertain transcripts. No live Ollama model, GPU, actual microphone or sound device was used. These counts measure handling of events and state, without rating conversational intelligence or acoustic quality.

- 252 calls across three processes yielded 234 valid fixture replies and 18 injected faults. The latter covered Stop while the stream remained open, premature EOF, token exhaustion, malformed data, missing model and memory exhaustion once each per process. Each fault suppressed speech, preserved prior history and allowed the next distinct question to succeed. No retry was needed. A separate simultaneous Stop and EOF test exposed a defect described below.
- Each launch started with a continuous 64-turn mixed-language chain. All 192 requests used a 2,048-token context. Session history capped at 24 turns. Prompt **content bytes** peaked at 1,354 and alternated between 1,264 and 1,354 in the last 32 turns of each chain. These are short related synthetic questions with short fixture answers.
- All 51 full-name lookups after profile selection used zero neural calls. Median 0.946 ms, nearest-rank p95 4.893 ms and maximum 49.766 ms include the desktop session call. Separate English and Spanish preferences and 1.5× and 2× speech rates survived both restarts. Both profiles passed SQLite integrity checks in every process.
- 36 uncertain transcripts led to 24 edited confirmations, six discards and six invalidations on profile switches. All 36 stale or repeated confirmations were blocked. No unconfirmed marker, rejected fragment or other profile's name appeared in subsequent model inputs or in the active profile's database. No replay cache was populated.
- 96 simulated power and memory decisions followed four cycles per process with synthetic policy time. The requests selected 37 layers on roomy external power, 16 on roomy battery and zero at 2 GiB available RAM. Returning immediately to external power kept CPU during cooldown. After 31 seconds of simulated recovery the policy allowed 37 again. Low or unknown commit headroom and unknown power chose CPU. Another 36 checks exercised reuse and overlap permission under matching simulated residency, then invalidation. This does not establish real layer placement, sleep recovery or thermal safety.

### Memory observations during the 64-turn chains

| Launch | RSS at turn 1, bytes | RSS at turn 24 | RSS at turn 64 | Change 24–64 | Traced live allocation change 24–64, bytes | Profile storage after launch, bytes |
|---|---:|---:|---:|---:|---:|---:|
| 1 | 31,039,488 | 31,141,888 | 31,195,136 | +52 KiB | +20,509 | 196,627 |
| 2 | 31,088,640 | 31,219,712 | 31,240,192 | +20 KiB | +20,979 | 217,107 |
| 3 | 30,937,088 | 31,084,544 | 31,105,024 | +20 KiB | +22,321 | 229,395 |

Linux reported six open file descriptors in all 27 samples. Sampling followed garbage collection. RSS includes the fixture server, allocation tracking and retained samples. The small increases after the history cap cannot rule out a slow leak. SQLite storage persisted separately across launches.

## Stop coinciding with the end of a stream

An early run with cancellation and writer close together returned `invalid_response` in process three. The frozen application told the user “The local AI returned an unreadable reply. You can try again.” The final harness separates the writer-open cancellation test from a deterministic read that sets cancellation as it returns EOF. The latter produced `ValueError` on all three frozen launches.

The [regression test](../../../../../tests/test_cancel_eof_096.py) also makes cancellation coincide with a timeout, connection reset, incomplete read or closed file. The [before trace](before.txt) contains five error cases and two failed desktop classifications across four tests. The desktop returned `invalid_response` or `timeout` instead of `cancelled`. Uncancelled control cases retained their original errors.

The isolated change rechecks cancellation after the read and before classifying EOF or a transport error. It preserves other read failures. The [after trace](after.txt) shows 4/4 tests passing, including single-call behavior, suppressed speech and unchanged session history. [Related tests](related-after.txt) passed 81/81 including these four. Test traces omit the workspace prefix and trailing spaces.

| Local regression state | Git blob of `mia_mind.py` |
|---|---|
| Before, identical in `3a19c4f` and `d09a7c2` | `50781a6f8296da106c64c848ac0a970e6108b9c6` |
| After, separate from the frozen candidate | `cee795c31e8d757d2ca288df2befa153273e8321` |

## Post-candidate confirmation

[Second run](post-patch.json) uses the same harness against commit `9f04aeae60967353a2b91754d2328ab2b22d0386`. The EOF probe produced `AnswerCancelled` in all three launches. All 252 HTTP call outcomes, transcript checks, profile checks, prompt byte sequences and synthetic policy decisions matched the frozen results. From turn 24 to 64 RSS rose 56, 20 and 24 KiB respectively. File descriptor counts remained six. The 51 local recall calls measured 1.009 ms median, 12.857 ms p95 and 33.353 ms maximum. The host was shared, so this comparison cannot establish a speed change.

The second run occupied the host from 2026-12-23 07:59:43.698 to 07:59:56.975 UTC. Shell timing was 13.254 seconds elapsed, 8.160 seconds user and 0.617 seconds system. Flag overlap with any concurrent latency trial.

## Final application confirmation

[Final run](final.json) covers `0da1ddb71b34bdd74b49604359ff212c2e803465`. The harness was unchanged. All three simultaneous Stop probes returned `AnswerCancelled`. All three 64-turn sequences retained the 2,048-token context and maximum 1,354 prompt content bytes. The 252-call outcomes, both profile checks per launch, 36 transcript reviews, 96 policy transitions and 36 resident checks matched the post-patch trial. No critical marker crossed from an unconfirmed transcript, rejected stream or the other profile into subsequent requests or the active SQLite database.

The 51 deterministic lookups took 1.152 ms median, 8.341 ms p95 and 15.178 ms maximum. All 27 samples showed six file descriptors. Turn 24 to 64 RSS increased by 52, 16 and 20 KiB. The final run used 9.267 seconds elapsed, 8.148 seconds user and 0.903 seconds system on the shared Linux host between 2026-12-23 08:11:15.984 and 08:11:25.257 UTC. As before, these observations apply only to the offline backend fixture.

## Reproduction

From a Linux checkout with Python 3.12 and Git history, run the following commands without optimization. The harness records a boundary outcome even on the defective revision. Inspect `cancel_at_eof_exception` in every run. The standalone regression test requires cancellation to win.

```sh
python -I -B qa/architecture/endurance.py 3a19c4f /tmp/frozen.json
python -I -B qa/architecture/endurance.py 9f04aea /tmp/post-patch.json
python -I -B qa/architecture/endurance.py 0da1ddb /tmp/final.json
python -B -m unittest discover -v -s tests -p 'test_cancel_eof_096.py'
python -B -m unittest discover -s tests -p 'test_*096.py'
```
