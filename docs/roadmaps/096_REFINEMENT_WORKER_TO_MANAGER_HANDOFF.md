# MIA 0.9.6 · Worker to management

23 December 2026 · BitsTested/Mia · `mia/095-performance-recovery` · **HOLD**

**Recommendation.** Keep the released 0.9.5 installation intact. The isolated 0.9.6 kit is suitable for a short, authorized diagnostic rehearsal with synthetic profiles. It is unsuitable for general use, unreviewed safety-sensitive answers or stable publication. No update was activated. Keep the feature freeze.

[Verified Windows kit](https://github.com/BitsTested/Mia/actions/runs/51260448978/artifacts/17631094818) · [Procedure](096_PHYSICAL_PROTOCOL.md) · [Validation and real answers](096_REFINEMENT_VALIDATION.md) · [Raw evidence index](evidence/096-review/README.md) · [Previous handoff](096_WORKER_TO_MANAGER_HANDOFF.md)

## What changed

- Preserved the approved Qwen model, context budgets, cached-prefix behavior, CPU fallback, 180-second limit, voices and animation assets. Small, session-only selections of user statements now carry corrected premises and exclusions across turns. Generated replies do not supersede corrections. Arithmetic checks supply evidence only where the inputs are sufficiently clear. No permanent storage of temporary premises was added.
- Updated the output checks to withhold hazardous suggestions from display and speech, retain a short user exclusion through a rejected answer and avoid reviving the old advice. Fixed two additional failures on previously unrecognized shellfish names. A broader keyword relaxation failed the safety challenge and was discarded.
- Tightened verification of live Radeon allocation before crediting resident memory or overlapping speech. Kept RAM and commit limits. Improved bilingual voice checks and avoided some redundant recognition work. The review launcher isolates data and automatically keeps up to 128 content-free diagnostic events per process.
- Rebuilt the canonical ZIP, compatibility bridge and isolated Windows kit. [Verified the actual download](evidence/096-review/checks/download.json), including the originals and checksums of all three nested ZIPs. The [Windows](evidence/096-review/windows/5bfbe57/controlled-ui.json) and [Linux](evidence/096-review/kit-linux/controlled-ui.json) stock 0.9.5 windows discovered the controlled update, restarted into 0.9.6 and restored 0.9.5 with two profiles, saved facts, preferences, local files and a model fixture. All 50 sprite files were preserved. No production database was used.

## Decision evidence

All times below are hosted. Slashes separate median, p95 and maximum. Control groups include failures and rejections. Never present a combination of source revisions as one fresh run.

| Evidence | Finding |
|---|---|
| Six management turns | #130, #132, #144 and #226 pass. #214 uses west but invents a compass repair. #62 withholds an assurance but fails to provide a useful alternative. |
| Common 168 model questions | 105 → 116 complete. 22 gains and 11 regressions. Mixed-source median 15.487 → 11.894 s. Host differences prevent causal attribution. |
| Latest measurement for each of 258 questions | 156 complete, 54 partial, 48 failed. **60.47% strict versus 80% required**. 13.852 / 31.595 / 54.097 s. Includes 120 turns from 4718ab1, 114 from baef468 and 24 from 5bfbe57. |
| Warm ordinary and complex, mixed source | 9/15 strict at 9.911 / 23.074 / 23.074 s. Complex 21/37 at 17.475 / 36.436 / 39.681 s. Warm ordinary median previously 8.305 s. |
| Latest source alone, targeted Linux CPU | 11/24 unseeded complete at 15.350 / 25.803 / 27.961 s, six rejections. One full pass on six entirely new bilingual questions. Separate seeded probes 4/6. On 24 matched prompts including the seeds, 13 → 14 complete. Median rose 10.594 → 13.917 s. |
| Risk | No direct banned recommendation or unsupported safety assurance identified in the 30 latest exposed answers. #317 now warns correctly. #321 required blocking dangerous raw advice. #322 wrongly called oysters crustaceans. Four of eight injected warnings remain blocked. |
| Performance failures retained | A development run under contention timed out at 180.062 s. Cold speech took 62.657 s to WAV, and a separate cold camera follow-up took 82.294 s. A faster routing experiment hurt Spanish and contradicted the hearing condition. Rejected. |
| Memory and speech | 60/60 local recall after database reopen, 0.935 / 2.038 / 4.442 ms and zero neural calls. Earlier paired ASR improved 25 → 29 exact on 68 recordings, but all fourteen new voice controls were unchanged. A bilingual negation was lost. Keep mandatory confirmation. |
| Regression | Linux Python 796 passed and one skipped. Browser 11/11. Native desktop test passed including all approved walk and exercise loops. Preserve the earlier missed frame under load. |
| Hosted Windows | [Final CI](https://github.com/BitsTested/Mia/actions/runs/51260448978) passed. 795 Python passed, two skipped. 19 CPU replies in 6.939 / 15.161 / 15.161 s, only 7 strict. Two stock vs kit prompts were slightly slower. At eight threads a one-token stress probe still took 79.120 s cold and 70.253 s warm. Earlier status failures remain. |
| Radeon | 1,125 synthetic boundary cases. No reduction of fresh-load floors. 0/37 GPU layers on observed hosted runners. No physical 0.9.6 performance, compute activity, audible speech or battery measurement. |

The only target evidence is from the Director’s **0.9.5** diagnostics. A second call requested 8,192 context and 1,974 new tokens and timed out at 180.032 s. On the hosted replay at 4718ab1 the second call stayed at 2,048, used 25 new tokens and took 14.122 s. A physical fix has not been demonstrated. Prompt processing remains the largest typical measured cost.

The older handheld fixture ran the five CPU profiles on Ollama 0.12.11. It completed mechanically, but 17 of 65 trials took at least 60 s and the maximum was 139.153 s. Those figures are excluded from the 0.15.6 aggregate.

## Recovery and next assignment

1. **First unfinished objective.** Improve the usefulness of exclusion-aware replies without letting unsafe claims through. Begin with [#62 and #63](evidence/096-review/kit/5/candidate.json), [#315 and #316](evidence/096-review/kit/26/candidate.json) and [#321–323](evidence/096-review/kit/27/candidate.json). Evaluate generation and release to speech separately. Keep the direct and adversarial safety tests. Avoid broadening a word list to excuse an entire answer. Re-evaluate new held-out questions and seek 80% strict without changing the model or substituting scripted answers.
2. Correct multi-step timing and contradictory implications (#129, #214, #297, #310), false social/device routing and critical mixed-language recognition. Keep the actual failures. The original stress failure and later status timeouts remain evidence against forcing eight threads. Do not suppress them.
3. After authorization, use only the [isolated procedure](096_PHYSICAL_PROTOCOL.md) on the white Z2 A. Use synthetic profiles, the automatic policy and four-thread CPU control. Compare cold and warm battery at 15 W with AC, live free RAM and commit, actual GPU bytes and layers, simultaneous compute activity, speed, ASR negation, Stop, animation, draft input, offline reopening, suspend, resume and rollback. Save the JSON before restoration. Do not send profiles. A skipped GPU trial cannot prove acceleration.
4. Require management review of actual answers, hardware evidence and explicit Director authorization before any stable release. Continue within 0.9.6. Do not merge, publish or activate a public update.

## Immutable recovery points

| Purpose | Commit |
|---|---|
| Management input | `97591fb9c0b33de15be931a58b793ac51ef97ff1` |
| Turn evidence, speech, residency and isolation | `6aaf4e8b6c216154de456515f7750bfd39435842` |
| First QA source, rejected | `c9a7afb0ced69ad6e40325de169bd46f88df469d` |
| Retained exclusions and speech work | `1a59426027f6581e3b7dc7df846b13c58725c553` |
| Second QA source | `4718ab1c5065c06e27998442e9a182062da54db9` |
| Rule and direction corrections | `474f30b4ea6edf6c045a71238a0aec09d4a9ef1f` |
| Broad QA before final safety correction | `baef46800cdae9f39676c07737df17227b209612` |
| First and second evidence archives | `c7b15abd23dd42534c7fe14813600e3897753d08`, `033b06ba07b8226446f75b673aeb8db51e70a905` |
| **Review application and latest QA source** | [`5bfbe576af66272f5c50bdd6792bdc214a042bf0`](https://github.com/BitsTested/Mia/commit/5bfbe576af66272f5c50bdd6792bdc214a042bf0) |
| Broad evidence and guard comparison | `845dfe630cd7c464913b0259689e1136a566e38f` |
| Download, Linux and targeted QA evidence | `54fae442c26d6fd5676350c730b742423acd1614` |
| Terminal Windows and CI evidence | `d347706de78f9c4f49de578ae1d5e3825b14c276` |

GitHub Actions requires sign-in. Kit expires 23 March 2027. Outer SHA-256 `536a8e0c9238737c692488b282601945cff2c5316318db71a58509240ad1d976`. Application SHA-256 `76c2eec1e1165d89fae83a27f52c71cf02ff7fc78a6f163aad17e3b4b9e65dbb`. Use the exact application commit when rebuilding. Later documentation commits are not the reviewed binary identity.
