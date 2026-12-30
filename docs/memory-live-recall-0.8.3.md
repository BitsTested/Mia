# Live-recall follow-up for 0.8.3

Original integration 9297e9a: cognitive, desktop and face QA passed; offline memory stress passed. Forced-neural recall was 15/16 compact and 9/16 lean. Four live CPU configurations failed their quality gates. The test scripts intentionally use /chat, which bypasses deterministic routing; their criteria and routes remain unchanged.

This patch broadens direct bilingual preference recall, including explicit language suffixes, current-value questions and exercise preferences. It translates only basic colors at answer time and preserves original stored text. Model-facing preference evidence explicitly names its subject, and neural requests receive a subject-specific perspective reminder plus format and character-continuity guidance. No change to database paths, permissions, voice, input, avatar or hardware configuration.

Regression gates remain mandatory. Neither live-model accuracy nor physical handheld performance is established by committing this patch. Do not publish or declare the work finished unless relevant tests pass.