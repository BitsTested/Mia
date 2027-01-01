# Pause handling and speech regression

**Decision.** Keep the whole-recording language check, explicit confirmation and acoustic safeguards. Earlier bilingual improvements on the development set survived a separate measured optimization. Both fresh mixed recordings remained wrong. Neither version is ready for unreviewed transcription.

The first corrective revision considered two independent language detections for each short recording with one quiet break. This cost time even for two sentences in one language. The final revision starts the ordinary capture detector first. Whisper’s generator stays lazy. With at least 0.5 probability for the leading language it skips the extra acoustic work. A lower score and an eligible pause allow one bounded check of the two clauses. If they disagree in a supported way, use both complete clause outputs for review. Otherwise resume the original recording path. Scores are heuristic. A high score can hide a language switch.

[45 alternating observations](results.jsonl) · [Summary](pause-summary.json) · [Direct final verification](final.jsonl) · [Focused regression results](focused-tests.txt)

## Paired measurements

Hosted Linux AMD EPYC with a two-vCPU quota, Whisper base int8 CPU, two recognition threads, same model asset and PCM as the wider assessment. Each group cycled through three build orders. Six same-language controls are new combinations of earlier utterances with an added 280 ms of silence. The nine switches are every mixed clip in that assessment. All rows start with PCM available and end at desktop review or rejection. This excludes capture and any user action. The last control overlapped the start of direct verification. That overlap affects the timing tail. With 15 or fewer observations per row p95 equals the maximum by nearest rank.

| Measure | Prior review | Unconditional pause check | Guarded pause check |
|---|---:|---:|---:|
| All 15, literal exact | 5 | 8 | 8 |
| All 15, word edits | 27 | 18 | 18 |
| All 15, median / p95 / maximum seconds | 1.457 / 3.052 / 3.052 | 3.184 / 7.845 / 7.845 | 1.970 / 4.187 / 4.187 |
| Six same-language, median seconds | 1.505 | 3.390 | 1.968 |
| Nine switches, median seconds | 1.457 | 2.717 | 2.915 |
| Nine switches, total seconds | 14.591 | 25.505 | 22.393 |

The guard avoided both clause probes on five of six same-language controls. The median switch cost rose slightly from the first corrective revision because actual switches with weak language scores now also use the whole-recording detector. Across all 15 the two recognition changes returned identical text. In the mixed set three previously wrong clauses were recovered, including both prohibitions in “Do not call. No llames.” Five switches still failed. For example, “Good morning. No quiero café.” still became “Good morning, Nokia Café”. Both controls pairing “No quiero” with another Spanish sentence failed to preserve all words. Retain review and avoid unattended operations.

Direct verification against [the final module at 1a59426](https://github.com/BitsTested/Mia/commit/1a59426027f6581e3b7dc7df846b13c58725c553) reproduced all 15 guarded transcripts, language scores and audio hashes exactly. It measured a 3.128 s median and a 4.736 s p95 and maximum across the 15 inputs. Earlier paired timing and this direct check use separate runs. Neither establishes a reliable five-second limit. The 155 focused speech and desktop tests passed.

The wider 72-pair table measures the earlier corrective implementation under variable load. Its timing tail must not be attributed to the final build. The 15 matched controls isolate pause handling. The comparison does not demonstrate a speedup over the original recognition path. The nine clips deliberately containing switches are the only recordings from the wider assessment on which the original eligibility test requested the second detector.

## Reproduction

Use [the comparison harness](pause.py.txt), [summary](summary.py.txt), [direct verification](verify.py.txt) and [tests](focused-tests.sh.txt) with the prior ASR environment and prepared PCM. Use the same isolated TMPDIR and WHISPER_CACHE with no network access. The original arm uses mia_voice.py and mia_desktop_session.py from 97591fb9c0b33de15be931a58b793ac51ef97ff1 saved as prior.py and ui_prior.py. The unconditional arm uses the same pair from 6aaf4e8b6c216154de456515f7750bfd39435842 saved as split.py and ui_split.py. Store the final recognition module beside them as gate.py. Run in a temporary pause subdirectory on PYTHONPATH and retain the repository on the path. Run verify.py.txt outside the pause subdirectory using the actual final source as mia_voice.

The gate prototype used an equivalent conditional expression. The integrated source expands it into a commented guard. The paired prototype mia_voice.py SHA-256 was 8fd9d5f2ceee233fba5c99eed06425487f37e4cf6055a12d33b21ac016490d49. Direct verification requires the final file hash e68fd349112569d60d424edbdaf3b08a2a2c5f5200560768fbc82cfd3435609a. Each diagnostic score entry records the clip length in samples, leading language and probability. For a forced language retry a score of 1 is an input constraint and does not indicate recognition confidence. The original arm predates this trace.

These clips are synthetic eSpeak NG inputs. No listener audio, physical microphone, audible output or handheld validation was used. Keep the previous failed cases and use independent native bilingual speakers before making broader accuracy claims.
