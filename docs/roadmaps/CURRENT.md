# MIA current development roadmap
Last synchronized: 2026-12-05. Active branch: `mia/0.8.5-updater-reliability`. Installed owner build: 0.8.4 (reported). 0.8.5 is an unpublished development candidate.

Milestone 3D.1 independently approved and merged via PR #15 at `4d05a598751002f5184e0d79ea8433a9834d22a0`. 3E and 3E.1 independently approved and merged via PR #16 at `a48445bdcdc38c7c7909b8e98e778384339bf7d8`. 3F conditionally approved; 3F.1 verified migration bridge submitted for independent corrective review. No 3G or release authorization.

| Milestone | State |
|---|---|
| 1 Automatic updater | Implemented; real 0.8.4-to-0.8.5 update not verified |
| 2 Identity and persistent memory | Automated regression passed; physical acceptance pending |
| 3A Lean cognition | Implemented, experimental |
| 3B Deterministic acceleration | 100/100 synthetic Windows recall tests; zero neural calls |
| 3C Retention and prompt caching | Regression passed; real cache reuse unverified |
| 3D Concurrent text/audio | Independently reviewed; conditionally approved |
| 3D.1 Sequential speech cancellation | Independent review passed; merged; cognitive/desktop/voice passed; live quality failures open |
| 3E Vulkan and resource management | Independently approved; integrated; experimental only |
| 3E.1 Targeted resource corrections | Independently approved and integrated |
| 3F Integrated software validation | Conditionally approved; 3F.1 review required; live quality gates failed |
| 3F.1 Verified 0.8.4 migration bridge | Windows bridge passed; corrective review pending |
| 3G Physical Ally acceptance | Blocked; owner testing deferred |
| 4 Contextual reasoning accuracy | Pending; live recall/reasoning and speech remediation recommended before final acceptance |
| 5 Device, clock and calendar awareness | Pending |
| 6 Integrated regression | Pending |
| 7 Physical acceptance and release | Pending |

## Integrated — 3D.1

Codex corrected Stop talking during conventional synthesis in `mia_neural_voice.py` and kept the warm-only overlap limit explicit in `mia_desktop_session.py`. The regressions in `tests/test_neural_voice.py` cover real child cleanup, the next reply across cold, warm, and standalone rendering, and cancellation at asset verification, waveform analysis, and playback readiness. `evaluate_desktop.py` exercises concurrent and sequential paths, including synthesis failures. The latest checkpoint passed 326 local Python 3.12 tests with one Windows-only skip, the full Linux native desktop smoke suite with synthetic speech, 11 browser checks, and 33/33 deterministic assessment cases.

The earlier 3D.1 synthesis-child checkpoint passed Windows and Linux desktop CI, both OS proxies, and actual Dora and Claude synthesis on Windows CI. Live recognition and inference quality gates remain open. Independent management approval was received and the authorized merge completed. [Pull request #15](https://github.com/BitsTested/Mia/pull/15) · [Latest desktop CI](https://github.com/BitsTested/Mia/actions/runs/47577492753) · [Latest voice CI](https://github.com/BitsTested/Mia/actions/runs/47577492606)

## Historical checkpoint — 3E (now integrated)

3E implementation is submitted in [PR #16](https://github.com/BitsTested/Mia/pull/16), branch `mia/3e-hardware-resources`, code checkpoint `667582650b8eb661d506752aa7e91ab7330c0197` (initial `3e2f6de164c4def4bc21e186aeb3d2abbb87c526`). Explicit Z2 A hardware preset uses 8192 context, four inference threads and CPU-only or up to 16 observed Vulkan layers; unknown evidence leaves configuration unchanged. Verified owned-runner evidence, model allocation and retention expiry are reported separately from requested options. Preload rechecks resource/ownership conditions; explicit comparison stops below 3 GiB free RAM. Opt-in battery overlap requires a warm voice, verified owned AMD Vulkan runner, positive allocation, one resident model, matching 1–4 threads, >=6 GiB available RAM and >=40% battery. Resource loss cancels a draft; default battery path remains sequential. Comparison reports prompt/decode durations and rates, load duration, HTTP first text, sample counts and requested settings. Existing CPU recovery, external Ollama ownership, models, approved art and database schemas unchanged.

The thresholds are experimental engineering decisions, not measured safe limits. No physical GPU use, latency improvement, cache hit, 15 W thermal/power stability, or real device cancellation latency is established. The bounded socket timeout is not an end-to-end deadline. Local checkout was unavailable; GitHub-hosted tests were used. Historical review gate superseded by approval and authorized integration recorded above. Physical acceptance remains 3G. Do not publish 0.8.5.

## Integrated and candidate CI snapshot

Integrated 3D.1: [cognitive](https://github.com/BitsTested/Mia/actions/runs/47578828392) 326 passed, 1 skipped, 11 browser checks; [desktop](https://github.com/BitsTested/Mia/actions/runs/47578828394) Windows/Linux passed; [actual voice](https://github.com/BitsTested/Mia/actions/runs/47578828490) passed; [live speech](https://github.com/BitsTested/Mia/actions/runs/47578828454) failed; [handheld](https://github.com/BitsTested/Mia/actions/runs/47578828374) both OS proxies passed, three of five live CPU profiles failed, two pending at snapshot.

3E final code: [cognitive](https://github.com/BitsTested/Mia/actions/runs/47579465653) 334 passed, 1 platform skip (335 collected, twice), 11 browser checks; all eight additional regression tests passed. [Desktop](https://github.com/BitsTested/Mia/actions/runs/47579465728) Linux passed, Windows pending; managed-runtime optional job skipped. [Actual voice](https://github.com/BitsTested/Mia/actions/runs/47579465682) passed. [Live speech](https://github.com/BitsTested/Mia/actions/runs/47579465673) failed. [Handheld](https://github.com/BitsTested/Mia/actions/runs/47579465715) Deck OS proxy passed; Ally OS proxy and five CPU profiles pending at snapshot. Check live runs before approval.

### 3E.1 corrective gate — submitted for independent review

[Management review](https://github.com/BitsTested/Mia/pull/16#issuecomment-7447273597) conditionally approved 3E and required 3E.1 before integration. Implementation remains in [PR #16](https://github.com/BitsTested/Mia/pull/16), branch `mia/3e-hardware-resources`, corrective code `05622601a0987c609e332aec5b571f8fcb9c1086`.

- Battery admission is revalidated at the beginning and end of every preparation chunk, including continuation. The per-utterance closure latches observed resource rejection; final status is fresh even within the 500 ms polling window. Full evidence is checked only in the preparation path, not synchronously in the stream callback. A bounded caller wait of 500 ms and one in-flight read-only probe prevent a stalled diagnostic from blocking stream consumption or spawning further probes. The 250 ms socket timeout is not a total HTTP deadline; a late read cannot admit the draft. Ownership, process identity, observed runner generation, resident model digest, backend, actual allocation, and matching thread settings must remain consistent. Unknown evidence falls back. Existing full-text, no-duplicate-prefix, tail-only recovery and intentional Stop talking paths retained.
- Explicit comparison and opportunistic preload share a runtime admission gate plus the interactive adapter's engine gate. Busy work is skipped; locks release on errors. The comparison stops before the next trial when RAM is unknown, invalid or below 3 GiB. No additional tuning/default changes; battery overlap remains opt-in/off by default, existing CPU fallback and external Ollama boundaries retained.
- Ten new focused tests cover stale evidence between chunks, final checks and latching, nonblocking stream consumption, single-flight bounded diagnostic wait, runner reload during a probe, unknown RAM, and contention in both directions across adapters. Existing known-RAM fixtures were updated to represent valid admission; existing assertions retained.
- The original 3E final CI subsequently completed with Windows/Linux desktop, both OS proxies and actual voice synthesis passed; all five live CPU quality profiles failed, as did live recognition. Integrated 3D.1 also had all five live CPU profiles fail.

3E.1 code CI: [push cognitive](https://github.com/BitsTested/Mia/actions/runs/47580615530) and [PR cognitive](https://github.com/BitsTested/Mia/actions/runs/47580619461) both passed: 345 collected, 344 passed and one Linux/Windows-only skip, twice per workflow; 11 browser checks; all ten added corrective tests passed. [Desktop](https://github.com/BitsTested/Mia/actions/runs/47580615586): Linux success, Windows in_progress; optional managed-runtime job skipped. [Handheld](https://github.com/BitsTested/Mia/actions/runs/47580615504): Ally OS proxy in_progress, Deck OS proxy success; live CPU profiles 0 passed, 0 failed, 5 pending (compact-context: in_progress; lean-native: in_progress; compact-baseline: in_progress; lean-legacy: in_progress; full-baseline: in_progress). [Actual neural voice](https://github.com/BitsTested/Mia/actions/runs/47580615502): success. [Live recognition](https://github.com/BitsTested/Mia/actions/runs/47580615529): failure. These are a checkpoint snapshot; recheck exact head and CI before independent review.

Historical 3E.1 submission gate superseded by independent management approval and director-authorized integration recorded above. Do not publish 0.8.5 or require physical hardware testing now. Actual Vulkan acceleration, 15 W thermals/RAM/latency, audible interruption and real-device speed remain 3G acceptance. The 500 ms caller wait is an implementation bound, not an end-to-end stop or network-completion guarantee; runner identity is based on observed logs and /api/ps, not OS-level process attestation. Local network checkout unavailable; hosted CI provides software evidence only.

## 3F integrated validation — submitted for independent review

3E/3E.1 approved by [management](https://github.com/BitsTested/Mia/pull/16#issuecomment-7447402055), director authorized and PR #16 integrated at `a48445bdcdc38c7c7909b8e98e778384339bf7d8`. 3F isolated branch `mia/3f-integrated-validation`, code `5654b5c28523404a67aa6b9f0407d441ead08a9b`. [Detailed validation evidence](3F_VALIDATION.md) and [draft physical protocol](3G_HARDWARE_ACCEPTANCE.md).

Foreground startup work now takes priority over an undispatched opt-in preload (one-second grace plus recheck); explicit preload still available and already-dispatched preload remains non-preemptible. Added engine lock-wait and preload elapsed metrics, integrated battery tail fallback and synthetic latency regression. First 3F code cognitive 347/348 (one platform skip), 11 browser checks, Linux desktop passed; integrated 3E/3E.1 344/345, Windows/Linux desktop, both OS proxies and actual synthesis passed. Live recognition failed; earlier live CPU quality profiles all failed, with arithmetic/instruction-following and regional language issues; integrated lean-native failed. Recheck all final code CI, live memory and migration gate. Exact 0.8.4 same-version source migration test added; real 0.8.5 stable update unavailable (published stable v0.8.3, source version 0.8.4). No defaults, model, art or schemas changed.

Do not integrate 3F, begin physical testing or publish 0.8.5 until independent review and director authorization. Pending/failed relevant gates remain blockers. See detailed evidence for specific run IDs, metrics, limitations and reproducible hardware plan.

### 3F final-code evidence update — release blockers confirmed

Final code `5654b5c28523404a67aa6b9f0407d441ead08a9b` [cognitive CI 47581958701](https://github.com/BitsTested/Mia/actions/runs/47581958701) passed 347/348 (one platform skip, twice), 11 browser checks. Production follow-up `b75d2c6269770d3d1b15a94d6fdc7a3f3b33a39c` [desktop 47581763548](https://github.com/BitsTested/Mia/actions/runs/47581763548) passed Windows/Linux; [handheld 47581763392](https://github.com/BitsTested/Mia/actions/runs/47581763392) both OS proxies passed; five live profiles pending. Final code differs from that follow-up only by migration evaluator/workflow. Integrated [live CPU run 47581423344](https://github.com/BitsTested/Mia/actions/runs/47581423344) completed: all five profiles failed. [Memory stress 47581647705](https://github.com/BitsTested/Mia/actions/runs/47581647705) Windows offline passed, compact and lean live recall pending. Live recognition failure remains.

**Exact 0.8.4 migration gate failed:** [47581958801](https://github.com/BitsTested/Mia/actions/runs/47581958801) ran the unmodified 0.8.4 planner and confirmed safe refusal: `.github/workflows/handheld.yml` conflicts with an unmanaged local file. Both archive trees verified; original source and synthetic private data unchanged at refusal. Separately, a CI-only manifest derived from the untouched verified 0.8.4 tree enabled same-version source replacement; profile isolation, saved language/voice, cache marker preservation, exact baseline source restoration and rollback all passed. This is not authorization to create manifests from arbitrary user files or proof of actual 0.8.5 stable update. Need a separately reviewed exact-tree migration/bootstrapping path for unmanifested installations; preserve collision protection. Do not require owner hardware to reproduce this issue or publish 0.8.5 to bypass it. No new stable version exists; release remains blocked.

Review submission: [PR #17](https://github.com/BitsTested/Mia/pull/17), no merge or 3G authorization. Recheck final PR CI and pending live quality gates; no completed software acceptance or release readiness claimed.

## 3F.1 — Verified 0.8.4 migration bridge (submitted for independent review)

[Management review](https://github.com/BitsTested/Mia/pull/17#issuecomment-7447735347) conditionally approved 3F and required 3F.1. Implementation remains in [PR #17](https://github.com/BitsTested/Mia/pull/17), branch `mia/3f-integrated-validation`, code `3c00d4d2afc515f434b17ce1a16ccce4ea202027`. [Bridge procedure and acceptance record](3F1_MIGRATION_BRIDGE.md).

Exact 0.8.4 baseline commit `08441afccd627faaa3e6209f36dbea621dd88674`, tree `1274367e4a16bca0838be810cd1c01f12f330ec0`. Separate explicitly authorized external bridge verifies both archives, full original source bytes, candidate identity, running bridge sources, safe paths, and strict incoming collisions; no synthetic installed manifest or fake stable tag. Reuses application/private-home locks, integrity-checked private database snapshots, original metadata transaction and rollback. Recovery verifies exact old/new delta and previous source snapshot hashes before resuming. Repeat verified candidate is a no-op preserving rollback. Existing updater planner and legacy refusal unchanged.

[Final Windows bridge CI 47584188393](https://github.com/BitsTested/Mia/actions/runs/47584188393) **passed**: old collision remains refused; actual bridge invoked from separately tree-verified extracted candidate; 40 changed source files; refused missing authorization, mismatched tree/marker, corrupt archive, unsafe traversal, modified original source (including legacy-owned file), identical incoming unrelated file collision, Windows junction, held desktop lock; abrupt process termination after first live write, retry recovery, repeat, restart, original source/metadata rollback both with and without original commit marker. Synthetic owner, family and GENERAL databases backed up with SQLite quick_check, byte preservation checked across migration and rollback; private profile isolation, GENERAL content, saved voice/language, cache markers and unrelated note verified. Prior 3F legacy evaluator remains unchanged as historical failure; new actual bridge acceptance workflow passes independently. Initial new fixture failure was lazy GENERAL DB creation, corrected by explicitly populating a shared synthetic fact; not a relaxed assertion.

[Final code cognitive CI 47584188385](https://github.com/BitsTested/Mia/actions/runs/47584188385): 351 collected, 350 passed, one platform skip, twice; 11 browser checks, three new focused planner/recovery tests. Other exact-code CI snapshot: [47584188436](https://github.com/BitsTested/Mia/actions/runs/47584188436) windows = in_progress; desktop = success; managed-runtime = skipped. [47584188397](https://github.com/BitsTested/Mia/actions/runs/47584188397) Four-core CPU proxy — compact-context = in_progress; Four-core CPU proxy — compact-baseline = in_progress; Four-core CPU proxy — lean-native = in_progress; Steam Deck OS proxy / Python 3.12 = success; Four-core CPU proxy — lean-legacy = in_progress; Ally Z2 A OS proxy / Python 3.12 = in_progress; Four-core CPU proxy — full-baseline = in_progress. Recheck final head and all pending workflows before review.

No release, model/art/database schema or performance default changes. Same-version 0.8.4 development migration only, not actual 0.8.5 stable discovery. The candidate code must be obtained and independently verified before executing; runtime self-check cannot authenticate already executing code. Bridge is a separate authorized developer/maintenance procedure, not a new ordinary UI workflow. Local DNS checkout unavailable; hosted CI evidence. Cooperative locks do not protect against unrelated processes deliberately changing files concurrently. Refuse modified/missing original source rather than force adoption. Actual owner installation identity still unverified. No 3G authorization or 0.8.5 publication; independent corrective review required.

### Completed live quality evidence — all relevant failures remain open

[3F live inference 47581763392](https://github.com/BitsTested/Mia/actions/runs/47581763392) completed: all five profiles failed; both OS proxies passed. Each profile has ten graded cases plus three manual review cases; no grading changes.

| Profile | Pass/fail/review | Subsequent median wall / first HTTP text / prompt evaluation / decode (seconds) |
|---|---|---|
| Full baseline | 5/5/3 | 55.056 / 51.780 / 51.566 / 2.035 |
| Compact baseline | 7/3/3 | 63.831 / 60.303 / 60.037 / 1.872 |
| Compact context | 7/3/3 | 55.241 / 52.424 / 52.165 / 1.454 |
| Lean legacy | 6/4/3 | 28.636 / 26.062 / 25.933 / 1.498 |
| Lean native | 7/3/3 | 42.340 / 38.397 / 38.158 / 2.339 |

Repeated English number-only and Spanish arithmetic failures and exact session-context setup failure occur in every profile. Legacy profiles also fail regional translation; full baseline also fails mixed-language negation/number. Model load medians 0.190–0.244 s, minimum sampled host available RAM approximately 10.58–11.16 GiB (not physical device RAM). Hosted CPU proxy only, no demonstrated physical speedup or Vulkan acceleration.

[3F live memory 47581647705](https://github.com/BitsTested/Mia/actions/runs/47581647705) completed: compact **15/16**, lean **9/16**, both failed unchanged acceptance; Windows offline memory stress passed. Contradictory denial despite correct stored evidence, subject confusion and missing named facts remain live reasoning defects. Actual neural synthesis passed earlier integrated 3E/3E.1, but live recognition remains failed (Spanish noisy/short utterances, regional and mixed-language exploratory weaknesses). Schedule explicitly authorized reasoning/recall and speech-quality remediation at milestone 4 or a dedicated quality checkpoint before final acceptance. No quality failure waived; limited non-release diagnostics require explicit disposition.

## Evidence and open gates
- [3D cognitive](https://github.com/BitsTested/Mia/actions/runs/47572499894): 322 pass, 1 platform-specific skip; 11 browser checks.
- [3D desktop](https://github.com/BitsTested/Mia/actions/runs/47572499919): Windows and Linux passed; simulated updater/rollback.
- [Actual voice synthesis](https://github.com/BitsTested/Mia/actions/runs/47572499855): passed; audible quality and accent unverified.
- [Live speech baseline](https://github.com/BitsTested/Mia/actions/runs/47572499886): failed, including Spanish recognition; regional slang and mixed speech remain weak.
- [Handheld](https://github.com/BitsTested/Mia/actions/runs/47572499911): OS proxies passed; live inference quality failures remain; inspect latest results.
- 3D synthetic median total playback 321.510 ms sequential vs 242.229 ms concurrent; first audio prepared 206.150 vs 84.020 ms. These are simulated timings, not physical Ally speedups.
- 3D default overlap requires external power, a warm voice and >=6 GiB free RAM; battery sequential fallback. 3E adds a separate experimental battery opt-in. Vulkan support exists but real GPU use is unverified.
- Preserve user-approved art: 0.8.5 cognition/software, 0.8.6 visual QA (natural front/rear gait, shoulder lateral raise as canonical reference). Reassess odd/even convention after 0.8.6. Do not publish before owner approval and acceptance.
