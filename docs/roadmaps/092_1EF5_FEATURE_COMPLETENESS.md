# MIA 0.9.2 | 1E-F.5 feature completeness

| Requirement | Disposition | Evidence or remaining gate |
|---|---|---|
| Default managed Ollama 0.12.11 | Retained control | Existing runtime discovery remains the startup selection. The known stream race still exists upstream in this version. |
| Ollama 0.15.6 migration | Experimental | Verified, separate Windows x64 staging and explicit trial with startup verification, CPU initial settings and rollback. Hosted Windows switch, CPU inference and rollback passed. Requires independent acceptance. |
| Stream isolation, cancellation and profile boundary | Verified software safeguards | Capped or interrupted streams hold the next preview for validation. Invalidated turns abort while reading and are rejected before commitment. Backend cancellation before first data is still subject to the HTTP deadline. Replay, speech and persistence checks remain required. |
| Bilingual scoped recall and attribution | Remotely verified in candidate run | 44/44 mechanical, 28 deterministic with zero model calls. Manual grade and retained ordinary presentation flaw in validation. |
| General bilingual physics explanations | Experimental, release blocker where incomplete | Revised evidence remains inside the existing optional guard. Cases with incomplete output or unsupported physics stay withheld. |
| Deterministic recall, identity, profiles and calendar | Remotely verified | Preserve previous full-name, birthday, bilingual recall, profile and calendar checks. |
| Handheld performance and Radeon acceleration | Physical evidence required | Preserve 15 W battery CPU control. Compare eligibility-gated GPU-first Vulkan and hybrid arms on matched Ally conditions. |
| Diagnostic export | Implemented | Bounded local JSON with safe fields, version/checkpoint, runtime sample, phase and voice timing, cache observation, and selection events. |
| Touchscreen, swipe, X/B, docking and typing | Retain accepted software baseline | Physical touch latency, swipe accuracy, controller and hotplug remain in acceptance. |
| ASR review, drafts and coordinated response | Retain accepted software baseline | Actual audible completion and physical ASR latency and critical-content review remain required. |
| Canonical package and updater rollback | Remotely verified fixtures | Runtime dependency remains separate. The physical in-app release/update/restart/recovery/rollback lifecycle remains mandatory. |
| Original 40 walking / 44 exercise frames | Preserved | Dimensions and exercise controls retained. |
| Additive four-direction walking | Release-blocking | Original frames retained. V1/V2 rejected. Artist-quality additions and independent visual review remain open. |
| Physical release readiness | Withheld | Integrated independent management review and eventual physical performance, animation and updater acceptance. |

[Validation](092_1EF5_VALIDATION.md) · [Worker handoff](092_1EF5_WORKER_TO_MANAGER_HANDOFF.md) · [Physical protocol](092_1EF5_PHYSICAL_PROTOCOL.md)
