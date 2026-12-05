# MIA — permanent development startup index

**Owner directive (2026-12-05):** Every new or recovered ChatGPT and Codex development session must start here. This stable path on the default branch is the canonical locator for active MIA roadmaps and handoffs.

Active development branch: `mia/0.8.5-updater-reliability` (verify current tip before editing).

- [Active startup and coordination guide](https://github.com/BitsTested/Mia/blob/mia/0.8.5-updater-reliability/docs/roadmaps/START_HERE.md)
- [Current roadmap, assignment, review gates and blockers](https://github.com/BitsTested/Mia/blob/mia/0.8.5-updater-reliability/docs/roadmaps/CURRENT.md)
- [Engineering instructions](https://github.com/BitsTested/Mia/blob/mia/0.8.5-updater-reliability/AGENTS.md)
- [Detailed Markdown development handoff](https://github.com/BitsTested/Mia/blob/mia/0.8.5-updater-reliability/docs/DEVELOPMENT_HANDOFF.md)

Read the current roadmap and handoff, inspect the latest commits and CI, and prepare a Codex prompt for the next unresolved assignment. ChatGPT handles architecture, independent review and QA; Codex implements, tests and commits; the owner approves progression. Preserve uncommitted work and avoid overlapping edits. Do not assume a checkpoint is the latest tip.

When the active development branch changes, update this pointer in a documentation-only commit. Do not merge application changes into main merely to refresh this index. Keep `docs/roadmaps/` as the permanent location across versions; archive old roadmaps rather than losing history. Never expose private memory or credentials, and never publish a release without the owner's authorization and required acceptance gates.
