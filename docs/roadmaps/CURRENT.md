# MIA current development roadmap
Last synchronized: 2026-12-05. Active branch: `mia/0.8.5-updater-reliability`. Installed owner build: 0.8.4 (reported). 0.8.5 is an unpublished development candidate.

Code checkpoint: [ce96a57](https://github.com/BitsTested/Mia/commit/ce96a57d468577b51446310b4f92f7758c5c1620). Codex documentation checkpoint: [46032bb](https://github.com/BitsTested/Mia/commit/46032bb1cd8e75471069acdb4ab454c14cee3605). Always recheck live branch tip and CI before beginning.

| Milestone | State |
|---|---|
| 1 Automatic updater | Implemented; real 0.8.4-to-0.8.5 update not verified |
| 2 Identity and persistent memory | Automated regression passed; physical acceptance pending |
| 3A Lean cognition | Implemented, experimental |
| 3B Deterministic acceleration | 100/100 synthetic Windows recall tests; zero neural calls |
| 3C Retention and prompt caching | Regression passed; real cache reuse unverified |
| 3D Concurrent text/audio | Independently reviewed; conditionally approved |
| 3D.1 Sequential speech cancellation | Next corrective assignment; Codex implements, ChatGPT reviews |
| 3E Vulkan and resource management | Pending |
| 3F Integrated software validation | Pending |
| 3G Physical Ally acceptance | Pending; owner testing deferred until this gate |
| 4 Contextual reasoning accuracy | Pending |
| 5 Device, clock and calendar awareness | Pending |
| 6 Integrated regression | Pending |
| 7 Physical acceptance and release | Pending |

## Active Codex assignment — 3D.1
Review `mia_neural_voice.py`, `mia_desktop_session.py`, `mia_desktop.pyw`, and speech/desktop tests. Make ordinary and cold neural synthesis cancellation responsive; preserve completed written reply, prevent duplicate playback or automatic voice fallback after intentional stop, handle cleanup safely. Regression-test both concurrent and sequential paths including synthesis failures. Commit the correction and report exact test counts and failures; update this roadmap and both handoffs at the milestone checkpoint. Submit to ChatGPT for independent review before proceeding to 3E. Confirm current branch first; no changes to approved art, underlying model weights or private databases. No publication.

## Evidence and open gates
- [3D cognitive](https://github.com/BitsTested/Mia/actions/runs/47572499894): 322 pass, 1 platform-specific skip; 11 browser checks.
- [3D desktop](https://github.com/BitsTested/Mia/actions/runs/47572499919): Windows and Linux passed; simulated updater/rollback.
- [Actual voice synthesis](https://github.com/BitsTested/Mia/actions/runs/47572499855): passed; audible quality and accent unverified.
- [Live speech baseline](https://github.com/BitsTested/Mia/actions/runs/47572499886): failed, including Spanish recognition; regional slang and mixed speech remain weak.
- [Handheld](https://github.com/BitsTested/Mia/actions/runs/47572499911): OS proxies passed; live inference quality failures remain; inspect latest results.
- 3D synthetic median total playback 321.510 ms sequential vs 242.229 ms concurrent; first audio prepared 206.150 vs 84.020 ms. These are simulated timings, not physical Ally speedups.
- 3D overlap currently requires external power, a warm voice and >=6 GiB free RAM; battery sequential fallback. Investigate safe battery-compatible settings at 3E. Vulkan support exists but real GPU use is unverified.
- Preserve user-approved art: 0.8.5 cognition/software, 0.8.6 visual QA (natural front/rear gait, shoulder lateral raise as canonical reference). Reassess odd/even convention after 0.8.6. Do not publish before owner approval and acceptance.
