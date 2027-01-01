# MIA 0.9.6 · Public owner-directed experimental alpha

[Release](https://github.com/BitsTested/Mia/releases/tag/v0.9.6) · [Application ZIP](https://github.com/BitsTested/Mia/releases/download/v0.9.6/application.zip) · [Prior 0.9.5](https://github.com/BitsTested/Mia/releases/tag/v0.9.5)

**Use for personal playtesting only. MIA is unsuitable for consequential decisions.** The Director revised publication criteria after [the frozen assessment](096_OWNER_HANDOFF.md). Conversational qualification remains failed. GitHub serves this release publicly. Existing 0.9.5 skips prerelease entries, so the public numeric record is marked as a regular release. Its initial confirmation displays only the version. The second prompt labels this alpha.

## Install and undo

1. Open the usual Project Mia shortcut while online. Finish any active turn or transcript. Choose **Check updates** or **Update to v0.9.6** and confirm installation.
2. Choose **Yes** at the experimental engine prompt to download and verify llama.cpp b13171 CPU (about 26 MB). The installer checks the existing Qwen files, backs up profiles, and tests local inference and the offline recognizer before selecting the engine. **No** keeps the current selection, normally managed Ollama on a first upgrade. Setup can take several minutes. Keep the device awake. Missing dependencies can require additional downloads.
3. Check **Project Mia — 0.9.6** and your profile on restart. Start with fictional, low-stakes prompts. Confirm the transcript before voice submission. If native setup fails and restores the prior application, close heavy workloads before retrying or choose **No** at the engine prompt.
4. To undo while idle, select **☰ → Restore previous version → Yes** and verify that **0.9.5** reopens. This is one application rollback. Current memories, profiles and model cache remain. Automatic integrity-checked database snapshots live in `%USERPROFILE%\.mia\backups\automatic`. Leave the previous installation records and caches in place.

## Release identity

| Item | Immutable identity |
|---|---|
| [Frozen source](https://github.com/BitsTested/Mia/commit/13349187ac4e0a5757806f1570e6f9748136666e) | `13349187ac4e0a5757806f1570e6f9748136666e` |
| [Installed application](https://github.com/BitsTested/Mia/tree/5855e912cf433bed1b17484b923ec40930bd2cbe) | `5855e912cf433bed1b17484b923ec40930bd2cbe` |
| [Consent and installation logic](https://github.com/BitsTested/Mia/commit/e01103f46548d93840d4281eadfd4e3da58dbe1f) | `e01103f46548d93840d4281eadfd4e3da58dbe1f` |
| Public tag v0.9.6, updater bridge | `29e7ae6ebc59567f13226190bcae697a872fff67` |
| Bridge Git tree | `9c7057d963dc51a9a932f8ff7d9ce53870b72345` |
| Application ZIP, 17,468,559 bytes, SHA-256 | `b47e12945ea8dc2e808be970ee52334e872fc170a5a3cd8488bd9eceb71cdcbe` |
| Pinned optional CPU runtime download, SHA-256 | `5d91f747a77f5418ba825ec7f6b7a51c31fdbada720a51ad6ba3c3982525fbef` |
| Prior 0.9.5 application ZIP, SHA-256 | `44d67a87a81d4390614567e491d750c8c5bdf68ab9e02b742dc2b6bf14e54ae6` |

GitHub's generated source archives contain the small bridge. Let the in-app updater install the verified application. Existing [voice pins, sources and checksums](https://github.com/BitsTested/Mia/blob/5855e912cf433bed1b17484b923ec40930bd2cbe/mia_neural_voice.py#L45-L57) and in-app voice preparation remain unchanged. An initial CLI upload failed authentication on the separate uploads host. The [one-time staging job](https://github.com/BitsTested/Mia/actions/runs/52028907578) reproduced the ZIP from frozen source, checked the expected hash and populated the empty draft. A downloaded copy matched the local build byte for byte.

## Remaining limitations

[Qualification and timings](096_OWNER_VALIDATION.md) and [incident evidence](evidence/096-finish/INCIDENTS.md) remain applicable. Both blinded AI reviewers recorded four critical failures on 48 fresh turns, then 16 each on 300. Strict scores were 12 and 11 on 48, then 86 and 84 on 300. MIA can invent permission, confuse ownership, or overlook an allergy or privacy restriction. Review transcripts and independently check any important claim.

The [hosted installed Windows run](https://github.com/BitsTested/Mia/actions/runs/51939497778) completed 30 native CPU turns on one load with 3.99 s median and 7.17 s p95 checked text and a 2,796 MiB peak runner working set. Native CPU uses one Qwen3 4B Instruct 2507 Q4_K_M runner, four threads and 2,048 context tokens. The managed fallback has different performance. Physical speed, available memory, battery operation, microphone, audible onset, touchscreen and graphics acceleration on the standard Xbox Ally remain unverified. The optional native CPU path requests zero GPU layers.

## What changed for delivery

The existing desktop could activate the tested native engine only through an isolated setup. The new seven-file updater bridge asks for consent on Windows, with No as the default. Yes calls the same validated installer in the speech environment before the normal restart check. Setup failures trigger application rollback. The frozen application, prompts, model, UI assets and runtime verification code are unchanged. The release uses the new bridge in place of the isolated bridge listed in the historical qualification.

## Release checks

* Linux Python 3.12 ran 1,137 tests with one skip and no failures. The 11 browser core checks and the native desktop smoke passed. The Linux desktop test exercises the interface without Windows hardware.
* Before publication an extracted copy of the published 0.9.5 ZIP fetched the public bridge by commit and verified its tree on Linux. The canonical ZIP was supplied locally. Corrupting one byte caused SHA-256 rejection and automatic 0.9.5 restoration. Verified the original files, unrelated local file, two synthetic profiles and SQLite backups.
* [Prepublication Windows tests](https://github.com/BitsTested/Mia/actions/runs/52028598354) used controlled 0.9.6 URLs and an actual 0.9.5 application download. Automated consent exercised the native setup and produced a visible Spanish answer with one genuine Qwen request. The decline test exercises the GUI, files and rollback with runtime preparation substituted. It does not measure Ollama speed.
* Windows Python 3.12 passed 1,133 tests with four skips. The browser core, desktop startup, typed reply, reviewed speech UI, rollback and both scaling checks passed. Hosted testing used synthetic profiles and automated confirmation. No physical microphone or audible playback timing was inferred.
* On 27 December 2026 at 00:09:49 UTC the [public numeric release](https://github.com/BitsTested/Mia/releases/tag/v0.9.6) went live. Its downloaded ZIP matched the frozen application byte for byte. In a clean Linux test directory the stock 0.9.5 updater discovered the real GitHub release without credentials, checked the tag and public source tree, and installed the bridge. The bridge downloaded the real canonical ZIP, checked its size and SHA-256, verified its tree and installed the application. All canonical bytes matched. Profile verification and native file rollback from the new application restored 0.9.5. The Windows-specific dependency setup is skipped by design on Linux.
* The [live Windows desktop run](https://github.com/BitsTested/Mia/actions/runs/52029560453) installed the downloaded public release from the official 0.9.5 ZIP. No simulated GitHub responses were installed. QA clicked the real controls, recorded the four public requests, verified the restarted application and exercised one native Spanish turn. First visible text for that single cold turn took 8.05 seconds. The prior application reopened after UI rollback with its files verified. Both synthetic profiles, their preferences, the local cache fixture and all 50 sprite files survived. A separate check from the downloaded 0.9.6 client saw no repeat offer.
* [Live Windows receipt](evidence/096-public/windows-live.json) · [Windows regression](evidence/096-public/win-tests.txt) · [Public release record](evidence/096-public/release.json) · [Live Linux receipt](evidence/096-public/live.txt) · [Damaged ZIP rejection](evidence/096-public/verify-damage.txt) · [All delivery receipts](evidence/096-public/). Only fixed public URLs, test data and verification records are preserved here.

For the first physical session, record the engine choice, power source, first and subsequent reply delays, transcript errors, time to audible playback and any unexpected shutdown or inaccurate answer. Do not share private data or unredacted diagnostics. No change to the owner's installation was made remotely.
