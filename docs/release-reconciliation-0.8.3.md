# MIA 0.8.3 reconciliation — 2026-12-05

Integration base: c54c106abc42d400e54d4834a4eeee3396912a0d. Owner requested reconciliation of the current update. This is a development checkpoint, not release publication. MIA-VERSION.txt remains 0.8.2 until packaging is authorized and release gates are satisfied.

## Included work
- Approved illustrated gym arms, facial consistency promotion, squats and anime cycling with road-bike fallback; Exercise / Next exercise and Stop controls. Keep the owner-approved atlas and checksum gates. Separate kettlebell routine, jogging and unapproved wardrobe/shower assets are not represented as complete. Physical scale, shading and playback acceptance remain.
- Touch keyboard swipe capture and pointer routing; B backspace, X space, multi-slot controller detection. Preserve avatar size and automatic keyboard preference; physical touch/controller acceptance remains.
- Owner-approved Dora and Claude Venezuelan Spanish and strong Venezuelan-accented English pronunciation (8284837d378d8adad488b174b38e9ecb275885b4). Do not redesign the approved voices. Actual native-listener and physical latency validation remain distinct from owner audition approval.
- Persistent profile and GENERAL memory routing (9297e9a), restart/deduplication and bilingual recall improvements (c54c106). Owner-only shared writes and existing database paths remain. Live recall and model-perspective quality are not yet certified.
- Keep the legacy translation comparison payload intact while retaining subject guidance on neural memory requests. Add a test of both neural payload layouts without changing live benchmark predicates.

## Evidence and blockers
- Original memory integration: cognitive, desktop, and face QA passed; live memory compact 15/16 and lean 9/16; all four live CPU quality configurations failed. Offline storage stress passed.
- c54c106: face QA passed, cognitive/offline stress/proxy regressions encountered the same legacy-payload assertion (fixed in this checkpoint, retest required). Speech baseline failed synthetic regional code-switch transcription. Desktop and live runs were still active at inspection. Do not count a running job as passed.
- Do not change the speech baseline scoring, claim GPU acceleration, or substitute proxy results for physical Ally acceptance. Retain the approved voice output separately from speech recognition quality.
- Before packaging: verify current-head full offline regressions, live recall, live model quality, speech/desktop/face checks, installer and updater/rollback, preservation of existing private and general databases, and physical Ally acceptance. Do not publish a new version solely because changes are merged.
