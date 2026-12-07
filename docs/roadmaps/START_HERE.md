# MIA — permanent development startup index

**Owner directive (2026-12-05):** Every new or recovered ChatGPT and Codex development session must start here. This stable path on the default branch is the canonical locator for active MIA roadmaps and handoffs.

**Director release naming directive (2026-12-06):** The significant update previously planned as 0.8.5 will be released as **0.9** instead, subject to all existing acceptance gates and explicit publication authorization. Existing 0.8.5 branch names, candidate identifiers, historical evidence, and migration baselines remain valid; do not rename branches, rewrite history, or change runtime version/update metadata merely to record this decision. Carry the new release target into the active roadmap and both master handoffs at the next engineering checkpoint. Before release, validate version comparison, manifests, updater and rollback for the new version. The subsequent artwork/animation release will be assigned a version separately by the director.

Active isolated assignment branch: `mia/6-integrated-regression` (verify current tip before editing).

- [Active startup and coordination guide](https://github.com/BitsTested/Mia/blob/mia/6-integrated-regression/docs/roadmaps/START_HERE.md)
- [Current roadmap, assignment, review gates and blockers](https://github.com/BitsTested/Mia/blob/mia/6-integrated-regression/docs/roadmaps/CURRENT.md)
- [Engineering instructions](https://github.com/BitsTested/Mia/blob/mia/6-integrated-regression/AGENTS.md)
- [Detailed Markdown development handoff](https://github.com/BitsTested/Mia/blob/mia/6-integrated-regression/docs/DEVELOPMENT_HANDOFF.md)

Authoritative integration remains `mia/0.8.5-updater-reliability` at `3d051cf4b910eb3cb27fb3445161b7ac004ebd7a`. Milestone 4C research accepted, speech acceptance FAILED and deferred to Milestone 6 only. [PR #20 research evidence](https://github.com/BitsTested/Mia/pull/20) remains isolated and unmerged at `981397ae045a6f6d27b15fd67dccbab7017727fb`; do not integrate candidate programming. Whisper Base retained. Director authorized exact PR21 integration. Milestone 6 investigation accepted, release acceptance FAILED; director authorized bounded 6.1 corrections following [PR22 management disposition](https://github.com/BitsTested/Mia/pull/22#issuecomment-7469650987). Review PR22 and [6.1 report](https://github.com/BitsTested/Mia/blob/mia/6-integrated-regression/docs/roadmaps/6_1_FINAL_BLOCKERS.md); MIA 0.9 target uses canonical version 0.9.0 for legacy updater compatibility. No physical acceptance or publication authorization.

Read the current roadmap and handoff, inspect the latest commits and CI, and prepare a Codex prompt for the next unresolved assignment. ChatGPT handles architecture, independent review and QA; Codex implements, tests and commits; the owner approves progression. Preserve uncommitted work and avoid overlapping edits. Do not assume a checkpoint is the latest tip.

When the active development branch changes, update this pointer in a documentation-only commit. Do not merge application changes into main merely to refresh this index. Keep `docs/roadmaps/` as the permanent location across versions; archive old roadmaps rather than losing history. Never expose private memory or credentials, and never publish a release without the owner's authorization and required acceptance gates.
