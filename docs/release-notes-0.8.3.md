# MIA 0.8.3

Owner-directed early acceptance release, December 5, 2026. Plain numeric version and existing in-app update channel at the owner's request. **Not hardware-certified; unresolved live QA remains.**

## What's included
- Owner-approved illustrated avatar, face consistency, arm exercises, squats, road cycling, and Exercise / Next exercise / Stop controls.
- Keyboard swipe routing, B backspace, X space, controller slot handling and automatic keyboard behavior.
- Dora and Claude Venezuelan voice profiles, including accented English.
- Persistent private-profile and GENERAL memory, natural-language saving, bilingual recall and model-independent storage.
- Existing startup update discovery, explicit confirmation, pinned Git tree verification, backup, in-place replacement, reopen and source rollback. No new model download or replacement.

## Verification and limitations
The integration checkpoint passed cognitive regression (299 of 300 tests, one skipped), desktop and facial consistency QA, offline memory stress, and Ally/Steam Deck OS proxy jobs. Actual neural voice synthesis passed on the preserved voice implementation. Live memory compact 15/16 and lean 12/16 failed acceptance; live cognitive quality and required speech recognition with Whisper Base remain unresolved. Whisper Small passed all seven required synthetic recognition cases but remains a candidate, not an installed default. Physical Ally installation, touch/controller behavior and audible playback remain to be verified. No speed optimization work is included; that is reserved for 0.8.4. Unverified corrective branches are not included.

## Updating
Open the existing MIA desktop shortcut. Use the in-app Check updates / Update to v0.8.3 button and confirm. The existing stable updater can discover this release directly; no preview enrollment is required. Close the current conversation before updating. Preserve the existing application folder and local profile/model data. If the updater reports an error, do not overwrite files manually. Use the existing recovery/rollback control if needed.

The previous preview publication is historical. This numbered release supersedes it. Publication is an owner-authorized acceptance build, not evidence that the remaining tests have passed.
