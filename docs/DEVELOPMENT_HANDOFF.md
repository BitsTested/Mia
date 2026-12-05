# MIA development handoff — 2026-12-05

Start here after a conversation expires. Working branch: `mia/0.8.5-updater-reliability`. Code checkpoint: `b2e47e546407eced64c5cc4bbe401702f87a2c11`. [Word handoff](MIA_Development_Handoff_0.8.5.docx).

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
