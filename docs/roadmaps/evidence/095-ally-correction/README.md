# Base Ally corrective build evidence

**Management review build** · [b630d3249595339dc8cf01d2c338c3c4039338bb](https://github.com/BitsTested/Mia/commit/b630d3249595339dc8cf01d2c338c3c4039338bb) · [management handoff](../../095_ALLY_CORRECTION_WORKER_TO_MANAGER_HANDOFF.md) · [validation](../../095_ALLY_CORRECTION_VALIDATION.md)

Use [the review folder](review/) for final checksums, the controlled kit link and test evidence. Earlier packages and failed trials are retained for comparison. No release or user installation is authorized by this bundle.

| Final evidence | Scope |
| --- | --- |
| [Request comparisons](review/requests.json) and [fixture](review/request-audit.py.txt) | Four application revisions. Run as Python with the selected app on PYTHONPATH. Match routes and relevant keys, since local byte counts vary with platform. |
| [Hosted Linux complete answers](review/turns.json) | Two public timeout reproductions retested against the final archive. Includes the first rejected output on an additional topic and the revised exchanges. |
| [Speech](review/speech.json) and [synthetic cases](review/speech-ci.json) | Pinned recognition, inference and WAV preparation on the final package. The speech CI includes its four exploratory failures. |
| [Native run](review/linux-native.txt), [polling failure](review/timing-failure.json) and [direct observations](review/animation.json) | Controls under load and isolated runs. Display hardware was unavailable. |
| [Windows](review/windows.json) and [workflow inventory](review/ci.json) | Actual hosted CPU sessions, backend, comparison controls and delivery jobs. |
| [First Windows attempt](review/windows-first-attempt.json) and [legacy controls](review/earlier-controls.json) and [matched modes](review/legacy-scoped.json) | Allocation status timeout under eight threads, earlier recall timeout and the controlled two-subject check on the packaged runtime. |
| [Regression](review/regression.json) and [earlier workflow inventory](review/earlier-ci.json) | Tests, skips and the previous corrective package. |
| [Verified delivery](review/delivery.json), [live archive differences](review/live-diff.json) | Final application and legacy bridge, platform checks and stock rollback. Public application stays unchanged. |

## Earlier comparison and shared speech evidence

The initial comparison used [the first corrected implementation](https://github.com/BitsTested/Mia/commit/5a797d97337571451c8561685d13fb52ffcec5cf) on `mia/095-performance-recovery`. Keep the feature freeze. The only owner measurements are [selected counters](physical-counters.json) from the published version. No owner profile, transcript, recording, installation path or raw diagnostic is included.

| Evidence | Scope |
| --- | --- |
| [Windows CPU examination](windows.json) | Initial 5a797d9 archive. Matched against the previous release bank and assessed by turn. |
| [Hosted conversations](hosted-turns.json) | Released code, an earlier prototype and the packaged candidate. Full answers, transport failures, inference and runner counters. |
| [Request construction](prompt-audit.json) and [fixture](prompt-audit.py.txt) | Same synthetic profile and resident 2,048 context. Run the fixture with the tested source on PYTHONPATH. Its HTTP transport is a stub. |
| [Existing route controls](payload-controls.json) | Output of qa/095/inspect_routes.py on both versions. |
| [Allocation probes](allocation.json) | One-token CPU and Mesa software Vulkan requests. The first four-layer request failed. |
| [Speech pipeline](voice-pipeline.json) | Same prerecorded English, Venezuelan Spanish, English inputs through the two application versions. Real generation and synthesized WAVs. Playback sink substituted. |
| [Voice worker](voice-worker.json) and [discarded experiments](voice-experiments.json) | Dora, Claude, resampling, cold and warm traces. Experimental graph settings were excluded. |
| [Short-clip challenge](asr-short.json), [speech controls](asr-controls.json), [GitHub speech exam](speech-ci.json) | Recognition failures are included. Scores are separate for synthetic, selected difficult clips and native read speech. |
| [Offline endurance](endurance.json) | qa/095/endurance.py using real isolated SQLite profiles and synthetic capture and transport. |
| [Desktop smoke](native-desktop.txt), [regressions](regression.json) | Linux native Tk under Xvfb and Windows job excerpts, including the first candidate's failed continuation test. |
| [Live package comparison](live-diff.json), [controlled delivery](package.json) | SHA-256, Git projection, CPU and speech dependencies handled by existing installer, synthetic upgrade and restore scope. |

## Reproduction notes

- Use a disposable profile with the pinned Qwen manifest, one dedicated offline Ollama 0.15.6 server, no other resident model and one request at a time. Never unload an externally managed model. The two hosted vCPUs were also used for the runner. The reported machine identity, power, RAM, Vulkan discovery and CPU slot constraints supplied to the policy were fixtures. The runner, its log and its own allocation measurements were real. Use the physical counter values from the first and second turn respectively, with two engine CPU slots in this comparison.
- Seed the profile using the eight facts, knowledge row, goal and feedback in the fixture. Clear the session, start from an unloaded model for each session, then use the English, Spanish or mixed sequence in the hosted conversation file with DesktopSession.respond and the recorded language. Use the ordinary streaming desktop configuration. Time until the complete validated text returns. Record starts from the dedicated server log and actual placement from /api/ps. A timeout notice is never a generated answer. The log's remaining count is distinct from the larger API prompt counter.
- The microphone timing control uses three seconds of deterministic mono float32 at 48 kHz, split into 15 equal reads. It measures preprocessing after capture with NumPy already imported. The speech pipeline resamples the reference clips to 48 kHz before measurement. An immediate synthetic review approves only normalized matching words. Keep the playback sink separate from first audible output.
- Multilingual Whisper base uses the [pinned checkpoint and word scorer](../../../../qa/1ef7/asr.py). For short clips synthesize the reference with eSpeak NG at the recorded words per minute and voice. Feed the same 16 kHz buffer to DesktopSession.listen in automatic language mode with the specified prior language and a pending review. Use a fresh review on each clip. A refusal counts all reference words as missing. Word edits include insertions and can exceed the reference length. A digit can be correct in meaning and score as different from a spelled number.
- The seven existing [OpenSLR 75](https://www.openslr.org/75/) female read-speech references and transcript derivatives are © Google Inc., 2018–2019 under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). Guevara-Rukoz et al., [LREC 2020](https://aclanthology.org/2020.lrec-1.801/). Derived material consists of local decoding, normalization and scoring. No original audio is redistributed.
- Medians use the mean of the middle pair for even samples. P95 uses nearest rank. Small groups quantify these executions only. Preserve failures, skips and blocked audio in any follow-up analysis.
