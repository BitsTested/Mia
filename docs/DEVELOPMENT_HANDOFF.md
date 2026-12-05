# MIA development handoff — 2026-12-05

Start here after a conversation expires. The working branch is `mia/0.8.5-updater-reliability` and the milestone 3D code checkpoint is `ce96a57d468577b51446310b4f92f7758c5c1620`. [Word handoff](MIA_Development_Handoff_0.8.5.docx)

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
1. Test identity and explicit saves on the Ally, restart and switch profiles; verify existing saved records are retained, with no hardcoded personal data.
2. Compare lean/full live accuracy and end-to-end latency. Do not confuse deterministic routing tests with live neural performance or GPU measurements.
3. Verify release discovery, install, restart and rollback on the extracted Windows installation. If the old 0.8.4 updater fails, a manual bootstrap may be required.
4. Keep 0.8.5 unreleased until acceptance; defer animations to 0.8.6.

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

- Check the latest GitHub branch and CI before the next increment. ChatGPT independently reviews the architecture and benchmarks from that history. On the Ally, compare matched warm Dora and Claude trials with the toggle off and on, verify audible ordering, lip sync and Stop talking, and confirm sequential fallback at 15 W on battery. Then proceed to 3E hardware acceleration and resource management, 3F integrated validation, and 3G human acceptance. Milestone 4 follows the software performance work. GitHub still lists v0.8.3 as the newest published stable release.
