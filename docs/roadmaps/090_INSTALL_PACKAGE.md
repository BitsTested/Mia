# MIA 0.9 — Windows diagnostic installation package
**For the director's ASUS ROG Xbox Ally Z2 A. Not a stable release.**
Management approved preparation in PR22 comment 7470847506. Director authorized packaging; this document is submitted for final management verification. Stage 1 (local identity/backup/rehearsal) requires clearance to execute; stop again for management confirmation BEFORE touching production source or profiles. No in-app update, no generic development updater, no new model downloads, no candidate changes.

## Package contents
- MIA-0.8.4-baseline.zip — original unmanifested baseline archive.
- MIA-0.9.0-candidate.zip — exact reviewed candidate archive, not a branch tip.
- START-HERE.md — this guide; SHA256SUMS.txt — pinned archive hashes.
- No new executable, wrapper or installer. Both ZIPs are original GitHub source archive bytes. If downloading separately, save/rename them exactly as above; do not rezip.
- Baseline: https://codeload.github.com/BitsTested/Mia/zip/08441afccd627faaa3e6209f36dbea621dd88674
- Candidate: https://codeload.github.com/BitsTested/Mia/zip/14fe24cec741d90cbcc8287147a38636b91f7b3c
- Baseline commit 08441afccd627faaa3e6209f36dbea621dd88674; tree 1274367e4a16bca0838be810cd1c01f12f330ec0; version 0.8.4; ZIP SHA256 fe54a4db86e8c2ed681277c018fceea8c57a0aa8c7f2e2bc2210ae405086b21a.
- Candidate commit 14fe24cec741d90cbcc8287147a38636b91f7b3c; tree f6fc722c3d60ae5a0aaf843b807aed19e5cee108; version 0.9.0; ZIP SHA256 a27bf530558f3dc4215286983ab0ac06e4c61a5d0eb853ab872d31f2a47860ec.
- [Approved readiness review](https://github.com/BitsTested/Mia/pull/22#issuecomment-7470847506); [exact Windows verification](https://github.com/BitsTested/Mia/actions/runs/47740910213), job 146371627321. Original bridge, 120 changed files, interruption/recovery, repeat no-op, integrity-checked synthetic DB snapshots and exact rollback PASS. Actual owner data and device not tested.

## Stage 1 — Identify, verify and rehearse (no production migration)
### 1. Identify the existing installation
In the owner account, right-click the existing desktop shortcut > Properties; note target and Start in, and find the folder containing mia_desktop.pyw and MIA-VERSION.txt. Record version, marker and manifest presence, Windows/Python/runtime, installed model digest and local ASR/voice caches (do not launch a missing model or download anything). Existing LLM qwen3:4b-instruct-2507-q4_K_M digest 0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0; record actual, stop if different. Close MIA normally across accounts. Do not terminate externally managed Ollama. Run py -3.12 --version in PowerShell. Do not assume a shortcut target is the actual source folder.
### 2. Verify and extract the package
Extract the outer download (if used) to a fresh local non-synced folder with ample free disk space, outside the old installation and private home. Open this folder in Explorer; click its address bar, type powershell, press Enter. Run the following commands (one block; do not proceed on any error). They verify both exact ZIP byte hashes before extracting both into separate fresh directories.
```powershell
$ErrorActionPreference = 'Stop'
$work = (Get-Location).Path
$baselineZip = Join-Path $work 'MIA-0.8.4-baseline.zip'
$candidateZip = Join-Path $work 'MIA-0.9.0-candidate.zip'
if ((Get-FileHash $baselineZip -Algorithm SHA256).Hash -ne 'fe54a4db86e8c2ed681277c018fceea8c57a0aa8c7f2e2bc2210ae405086b21a') { throw 'Baseline archive mismatch; STOP' }
if ((Get-FileHash $candidateZip -Algorithm SHA256).Hash -ne 'a27bf530558f3dc4215286983ab0ac06e4c61a5d0eb853ab872d31f2a47860ec') { throw 'Candidate archive mismatch; STOP' }
if ((Test-Path "$work\baseline") -or (Test-Path "$work\candidate")) { throw 'Use a fresh package folder; STOP' }
Expand-Archive -LiteralPath $baselineZip -DestinationPath "$work\baseline"
Expand-Archive -LiteralPath $candidateZip -DestinationPath "$work\candidate"
$baseline = Join-Path $work 'baseline\Mia-08441afccd627faaa3e6209f36dbea621dd88674'
$candidate = Join-Path $work 'candidate\Mia-14fe24cec741d90cbcc8287147a38636b91f7b3c'
if ((Get-Content "$baseline\MIA-VERSION.txt" -Raw).Trim() -ne '0.8.4') { throw 'Wrong baseline' }
if ((Get-Content "$candidate\MIA-VERSION.txt" -Raw).Trim() -ne '0.9.0') { throw 'Wrong candidate' }
Set-Location -LiteralPath $candidate
```
Do not execute unverified code or use moving branch ZIPs. The prior CI independently verified both Git trees and exact bytes. The existing bridge re-verifies both trees. If local SHA differs, STOP; do not bypass even if GitHub recompressed an archive.

### 3. Read-only preflight on the real installation
In the owner account and the verified candidate folder, enter the actual folder path when prompted (no surrounding quotes). This uses existing unmodified source_manifest/plan functions, with -B to avoid creating bytecode in the trusted extraction. It checks every original source byte and incoming collisions without applying an update. A pre-existing manifest, wrong marker, Git checkout, pending or rollback transaction must be reviewed, not removed.
```powershell
$oldInstall = Read-Host 'Full existing MIA installation folder'
if (-not (Test-Path "$oldInstall\mia_desktop.pyw" -PathType Leaf)) { throw 'Wrong installation path' }
if ((Get-Content "$oldInstall\MIA-VERSION.txt" -Raw).Trim() -ne '0.8.4') { throw 'Not 0.8.4' }
if ((Test-Path "$oldInstall\.git") -or (Test-Path "$oldInstall\MIA-SOURCE-MANIFEST.json") -or (Test-Path "$oldInstall\.mia-update\pending") -or (Test-Path "$oldInstall\.mia-update\rollback")) { throw 'Unexpected installation state; STOP for review' }
if ((Test-Path "$oldInstall\MIA-SOURCE-COMMIT.txt") -and ((Get-Content "$oldInstall\MIA-SOURCE-COMMIT.txt" -Raw).Trim() -ne '08441afccd627faaa3e6209f36dbea621dd88674')) { throw 'Wrong baseline marker' }
py -3.12 -B -c "import sys; from pathlib import Path; from mia_update import source_manifest,plan; old=source_manifest(Path(sys.argv[1]),'08441afccd627faaa3e6209f36dbea621dd88674'); new=source_manifest(Path(sys.argv[2]),'14fe24cec741d90cbcc8287147a38636b91f7b3c'); print('Read-only source preflight PASS:',len(plan(Path(sys.argv[3]),new,verified_baseline=old)),'changes')" "$baseline" "$candidate" "$oldInstall"
if ($LASTEXITCODE -ne 0) { throw 'Preflight failed; STOP' }
```
Expected 120 changes for untouched baseline. No source changes here. A successful check is not permission to upgrade. Record marker/manifest state and shortcut path privately.

### 4. Independent backups before any owner upgrade
While MIA is closed, copy the entire existing application folder and %USERPROFILE%\.mia to a new, separate, non-synced local backup folder (prefer external storage). Include all profile DBs, GENERAL, settings, voices, ASR models and voice environment. Inventory %USERPROFILE%\.ollama\models and any custom model/runtime paths; preserve existing model data, back up caches when quiescent and space allows, never move or delete them. Do not stop an externally managed engine or copy actively changing files as a verified backup. Check free space and permissions. Copy using Explorer with hidden items shown, or Robocopy /E /COPY:DAT /DCOPY:DAT /R:1 /W:1 /XJ (no /MIR or /MOVE); stop on reparse points, errors or missing files; verify counts and SHA256 of every copied file against source, including hidden files. If using Robocopy, exit codes >=8 are errors; mismatches require investigation, not acceptance. Never upload private backups.
In the verified candidate folder, run the existing maintenance backup (writes local SQLite snapshots only, not source):
```powershell
py -3.12 -B .\mia_maintenance.py backup
if ($LASTEXITCODE -ne 0) { throw 'SQLite backup failed; STOP' }
```
Its backup_database performs SQLite PRAGMA quick_check before finalizing each file. Confirm new owner, each registered profile, and GENERAL snapshot if present under %USERPROFILE%\.mia\backups; verify the timestamp and copy the snapshots into the independent backup. Missing expected backups are a stop. Recheck before Stage 2 if anything changed. No private facts or files in review report.

### 5. Rehearse on a disposable baseline in a separate Windows local test account
Use Windows Settings > Accounts > Other users to create a separate local standard test account if one is not already available. Sign out of the owner account after closing MIA. In test account only, obtain the verified package and repeat step 2 in a fresh folder (do not reuse the owner folders). Use Explorer to copy the extracted baseline folder to a new sibling named rehearsal; keep the original baseline untouched. Set $oldInstall = Join-Path $work 'rehearsal' in the same PowerShell session. Check it contains MIA-VERSION.txt (0.8.4), and $env:USERPROFILE is the TEST account, never the owner's. Start the baseline from its own folder (existing desktop entry or py -3.12 -B .\mia_desktop.pyw in rehearsal). Decline missing-model/voice/dependency downloads; no simultaneous inference or externally managed engine changes. If GUI cannot run without missing dependencies, stop and report limitation; offline synthetic bridge testing alone is not a complete local UI rehearsal.
Create synthetic profiles only (e.g. test owner favorite color emerald; test family orange), explicit save, distinct voice/language settings, restart and check recall/isolation; if available use shared GENERAL synthetic fact. Close MIA. Run backup from verified candidate in test account, copy and verify disposable source/private data as above. Then use the bridge command below, with $oldInstall pointing ONLY to rehearsal. Reopen from rehearsal, verify 0.9.0 and exact commit marker, check synthetic data, preferences, no unwanted downloads and shortcut or entry path. Close and roll back (Stage 3); reopen 0.8.4 and verify original metadata state, baseline source bytes and synthetic profiles again. Check that no owner installation or owner .mia files were touched.
### Existing bridge command — use only for rehearsal at this stage
From the verified candidate folder and same PowerShell session:
```powershell
Set-Location -LiteralPath $candidate
py -3.12 -B .\mia_084_bridge.py --install-dir "$oldInstall" --baseline-archive "$baselineZip" --candidate-archive "$candidateZip" --candidate-commit 14fe24cec741d90cbcc8287147a38636b91f7b3c --candidate-tree f6fc722c3d60ae5a0aaf843b807aed19e5cee108 --authorize-exact-084
if ($LASTEXITCODE -ne 0) { throw 'Bridge refused or failed; STOP' }
```
Expected: Verified 0.8.4 source migration: 120 changed files; rollback retained. Repeat exact candidate is a no-op. On interruption retain both original ZIPs and seek management guidance; same pinned bridge can recover matching transaction, but never edit journal or force mismatched source. Do not install over arbitrary folder.
**STOP for management confirmation**: report only archive hashes, actual baseline identity/preflight outcome, backup checks, test account rehearsal/rollback results, missing dependencies, model state and errors. No actual production migration, physical speech matrix or GPU experimentation until cleared.

## Stage 2 — Owner migration (only after separate management confirmation)
Sign back into the owner account, close MIA, return to the verified candidate folder using the owner package and repeat identity/hashes/preflight (step 3), verify independent backups and current SQLite snapshots. Set $oldInstall to the real installation path, not rehearsal. Execute the identical existing bridge command once. It validates both archives, running bridge sources, original installed bytes, private paths and locks, creates integrity-checked DB snapshots and uses a recoverable source transaction. If refused, stop; do not remove conflicts, fabricate a manifest or use the Update MIA button.
Launch the original shortcut. Check 0.9.0 in MIA-VERSION.txt and MIA-SOURCE-COMMIT.txt equals the approved commit; verify correct shortcut, profiles, saved preferences, voice/ASR/cache availability. Do not install new models. Do not send private content to external services. Use synthetic test profiles for diagnostics. Start with baseline UI, timing and cancellation; only then proceed with approved full speech matrix. If blocked, rollback.

## Stage 3 — Rollback (rehearsal and owner if needed)
In MIA menu choose Restore previous version, confirm, allow source restoration and reopen. If UI is unavailable, close MIA; in the migrated installation folder run:
```powershell
Set-Location -LiteralPath $oldInstall
py -3.12 -B .\mia_maintenance.py rollback
```
Type YES. Confirm 0.8.4, exact original marker presence/absence and no managed manifest for original unmanifested baseline; re-run read-only baseline check, reopen, confirm profile recall and settings, cache availability and original shortcut. Source rollback DOES NOT rewind live databases. Preserve independent backup and any changed data; do not overwrite databases without explicit review. If rollback fails, stop and retain source/journal/backups for management.

## Stage 4 — Approved diagnostic only (after local gates)
Approved management protocol: 96 scored speech trials (6 English, 6 Spanish, 6 mixed, 3 Philadelphia, 3 Venezuelan distinct utterances; two repeats each in quiet and noise) plus controls, actual reference/order frozen in advance. >=90% intended recognition within each language/condition stratum (12 trials => >=11; 6 trials => 6), zero material accepted-command errors, 100% cancellation/confirmation/profile isolation and matched typed intent. Deterministic <1s, warm neural <15s, ASR <3s aspirational; report actual per-stage timing, cold separately, median/p95, real audible playback and verified backend/resources. Start with default sequential baseline UI/latency/safety. No hardware experimental comparisons without separate approval. See docs/roadmaps/090_PHYSICAL_READINESS.md and 6_1_PHYSICAL_SPEECH_PROTOCOL.md; consenting adults, no private/patient audio, no posthoc grading. Stop on privacy/integrity/safety failure, crash, overheating or resource warning.
Release acceptance FAILED; held-out 8/9 and qualitative regional ambiguity, historical synthetic speech 5/7+0/4 exploratory, strict 3/7+0/3, sequential 0/2 intended with cancellation 2/2, excessive latency (verified warm CPU median 53.774s), physical GPU/voice and other open gates remain. Prior original 50/50 and expanded 40/40 restored. Do not merge PR22, publish stable, replace models or modify candidate. No local execution claimed.

## Local report for management
Record date/device/Windows/Python, actual baseline version+marker+manifest, package hashes PASS/FAIL, read-only preflight count, backup integrity and file verification status, test account separation, synthetic recall before/after/rollback, correct marker/manifest restoration, errors, any missing dependency and explicit STOP. Do not share private paths containing names, memory text, recordings or raw private DBs. Management must review before production-profile migration.
