# MIA development handoff — 2026-12-05

The active development branch is `mia/0.8.5-updater-reliability`. Milestone 3D.1 is submitted for independent review from `mia/3d1-neural-speech-cancellation`. Its latest code checkpoint is `2484c0c9ae6231666b93926eec8bc9736d2d012b`. [PR #15](https://github.com/BitsTested/Mia/pull/15) · [Current roadmap](roadmaps/CURRENT.md) · [Word handoff](MIA_Development_Handoff_0.8.5.docx)

## Scope (director decision)
- 0.8.5: cognitive repair, lean performance, durable memory, updater reliability. Freeze approved animation assets.
- 0.8.6: visual QA, complete natural front/rear walking cycles without mirroring, reconcile character scale, face, clothing and shading to the approved shoulder lateral raise. Reassess alternating odd/even release strategy after 0.8.6.
- Preserve private SQLite databases, profile isolation and local models. No user name, birthday or other private data belongs in the public repository.

## Updater
Commits c62d80e and 3fc3fbb select the highest eligible published version across release pages and refresh on button press, then confirm the pinned release. Existing backup, integrity verification, rollback and reopen behavior retained. Discovery errors are logged instead of silently claiming no update. Regression tests f576a42. GitHub release inventory checked: v0.8.3 is the highest published stable; 0.8.4 was manually installed. No 0.8.5 release published.

## Cognition
Commits d6c7018 and 268c741: support explicitly saved names with initials and punctuation and direct natural explicit save commands; resolve identity from active-profile SQLite including legacy rows; preserve compact saved identity evidence in lean context independent of keyword retrieval; report conflicts rather than inventing answers. Tests b2e47e5 cover no-neural identity answers, restart/new chat, lean evidence, and private profile isolation. Existing deterministic routes and explicit consent remain. Actual missing memories cannot be reconstructed from source.

## Verification
- [Cognitive CI 47560548980](https://github.com/BitsTested/Mia/actions/runs/47560548980): passed 314 Python tests and 11 browser checks, including both new identity tests.
- [Prior updater handheld run](https://github.com/BitsTested/Mia/actions/runs/47558944493): both OS proxy suites passed; all four live CPU benchmark variants failed at live quality/latency. Earlier desktop run cancelled.
- [Current desktop](https://github.com/BitsTested/Mia/actions/runs/47560549064) and [handheld](https://github.com/BitsTested/Mia/actions/runs/47560548953) pending at checkpoint.
- Physical Ally acceptance remains unverified.

## Next
1. Complete ChatGPT's independent review of 3D.1 and obtain the director's approval to proceed.
2. In 3E, develop and test Vulkan acceleration, CPU/GPU workload distribution, shared-memory safeguards, and battery-powered performance. In 3F, run integrated software validation, including lean/full accuracy and end-to-end latency.
3. In 3G, run the first physical Ally acceptance. Verify identity, explicit saves, restart and profile isolation, and test release discovery, installation and rollback on the extracted Windows installation. An older 0.8.4 updater may require a manual bootstrap.
4. Reserve animation reconciliation for 0.8.6 and publication for the director's release approval after acceptance.

## Milestone 3 — inference optimization (2026-12-05)
- Prior four-CPU proxy (run 47560548953, job 145800561006): first reply 69.199 s, subsequent median 34.004 s; prompt median 31.921 s and decode 2.111 s; median prompt 954 tokens. Six passes, four failures, three review cases. Not physical Ally measurements.
- Lean system instructions shortened; lean uses native chat layout by default, with explicit legacy fallback. Preserves saved identity and retrieved evidence; full context and model weights unchanged. Explicit standalone translations use dedicated compact native requests without unrelated personal context. Narrow literal/number-only replies use a 48-token cap; detailed output remains unrestricted by this cap.
- Added evaluate_local_routes.py for separately timed deterministic routes and CI comparison of native/legacy lean. Desktop first-visible-reply and audio-ready telemetry covers ordinary and streaming turns; no GPU configuration forced, no voice or animation assets changed.
- [Cognitive run 47569039190](https://github.com/BitsTested/Mia/actions/runs/47569039190) passed 315 Python tests and 11 browser checks before final telemetry changes. [Handheld comparison 47569100550](https://github.com/BitsTested/Mia/actions/runs/47569100550), [desktop 47569164590](https://github.com/BitsTested/Mia/actions/runs/47569164590) and [cognitive 47569164608](https://github.com/BitsTested/Mia/actions/runs/47569164608) queued at checkpoint. No verified live speedup claimed yet.
- Acceptance: verify local recall <0.5 s, basic replies <5 s, moderate reasoning <15 s, transcription <3 s as provisional targets. Measure CPU/GPU/Vulkan placement, warm/cold timings and audio readiness on physical Ally. Lean remains opt-in; retain full fallback. Do not publish 0.8.5 before acceptance.

## Milestone 3C — retention and prefix reuse
- Stable lean native system prefix across subject changes; fresh current-turn identity and memory evidence preserved. Translation glosses moved into current reference section. Track static-prefix reuse opportunity, actual prompt duration and requested retention; do not claim a confirmed KV-cache hit. No response caching.
- Optional adaptive retention: 20m only on verified owned engine, AC and >=6 GiB available RAM; 1m under 3 GiB; otherwise 5m. Preserve startup default. New desktop menu allows adaptive retention, restore and one-shot owned-engine preload; skip busy/stale requests and insufficient or unknown RAM. No external server restart or model download.
- Previous Windows proxy local routes returned 100/100 correct with zero neural calls. Median times were 21.455 ms for identity, 23.153 ms for birthday, 22.290 ms for Spanish identity, and 21.664 ms for saved-memory recall. The 3C cognitive job passed with 322 Python tests collected, one Windows-only test skipped on Linux, and 11 browser checks. A fresh local checkout passed all seven 3C regression tests. Physical Ally warm/cold performance and actual KV-cache reuse remain unverified. [3C cognitive CI](https://github.com/BitsTested/Mia/actions/runs/47570442513)
- At the 3D handoff, both 3C desktop jobs were in progress. The 3C handheld run had passed its Linux OS proxy while the Windows proxy and live benchmarks were still running. [3C desktop CI](https://github.com/BitsTested/Mia/actions/runs/47570442575) · [3C handheld CI](https://github.com/BitsTested/Mia/actions/runs/47570330693)
- Both OS proxies passed in the preceding four-CPU comparison. The five live configurations each failed English and Spanish word problems and the exact acknowledgment check. Full and lean legacy also failed Venezuelan phrasing, and full legacy failed Spanglish number and negation. Reports showed subsequent-turn medians of 30.038–43.441 s and prompt-evaluation medians of 27.161–40.516 s. Keep all configurations experimental pending quality and hardware validation. [Comparison logs and reports](https://github.com/BitsTested/Mia/actions/runs/47569100550)

## Milestone 3D — concurrent text and speech preparation

- The experimental Inference performance toggle overlaps preparation of one stable prose group with streamed neural generation. It requires a warm Dora or Claude process, external power, and at least 6 GiB of available RAM. Short replies, replies with recognized markup, cold voices, battery power, and insufficient or unknown headroom use the sequential path. Deterministic replies bypass the overlap checks.
- The desktop verifies the complete reply, exact prefix boundary and language before playback. During the first group's playback it can prepare the remaining text. Each WAV has its own viseme timeline. Stop talking discards pending audio and retains the complete written reply. A missing first WAV uses the whole-reply path. A missing continuation can speak only the still-unspoken remainder. Uncertain playback is surfaced as a failure and can be replayed manually.
- `/timings` reports first visible Tk text, first usable audio and playback readiness separately from total worker time through playback completion. It also identifies the sequential or concurrent audio path. Windows speech readiness is measured at the call to its existing playback bridge.
- Local Python 3.12 collected 323 regression tests with one Windows-only skip. Browser cognition passed 11 checks and the deterministic assessment passed 33/33 cases. All 100 local-route benchmark responses were correct with zero neural calls and medians of 1.715–2.937 ms on the Linux proxy. The full native Linux smoke test passed with synthetic voices, including the worker's stop, interrupted inference, low RAM, both synthesis failures, uncertain playback, and viseme order checks. The existing updater fixture now tests fresh discovery on each click and stubs the confirmation and error dialogs. The suite also verified simulated rollback with memory intact.
- Run `python evaluate_desktop.py --speech-overlap` to reproduce the synthetic A/B. The same streamed reply was used with and without speech preparation overlap, five trials each.

  | Median, ms | Sequential | Concurrent |
  | --- | ---: | ---: |
  | First worker-queued text | 3.244 | 2.843 |
  | First prepared audio | 206.150 | 84.020 |
  | First playback readiness | 206.150 | 127.485 |
  | Total through playback | 321.510 | 242.229 |

  Text source, synthesis time and playback time were simulated. Live latency, audible playback, pronunciation at the split and CPU/RAM impact still need physical Ally measurements.

- ChatGPT conditionally approved 3D and requested the conventional synthesis cancellation correction below. At 3G, compare matched warm Dora and Claude trials with the toggle off and on, verify audible ordering, lip sync and Stop talking, and confirm safe behavior at 15 W on battery. The director deferred physical Ally testing until 3G. Milestone 4 follows the software performance work.

## Milestone 3D.1 — cancel conventional neural synthesis

- Stop talking now terminates and reaps the active MIA voice child while it is synthesizing through the cold desktop path, warm desktop path, or standalone renderer. Intentional cancellation keeps the written reply and suppresses automated fallback, wave caching, and viseme events for the interrupted utterance. The next reply can start a fresh child. The stream experiment continues to require an already loaded voice when preparing audio during inference.
- The latest checkpoint also checks for Stop talking between blocks of model verification, including verification of the Claude backup, and between windows of WAV analysis. Playback checks the stop signal again after the readiness callback. Uninterrupted requests still complete asset verification before rendering.
- A regression using real subprocesses and synthetic PCM reproduced the wait on all three conventional routes before the fix. The same test now verifies that synthesis exits before finishing, playback and fallback stay idle, the replay cache is preserved, and the next reply plays. The 3D overlap cases passed again, including first-chunk and continuation failures.
- The latest checkpoint passed 326 local Python 3.12 tests with one Windows-only skip. The three new preparation tests reproduced the earlier behavior and then passed, including both Dora and Claude verification cases. The full Linux native desktop smoke suite passed with synthetic speech. Browser cognition passed 11 checks, the deterministic assessment passed 33/33, and Linux recall returned 100/100 correct with zero neural calls. [Current cognitive CI](https://github.com/BitsTested/Mia/actions/runs/47577497537) · [Current desktop CI](https://github.com/BitsTested/Mia/actions/runs/47577492753) · [Current voice CI](https://github.com/BitsTested/Mia/actions/runs/47577492606)
- The earlier 3D.1 synthesis-child checkpoint passed Windows and Linux desktop CI, both Python 3.12 OS proxies, and Windows CI synthesis with actual Dora and Claude models. The live transcription run failed its synthetic bilingual cases and live inference quality failures remain open. [Desktop CI](https://github.com/BitsTested/Mia/actions/runs/47576288902) · [Actual voice synthesis](https://github.com/BitsTested/Mia/actions/runs/47576288787) · [Live speech](https://github.com/BitsTested/Mia/actions/runs/47576288896) · [Handheld CI](https://github.com/BitsTested/Mia/actions/runs/47576288883)
- Submit this checkpoint to ChatGPT for independent review. The next engineering assignment is 3E, with physical Ally acceptance scheduled for 3G.
