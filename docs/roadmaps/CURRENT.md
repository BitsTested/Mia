# MIA current development roadmap
Last synchronized: 2026-12-05. Active branch: `mia/0.8.5-updater-reliability`. Installed owner build: 0.8.4 (reported). 0.8.5 is an unpublished development candidate.

Milestone 3D.1 code is submitted from `mia/3d1-neural-speech-cancellation` for independent review against the active development branch. Recheck the branch tip and CI before another increment. [3D.1 code checkpoint](https://github.com/BitsTested/Mia/commit/2484c0c9ae6231666b93926eec8bc9736d2d012b)

| Milestone | State |
|---|---|
| 1 Automatic updater | Implemented; real 0.8.4-to-0.8.5 update not verified |
| 2 Identity and persistent memory | Automated regression passed; physical acceptance pending |
| 3A Lean cognition | Implemented, experimental |
| 3B Deterministic acceleration | 100/100 synthetic Windows recall tests; zero neural calls |
| 3C Retention and prompt caching | Regression passed; real cache reuse unverified |
| 3D Concurrent text/audio | Independently reviewed; conditionally approved |
| 3D.1 Sequential speech cancellation | Implemented and regression-tested locally. ChatGPT review pending |
| 3E Vulkan and resource management | Next engineering assignment after 3D.1 review and director approval |
| 3F Integrated software validation | Pending |
| 3G Physical Ally acceptance | Pending; owner testing deferred until this gate |
| 4 Contextual reasoning accuracy | Pending |
| 5 Device, clock and calendar awareness | Pending |
| 6 Integrated regression | Pending |
| 7 Physical acceptance and release | Pending |

## Submitted for independent review — 3D.1

Codex corrected Stop talking during conventional synthesis in `mia_neural_voice.py` and kept the warm-only overlap limit explicit in `mia_desktop_session.py`. The regressions in `tests/test_neural_voice.py` cover real child cleanup, the next reply across cold, warm, and standalone rendering, and cancellation at asset verification, waveform analysis, and playback readiness. `evaluate_desktop.py` exercises concurrent and sequential paths, including synthesis failures. The latest checkpoint passed 326 local Python 3.12 tests with one Windows-only skip, the full Linux native desktop smoke suite with synthetic speech, 11 browser checks, and 33/33 deterministic assessment cases.

The earlier 3D.1 synthesis-child checkpoint passed Windows and Linux desktop CI, both OS proxies, and actual Dora and Claude synthesis on Windows CI. Live recognition and inference quality gates remain open. The director will notify ChatGPT when the latest checkpoint is ready for independent review. [Pull request #15](https://github.com/BitsTested/Mia/pull/15) · [Latest desktop CI](https://github.com/BitsTested/Mia/actions/runs/47577492753) · [Latest voice CI](https://github.com/BitsTested/Mia/actions/runs/47577492606)

## Next engineering assignment — 3E

After ChatGPT reviews 3D.1 and the director approves progression, evaluate Vulkan acceleration, CPU/GPU workload distribution, shared-memory pressure, and battery-powered performance. Keep CPU fallback and external Ollama ownership boundaries. Run integrated software validation in 3F and reserve owner testing on the physical Ally for 3G.

## Evidence and open gates
- [3D cognitive](https://github.com/BitsTested/Mia/actions/runs/47572499894): 322 pass, 1 platform-specific skip; 11 browser checks.
- [3D desktop](https://github.com/BitsTested/Mia/actions/runs/47572499919): Windows and Linux passed; simulated updater/rollback.
- [Actual voice synthesis](https://github.com/BitsTested/Mia/actions/runs/47572499855): passed; audible quality and accent unverified.
- [Live speech baseline](https://github.com/BitsTested/Mia/actions/runs/47572499886): failed, including Spanish recognition; regional slang and mixed speech remain weak.
- [Handheld](https://github.com/BitsTested/Mia/actions/runs/47572499911): OS proxies passed; live inference quality failures remain; inspect latest results.
- 3D synthetic median total playback 321.510 ms sequential vs 242.229 ms concurrent; first audio prepared 206.150 vs 84.020 ms. These are simulated timings, not physical Ally speedups.
- 3D overlap currently requires external power, a warm voice and >=6 GiB free RAM; battery sequential fallback. Investigate safe battery-compatible settings at 3E. Vulkan support exists but real GPU use is unverified.
- Preserve user-approved art: 0.8.5 cognition/software, 0.8.6 visual QA (natural front/rear gait, shoulder lateral raise as canonical reference). Reassess odd/even convention after 0.8.6. Do not publish before owner approval and acceptance.
