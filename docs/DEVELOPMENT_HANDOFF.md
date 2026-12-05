# MIA development handoff — 2026-12-05

Start here after a conversation expires. Working branch: `mia/0.8.5-updater-reliability`. Code checkpoint: `ae4657b011cc7116894ec27893bdab37fbae27d4`. [Word handoff](MIA_Development_Handoff_0.8.5.docx).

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

## Milestone 3 — inference optimization (2026-12-05)
- Prior four-CPU proxy (run 47560548953, job 145800561006): first reply 69.199 s, subsequent median 34.004 s; prompt median 31.921 s and decode 2.111 s; median prompt 954 tokens. Six passes, four failures, three review cases. Not physical Ally measurements.
- Lean system instructions shortened; lean uses native chat layout by default, with explicit legacy fallback. Preserves saved identity and retrieved evidence; full context and model weights unchanged. Explicit standalone translations use dedicated compact native requests without unrelated personal context. Narrow literal/number-only replies use a 48-token cap; detailed output remains unrestricted by this cap.
- Added evaluate_local_routes.py for separately timed deterministic routes and CI comparison of native/legacy lean. Desktop first-visible-reply and audio-ready telemetry covers ordinary and streaming turns; no GPU configuration forced, no voice or animation assets changed.
- [Cognitive run 47569039190](https://github.com/BitsTested/Mia/actions/runs/47569039190) passed 315 Python tests and 11 browser checks before final telemetry changes. [Handheld comparison 47569100550](https://github.com/BitsTested/Mia/actions/runs/47569100550), [desktop 47569164590](https://github.com/BitsTested/Mia/actions/runs/47569164590) and [cognitive 47569164608](https://github.com/BitsTested/Mia/actions/runs/47569164608) queued at checkpoint. No verified live speedup claimed yet.
- Acceptance: verify local recall <0.5 s, basic replies <5 s, moderate reasoning <15 s, transcription <3 s as provisional targets. Measure CPU/GPU/Vulkan placement, warm/cold timings and audio readiness on physical Ally. Lean remains opt-in; retain full fallback. Do not publish 0.8.5 before acceptance.

## Milestone 3C — retention and prefix reuse
- Stable lean native system prefix across subject changes; fresh current-turn identity and memory evidence preserved. Translation glosses moved into current reference section. Track static-prefix reuse opportunity, actual prompt duration and requested retention; do not claim a confirmed KV-cache hit. No response caching.
- Optional adaptive retention: 20m only on verified owned engine, AC and >=6 GiB available RAM; 1m under 3 GiB; otherwise 5m. Preserve startup default. New desktop menu allows adaptive retention, restore and one-shot owned-engine preload; skip busy/stale requests and insufficient or unknown RAM. No external server restart or model download.
- Previous Windows proxy local routes: 100/100 correct, zero neural calls, medians 21.455 ms identity, 23.153 ms birthday, 22.290 ms Spanish identity, 21.664 ms recall. Pre-3C 315 Python tests/11 browser checks passed. Seven new regression tests written, not yet verified. [3C cognitive CI](https://github.com/BitsTested/Mia/actions/runs/47570442513), [desktop CI](https://github.com/BitsTested/Mia/actions/runs/47570442575), [handheld CI](https://github.com/BitsTested/Mia/actions/runs/47570330693). New code/telemetry does not establish warm/cold speedup; physical Ally and live cache behavior remain unverified.
- Roadmap: 3A lean cognition implemented; 3B deterministic proxy passed; 3C code implemented, validation pending; 3D concurrent text/audio; 3E hardware acceleration/resource management; 3F integrated validation; 3G human acceptance. Keep 0.8.5 unpublished and animation frozen. Do not move to milestone 4 before software performance work is addressed.
