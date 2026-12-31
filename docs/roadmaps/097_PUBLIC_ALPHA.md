# MIA 0.9.7 · Public experimental owner alpha

[GitHub release](https://github.com/BitsTested/Mia/releases/tag/v0.9.7) · [application.zip](https://github.com/BitsTested/Mia/releases/download/v0.9.7/application.zip) · [0.9.6 release](https://github.com/BitsTested/Mia/releases/tag/v0.9.6)

Published 31 December 2026 at 00:42 UTC with the Director’s authorization for personal alpha playtesting. Anyone can download it. The regular numeric release channel is necessary for discovery by 0.9.6. The initial in-app confirmation displays the version only. **Experimental software. Unsuitable for consequential decisions.**

## Install and undo

1. Finish your current conversation turn and stay online. Open Project Mia 0.9.6 as usual, choose **Check updates** or **Update to v0.9.7**, approve installation and wait for **Project Mia — 0.9.7** to reopen. Missing dependencies may need downloading. Existing native selection is reused after verification.
2. Select the intended profile. Open **Settings** or **☰ → Voice settings**. Choose **auto** in the first drop-down beside the microphone for English and Spanish. Changing the drop-down saves the selection. A prior **en** can come from 0.9.6 or a deliberate choice. It stays in place until changed. Choose **es** for short Spanish-only exchanges. Check the editable draft before sending.
3. If necessary, while idle select **☰ → Restore previous version → Yes**. Confirm 0.9.6 reopens. This restores the previous application while retaining the current profile data. Keep the installation records, automatic backups and local model cache. Do not unzip a download over the installed application.

## What the updater verifies

| Item | Identity |
| --- | --- |
| [Frozen source](https://github.com/BitsTested/Mia/commit/d05aa15d4cbf3f4807903f4dc90f202e589e6df0) | `d05aa15d4cbf3f4807903f4dc90f202e589e6df0` |
| [Release tag and installed application](https://github.com/BitsTested/Mia/commit/706f065242d0b6b0df25dc893f1983d2511f331a) | `706f065242d0b6b0df25dc893f1983d2511f331a` |
| Git tree verified by the updater | `a41e9142f7a7a15a13882ea2834edcfdf3982ef7` |
| Attached application.zip, 17,478,145 bytes, SHA-256 | `30c308db162b39b479f90b847327bc31cd74798f8fe12440c5e691c18a01c684` |
| Observed GitHub updater ZIP, 17,482,216 bytes, SHA-256 | `b7afb847c93dab5f7171501c0dd166b08d07ccc177ca76fcfb44fbd9c1cda9bc` |
| Published 0.9.6 application baseline | `5855e912cf433bed1b17484b923ec40930bd2cbe` |

The tag points directly to the application-only commit. The 0.9.6 updater resolves the release through the public API, downloads GitHub’s archive by immutable commit and verifies the Git tree including modes. The attached ZIP is a separate reproducible package. Container bytes differ, and the 132 application files match. GitHub may regenerate its archive. [Published metadata](evidence/097-public/release.json) · [Voice assets, setup versions and integrity hashes](https://github.com/BitsTested/Mia/blob/706f065242d0b6b0df25dc893f1983d2511f331a/mia_neural_voice.py#L45-L57).

The direct upload failed with HTTP 401 on the upload host. A [single-use staging workflow](https://github.com/BitsTested/Mia/actions/runs/52871839176) reproduced the package on GitHub, checked the expected SHA-256 and attached it to the empty draft. The draft and the final anonymous download each matched the original ZIP byte for byte. The staging job was removed from the branch before publication.

## Verification record

* [Windows preflight](https://github.com/BitsTested/Mia/actions/runs/52872108244) used the actual 0.9.6 application in a disposable home, its normal managed dependencies and its selected native sidecar. The release feed was simulated for this check only. The archive was fetched by the intended public commit. [Preflight receipt](evidence/097-public/windows-preflight.json).
* The [live Linux transaction](evidence/097-public/linux-live.json) used the extracted, unmodified 0.9.6 client. A wrong tree was rejected before writing. The client discovered the release without credentials, verified the archive and dependency manifest, backed up both test profiles and shared memory, changed ten files and reopened offline. A saved English name was recalled in Spanish. All old managed files were restored and a new memory added on 0.9.7 survived. The Linux test used a synthetic native selection and fresh processes. Its first preflight lacked the host’s proxy configuration and failed before downloading. Restoring the normal proxy and certificate settings for installation fixed that harness error.
* The [live Windows upgrade](https://github.com/BitsTested/Mia/actions/runs/52872580749) used Python 3.12 on a GitHub-hosted runner with two synthetic profiles. The [test driver](../../qa/recovery097/windows_delivery.py) exercised the real 0.9.6 **Check updates** control, automatically confirmed, and observed the public release list, tag and pinned archive requests. No release metadata or download was substituted. It compared every file with the public attached ZIP, verified the previous native installation was reused, checked English and Spanish settings and bilingual recall, and accepted the restarted desktop’s readiness acknowledgement. Qwen answered “¿Por qué flota el hielo en el agua?” in Spanish on a single request. The first visible response took 7.87 seconds including cold startup. The observer then selected **Restore previous version** and verified the reopened 0.9.6 installation, files, native selection, unrelated file, voice preference, separate profile records and shared memory. [Live receipt and exact public URLs](evidence/097-public/windows-live.json). No personal installation was accessed.
* The [package hashes](evidence/097-public/SHA256SUMS) cover the release asset, the GitHub-generated updater download observed on Linux and Windows, and the previous application. The installed 0.9.7 client found no newer release at the time of publication.

## What changed for the owner

The fast pathway can now answer questions about MIA’s fictional identity, her creators and project history, recent user reports, the active profile, the clock, US holidays, the reported city and available device readings. The desktop uses Auto detection for fresh profiles and keeps saved language choices. A selected local text file is available for one narrowly scoped question. All 54 packaged assets were identical. The update changes ten managed files without adding another model or pass.

The [desktop recovery record](097_DESKTOP_RECOVERY.md) preserves the original development verdict and failed experiments. This release record supersedes its pending Windows status and publication hold. No prompt, engine, model, speech renderer, artwork or application file changed after the frozen source.

## Matched measurements

[0.9.6 Windows](https://github.com/BitsTested/Mia/actions/runs/51939497778) and [0.9.7 Windows](https://github.com/BitsTested/Mia/actions/runs/52822218481) used the same 30 questions, pinned Qwen3 4B Instruct 2507 Q4_K_M, four CPU threads, 2,048 tokens, F16 KV and llama.cpp b13171. Separate hosted machines limit the speed comparison. Both completed all 30 with one resident runner, one inference per turn, no rejection and no recorded failure. [Raw paired worker answers and window timings](evidence/097-public/windows-pair.json).

| Hosted measure | 0.9.6 | 0.9.7 |
| --- | ---: | ---: |
| Windows median checked text | 3.992 s | 2.742 s |
| Windows p95 checked text, nearest rank | 7.172 s | 5.219 s |
| Windows maximum checked text | 8.438 s | 5.391 s |
| Windows median first internal text | 0.435 s | 0.368 s |
| Windows first visible text, separate star question | 5.592 s | 4.216 s |
| Windows runner peak working set | 2,796 MiB | 2,796 MiB |
| Windows cancellation, one trial | 46 ms | 62 ms |
| Windows Dora replay to ready WAV, one matched lunar eclipse answer | 4.901 s | 3.480 s |
| Linux median transcription to editable draft, 12 human Venezuelan Spanish clips | 1.484 s | 1.956 s |
| Linux median transcription to editable draft, six human English clips | 1.486 s | 1.727 s |
| Linux median first internal text, five warm turns | 5.78 s | 6.52 s |
| Linux median completion, five warm turns | 17.62 s | 12.40 s |

The Windows inference test times answer completion at the worker. In a separate displayed window the star answer was visible in 4.216 seconds. The worker peak excludes other processes. The Windows machine had about 10.6 GiB available during the window exercise, substantially more than the owner previously measured. The individual Windows cancellation and Linux recognition and first-text times increased. These small samples cannot establish a general speedup.

The [transcription study](../../qa/recovery097/audio097.md) compares 0.9.6 default English to 0.9.7 default Auto. Spanish word error fell from 106.59% including insertions to 13.19%, with three of twelve exact. English remained five of six exact. Manually choosing Auto on 0.9.6 gave the same drafts. [Speech preparation](../../qa/recovery097/voiceflow097.md) took 22.55 seconds from capture for the cold Spanish example after simulated correction and 11.26 seconds for a warm English example. Playback used a silent sink. The studies used the same recognition and rendering modules as the release. No audible onset was measured.

## Quality and remaining limitations

* [Four initial recall checks](evidence/097-public/practical-worker.json) and [18 after reopening](evidence/097-public/practical-restart.json) passed on Windows. These are direct factual checks. They do not measure general neural accuracy.
* On 0.9.7 the model asked for clarification in mixed English and Spanish instead of suggesting a railway village name and then using it in an invitation. 0.9.6 handled that sequence. Both Linux builds confused sunrise with sunset on a Spanish question. Short Spanish recordings may be misheard. Review transcripts. MIA can invent details and miss restrictions. Avoid relying on her for consequential decisions.
* Windows Python 3.12 completed 1,156 tests with four skips, all 11 browser checks, the native desktop smoke test, keyboard and display scaling checks, offline restart, runtime recovery and managed fallback. Linux Python 3.12 completed 1,159 tests with one skip. A separate older [creator assertion](evidence/097-public/test-correction.json) required the literal words “project owner” and rejected the correct names. [The QA-only change](https://github.com/BitsTested/Mia/commit/5d6ce62) now requires both named creators, engineering credit and Qwen separation. The same answer passed. [All 33 deterministic checks](https://github.com/BitsTested/Mia/actions/runs/52871839052) passed. No application byte changed.
* Physical ROG Xbox Ally validation awaits the Director. Windows GPU placement, actual microphone recognition, audible response time, battery life, touchscreen behavior and resume on this device remain unverified. Native testing used CPU and requested zero GPU layers.

## Suggested owner playtest

1. Confirm the version and profile, then check an existing saved fact without re-entering it. Ask who created MIA and where the project began.
2. Choose Auto. Try an English greeting and a complete Spanish sentence. Review the transcript, listen for the reply language, time the first audible word and interrupt speech.
3. Save a harmless test fact, close, reopen offline and ask about it in the other language. Check the day, reported city and charging status.
4. Try ordinary follow-ups, animation and controls at the existing 15 W setting on battery and plugged in. Try sleep and resume. Use rollback if needed. Keep personal conversations, files and backups local.
