# Milestone 3F — Integrated software validation, review submission

## Approved integration
[Management approval](https://github.com/BitsTested/Mia/pull/16#issuecomment-7447402055) reviewed 3E.1 head `fe5319b1eb5e51a9a6a1e571ee529bccff3dc647`. Director authorized integration; PR #16 merged into authoritative branch at `a48445bdcdc38c7c7909b8e98e778384339bf7d8`. 3F review branch `mia/3f-integrated-validation`, code `5654b5c28523404a67aa6b9f0407d441ead08a9b`. No 3F integration or release authorized.

## Scope and findings
- Foreground request now latches before queue dispatch; automatic opt-in startup preload waits one second and checks before acquiring/using optional resources; foreground arrival skips pending startup preload. Explicit preload remains available after foreground rejection. Already-dispatched preload cannot be safely preempted with current protocol; its elapsed time and inference adapter engine-gate wait are now separate diagnostics. Existing resource/ownership checks, fallback, serialization and opt-in thresholds retained. Gate wait metrics included in handheld and GPU report summaries. No new tuning/defaults.
- 3F regression adds three focused tests for foreground-first, late foreground during RAM check, and actual lock contention. Test deliberately holds lock for 120 ms; initial hosted cognitive log measured 120.169/120.184 ms gate wait, 121 ms total; synthetic HTTP reply, not actual model preload. Existing 345 tests retained (348 collected; 347 passed, one platform skip on first code). Existing native desktop synthetic workflow extends real Worker/streamed adapter with battery-tail evidence rejection: complete committed text, prefix once, sequential tail once, no duplicate audio. Other cancellation/ordering/failure/low-RAM paths unchanged. Actual voice synthesis and Windows/Linux desktop passed integrated 3E/3E.1; Windows offline memory stress passed 3F first code. New live memory jobs pending at snapshot.
- Integrated desktop tests also exercise profile/keyboard/preferences, native window and rollback; installed updater regression uses real 0.7.2 archive and 0.7.0 bridge, simulated publication, not actual 0.8.4 -> 0.8.5 update.
- Exact 0.8.4 archive `08441afccd627faaa3e6209f36dbea621dd88674` identified on release branch; actual owner's extracted source identity unverified. Highest stable release is v0.8.3 and candidate version file still 0.8.4. New Windows workflow `evaluate_084_migration.py` verifies both source archive Git trees, runs old unmodified source plan for unmanifested installation, then tests managed same-version replacement from a separately verified manifest fixture and rollback with synthetic profile isolation, preferences, and cache markers. A collision remains a failed gate, not a bypass. Real 0.8.5 stable update unavailable; no version bump or release. New migration CI pending at snapshot.

## CPU proxy evidence (same model, different hosted runners)
Each profile has 10 graded cases and 3 manual-review cases. Values below are subsequent median wall / HTTP first text / prompt-eval seconds; grade is pass/fail, excluding 3 review cases. All prior profiles failed. No actual Ally improvement established.

| Profile | 3D.1 | 3E | 3E.1 |
|---|---|---|---|
| full-baseline | 54.087 / 47.957 / 47.764; 5/5 | 44.287 / 40.037 / 39.828; 5/5 | 27.962 / 25.730 / 25.576; 5/5 |
| compact-baseline | 53.154 / 49.338 / 49.220; 7/3 | 55.582 / 52.660 / 52.409; 7/3 | 61.093 / 57.534 / 57.258; 7/3 |
| compact-context | 30.852 / 29.728 / 29.569; 8/2 | 52.778 / 48.540 / 48.384; 7/3 | 43.906 / 40.924 / 40.713; 7/3 |
| lean-legacy | 36.033 / 33.273 / 33.046; 5/5 | 19.165 / 17.678 / 17.536; 6/4 | 36.520 / 33.755 / 33.552; 5/5 |
| lean-native | 40.978 / 37.639 / 37.386; 7/3 | 41.329 / 37.873 / 37.577; 7/3 | 32.880 / 29.799 / 29.582; 7/3 |

Sources: [3D.1](https://github.com/BitsTested/Mia/actions/runs/47578828374), [3E](https://github.com/BitsTested/Mia/actions/runs/47579465715), [3E.1](https://github.com/BitsTested/Mia/actions/runs/47580615504). Repeated exact number-only English and incorrect Spanish arithmetic, plus session-context exact OK, legacy regional translation and Spanglish verbosity failures. Prompt evaluation dominates warm latency; model-load median 0.132–0.236 s in 3E/3E.1, sampled available host RAM about 10.6–11.2 GiB (host samples, not container peak or handheld shared RAM); no GPU utilization. Cross-run variance prevents ranking or claiming speedup. Integrated 3E/3E.1 lean-native subsequently measured 20.746 s wall, 19.117 s first HTTP text, 18.980 s prompt, 0.139 s load; 7 pass/3 fail/3 review; same failed arithmetic and session context. Other integrated/candidate runs remain subject to completion.

Actual recognition failure on 3E.1: Spanish background noise and short Spanish graded cases failed; mixed-language, Philadelphia slang, Venezuelan vocabulary, code-switch exploratory cases failed. Clean English and quiet English passed existing keyword gates despite "three" mistranscribed as "free"/"brief"; do not widen pass criteria or treat keyword pass as perfect recognition. No ASR model or prompt changes in 3F; deeper reasoning/recognition repair remains open and no release can pass while relevant gates fail.

## Synthetic latency measurements (not physical)
- Integrated Deck OS proxy: 100/100 deterministic route repetitions with zero neural calls. Median identity 0.954 ms, birthday 1.090 ms, Spanish identity 1.009 ms, memory 1.065 ms; all p95 <=1.339 ms. No startup, UI, microphone or playback.
- 3F first-code Linux desktop: five synthetic trials per mode: sequential total 318.872 ms, first audio prepared 203.483 ms; concurrent total 238.335 ms, first audio prepared 81.830 ms, first playback-ready 123.633 ms vs 203.483 ms sequential; first queued text 1.310 vs 1.306 ms. Fixed artificial render/stream/play delays; no real voice/hardware speedup claim.
- Lock-wait measurement above is real elapsed lock wait with synthetic work. Physical preload/cancellation, peak process RAM, thermal, 15 W power and actual GPU activity remain unknown. No evidence-backed new default.

## CI evidence snapshot
Integrated code `a48445bdcdc38c7c7909b8e98e778384339bf7d8`: cognitive 345 collected, 344 pass, one skip, 11 browser checks; Windows/Linux desktop, both OS proxies, actual synthesis pass; live recognition failed. First 3F code `b0294246f915f2f32e9699fc1556351d19857cb3`: cognitive 348 collected, 347 pass, one skip, 11 browser checks; Linux desktop passed including battery fallback and synthetic timing. Follow-up `b75d2c6269770d3d1b15a94d6fdc7a3f3b33a39c` retains explicit preload and adds summaries; final code adds exact-archive evaluator/workflow only. Snapshot (recheck exact head before approval):

- [47581423301](https://github.com/BitsTested/Mia/actions/runs/47581423301): cognitive-tests = success.
- [47581423278](https://github.com/BitsTested/Mia/actions/runs/47581423278): desktop = success; windows = success; managed-runtime = skipped.
- [47581423344](https://github.com/BitsTested/Mia/actions/runs/47581423344): Steam Deck OS proxy / Python 3.12 = success; Four-core CPU proxy — compact-context = in_progress; Four-core CPU proxy — compact-baseline = in_progress; Four-core CPU proxy — full-baseline = failure; Four-core CPU proxy — lean-native = failure; Ally Z2 A OS proxy / Python 3.12 = success; Four-core CPU proxy — lean-legacy = failure.
- [47581423313](https://github.com/BitsTested/Mia/actions/runs/47581423313): synthesize = success.
- [47581423294](https://github.com/BitsTested/Mia/actions/runs/47581423294): speech = failure.
- [47581647501](https://github.com/BitsTested/Mia/actions/runs/47581647501): cognitive-tests = success.
- [47581647612](https://github.com/BitsTested/Mia/actions/runs/47581647612): windows = in_progress; desktop = success; managed-runtime = skipped.
- [47581647705](https://github.com/BitsTested/Mia/actions/runs/47581647705): stress = success; Live recall — compact = in_progress; Live recall — lean = in_progress.
- [47581763539](https://github.com/BitsTested/Mia/actions/runs/47581763539): cognitive-tests = success.
- [47581763548](https://github.com/BitsTested/Mia/actions/runs/47581763548): desktop = success; windows = in_progress; managed-runtime = skipped.
- [47581763392](https://github.com/BitsTested/Mia/actions/runs/47581763392): Ally Z2 A OS proxy / Python 3.12 = success; Four-core CPU proxy — compact-context = in_progress; Four-core CPU proxy — lean-legacy = in_progress; Four-core CPU proxy — lean-native = in_progress; Four-core CPU proxy — compact-baseline = in_progress; Four-core CPU proxy — full-baseline = in_progress; Steam Deck OS proxy / Python 3.12 = success.
- [47581958701](https://github.com/BitsTested/Mia/actions/runs/47581958701): cognitive-tests = success.
- [47581958801](https://github.com/BitsTested/Mia/actions/runs/47581958801): migration = failure.

No tests weakened, no existing art/model/schema changes. Local checkout unavailable (network DNS); CI only. Independent review gate, no merge or physical tests until authorized; 3G protocol: [3G_HARDWARE_ACCEPTANCE.md](3G_HARDWARE_ACCEPTANCE.md). 0.8.5 not published. Pending/failing checks are blockers.

### 3F final-code evidence update — release blockers confirmed

Final code `5654b5c28523404a67aa6b9f0407d441ead08a9b` [cognitive CI 47581958701](https://github.com/BitsTested/Mia/actions/runs/47581958701) passed 347/348 (one platform skip, twice), 11 browser checks. Production follow-up `b75d2c6269770d3d1b15a94d6fdc7a3f3b33a39c` [desktop 47581763548](https://github.com/BitsTested/Mia/actions/runs/47581763548) passed Windows/Linux; [handheld 47581763392](https://github.com/BitsTested/Mia/actions/runs/47581763392) both OS proxies passed; five live profiles pending. Final code differs from that follow-up only by migration evaluator/workflow. Integrated [live CPU run 47581423344](https://github.com/BitsTested/Mia/actions/runs/47581423344) completed: all five profiles failed. [Memory stress 47581647705](https://github.com/BitsTested/Mia/actions/runs/47581647705) Windows offline passed, compact and lean live recall pending. Live recognition failure remains.

**Exact 0.8.4 migration gate failed:** [47581958801](https://github.com/BitsTested/Mia/actions/runs/47581958801) ran the unmodified 0.8.4 planner and confirmed safe refusal: `.github/workflows/handheld.yml` conflicts with an unmanaged local file. Both archive trees verified; original source and synthetic private data unchanged at refusal. Separately, a CI-only manifest derived from the untouched verified 0.8.4 tree enabled same-version source replacement; profile isolation, saved language/voice, cache marker preservation, exact baseline source restoration and rollback all passed. This is not authorization to create manifests from arbitrary user files or proof of actual 0.8.5 stable update. Need a separately reviewed exact-tree migration/bootstrapping path for unmanifested installations; preserve collision protection. Do not require owner hardware to reproduce this issue or publish 0.8.5 to bypass it. No new stable version exists; release remains blocked.

Review submission: [PR #17](https://github.com/BitsTested/Mia/pull/17), no merge or 3G authorization. Recheck final PR CI and pending live quality gates; no completed software acceptance or release readiness claimed.
