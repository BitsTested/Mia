# MIA current development roadmap
Last synchronized: 2026-12-05. Active branch: `mia/0.8.5-updater-reliability`. Installed owner build: 0.8.4 (reported). 0.8.5 is an unpublished development candidate.

Milestone 3D.1 code is submitted from `mia/3d1-neural-speech-cancellation` for independent review against the active development branch. Recheck the branch tip and CI before another increment. [3D.1 code checkpoint](https://github.com/BitsTested/Mia/commit/9270677a0a1c0f6ca288c8c0b7f166117d40226e)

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

Codex corrected Stop talking during conventional synthesis in `mia_neural_voice.py` and kept the warm-only overlap limit explicit in `mia_desktop_session.py`. The regression in `tests/test_neural_voice.py` uses real child processes and synthetic PCM to verify cancellation, cleanup, and the next reply across cold, warm, and standalone rendering. `evaluate_desktop.py` exercises concurrent and sequential paths, including synthesis failures. Local Python 3.12 passed 323 tests with one Windows-only skip. The full Linux native smoke suite passed with synthetic speech, browser cognition passed 11 checks, and the deterministic assessment passed 33/33.

The 3D.1 checkpoints passed pull-request cognitive CI, the Windows Python 3.12 full offline regression step, Linux desktop CI, and actual Dora and Claude synthesis on Windows CI. The Windows desktop job was running at this checkpoint. [Pull request #15](https://github.com/BitsTested/Mia/pull/15) · [Windows regression step](https://github.com/BitsTested/Mia/actions/runs/47576288883/job/145850242235) · [Voice synthesis](https://github.com/BitsTested/Mia/actions/runs/47576288787) · [Desktop CI](https://github.com/BitsTested/Mia/actions/runs/47576288902)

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
