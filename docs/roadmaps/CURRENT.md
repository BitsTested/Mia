# MIA current development roadmap
Last synchronized: 2026-12-05. Active branch: `mia/0.8.5-updater-reliability`. Installed owner build: 0.8.4 (reported). 0.8.5 is an unpublished development candidate.

Milestone 3D.1 independently approved and merged via PR #15 at `4d05a598751002f5184e0d79ea8433a9834d22a0`. 3E implementation submitted to independent management review via PR #16; no release or 3F authorization.

| Milestone | State |
|---|---|
| 1 Automatic updater | Implemented; real 0.8.4-to-0.8.5 update not verified |
| 2 Identity and persistent memory | Automated regression passed; physical acceptance pending |
| 3A Lean cognition | Implemented, experimental |
| 3B Deterministic acceleration | 100/100 synthetic Windows recall tests; zero neural calls |
| 3C Retention and prompt caching | Regression passed; real cache reuse unverified |
| 3D Concurrent text/audio | Independently reviewed; conditionally approved |
| 3D.1 Sequential speech cancellation | Independent review passed; merged; cognitive/desktop/voice passed; live quality failures open |
| 3E Vulkan and resource management | Implemented on isolated branch; independent review pending; experimental only |
| 3F Integrated software validation | Pending |
| 3G Physical Ally acceptance | Pending; owner testing deferred until this gate |
| 4 Contextual reasoning accuracy | Pending |
| 5 Device, clock and calendar awareness | Pending |
| 6 Integrated regression | Pending |
| 7 Physical acceptance and release | Pending |

## Integrated — 3D.1

Codex corrected Stop talking during conventional synthesis in `mia_neural_voice.py` and kept the warm-only overlap limit explicit in `mia_desktop_session.py`. The regressions in `tests/test_neural_voice.py` cover real child cleanup, the next reply across cold, warm, and standalone rendering, and cancellation at asset verification, waveform analysis, and playback readiness. `evaluate_desktop.py` exercises concurrent and sequential paths, including synthesis failures. The latest checkpoint passed 326 local Python 3.12 tests with one Windows-only skip, the full Linux native desktop smoke suite with synthetic speech, 11 browser checks, and 33/33 deterministic assessment cases.

The earlier 3D.1 synthesis-child checkpoint passed Windows and Linux desktop CI, both OS proxies, and actual Dora and Claude synthesis on Windows CI. Live recognition and inference quality gates remain open. Independent management approval was received and the authorized merge completed. [Pull request #15](https://github.com/BitsTested/Mia/pull/15) · [Latest desktop CI](https://github.com/BitsTested/Mia/actions/runs/47577492753) · [Latest voice CI](https://github.com/BitsTested/Mia/actions/runs/47577492606)

## Submitted for independent management review — 3E

3E implementation is submitted in [PR #16](https://github.com/BitsTested/Mia/pull/16), branch `mia/3e-hardware-resources`, code checkpoint `667582650b8eb661d506752aa7e91ab7330c0197` (initial `3e2f6de164c4def4bc21e186aeb3d2abbb87c526`). Explicit Z2 A hardware preset uses 8192 context, four inference threads and CPU-only or up to 16 observed Vulkan layers; unknown evidence leaves configuration unchanged. Verified owned-runner evidence, model allocation and retention expiry are reported separately from requested options. Preload rechecks resource/ownership conditions; explicit comparison stops below 3 GiB free RAM. Opt-in battery overlap requires a warm voice, verified owned AMD Vulkan runner, positive allocation, one resident model, matching 1–4 threads, >=6 GiB available RAM and >=40% battery. Resource loss cancels a draft; default battery path remains sequential. Comparison reports prompt/decode durations and rates, load duration, HTTP first text, sample counts and requested settings. Existing CPU recovery, external Ollama ownership, models, approved art and database schemas unchanged.

The thresholds are experimental engineering decisions, not measured safe limits. No physical GPU use, latency improvement, cache hit, 15 W thermal/power stability, or real device cancellation latency is established. The bounded socket timeout is not an end-to-end deadline. Local checkout was unavailable; GitHub-hosted tests were used. Stop at independent management review; do not merge PR #16 or advance to 3F until reviewed and relevant CI assessed. Physical acceptance remains 3G. Do not publish 0.8.5.

## Integrated and candidate CI snapshot

Integrated 3D.1: [cognitive](https://github.com/BitsTested/Mia/actions/runs/47578828392) 326 passed, 1 skipped, 11 browser checks; [desktop](https://github.com/BitsTested/Mia/actions/runs/47578828394) Windows/Linux passed; [actual voice](https://github.com/BitsTested/Mia/actions/runs/47578828490) passed; [live speech](https://github.com/BitsTested/Mia/actions/runs/47578828454) failed; [handheld](https://github.com/BitsTested/Mia/actions/runs/47578828374) both OS proxies passed, three of five live CPU profiles failed, two pending at snapshot.

3E final code: [cognitive](https://github.com/BitsTested/Mia/actions/runs/47579465653) 334 passed, 1 platform skip (335 collected, twice), 11 browser checks; all eight additional regression tests passed. [Desktop](https://github.com/BitsTested/Mia/actions/runs/47579465728) Linux passed, Windows pending; managed-runtime optional job skipped. [Actual voice](https://github.com/BitsTested/Mia/actions/runs/47579465682) passed. [Live speech](https://github.com/BitsTested/Mia/actions/runs/47579465673) failed. [Handheld](https://github.com/BitsTested/Mia/actions/runs/47579465715) Deck OS proxy passed; Ally OS proxy and five CPU profiles pending at snapshot. Check live runs before approval.

## Evidence and open gates
- [3D cognitive](https://github.com/BitsTested/Mia/actions/runs/47572499894): 322 pass, 1 platform-specific skip; 11 browser checks.
- [3D desktop](https://github.com/BitsTested/Mia/actions/runs/47572499919): Windows and Linux passed; simulated updater/rollback.
- [Actual voice synthesis](https://github.com/BitsTested/Mia/actions/runs/47572499855): passed; audible quality and accent unverified.
- [Live speech baseline](https://github.com/BitsTested/Mia/actions/runs/47572499886): failed, including Spanish recognition; regional slang and mixed speech remain weak.
- [Handheld](https://github.com/BitsTested/Mia/actions/runs/47572499911): OS proxies passed; live inference quality failures remain; inspect latest results.
- 3D synthetic median total playback 321.510 ms sequential vs 242.229 ms concurrent; first audio prepared 206.150 vs 84.020 ms. These are simulated timings, not physical Ally speedups.
- 3D default overlap requires external power, a warm voice and >=6 GiB free RAM; battery sequential fallback. 3E adds a separate experimental battery opt-in. Vulkan support exists but real GPU use is unverified.
- Preserve user-approved art: 0.8.5 cognition/software, 0.8.6 visual QA (natural front/rear gait, shoulder lateral raise as canonical reference). Reassess odd/even convention after 0.8.6. Do not publish before owner approval and acceptance.
