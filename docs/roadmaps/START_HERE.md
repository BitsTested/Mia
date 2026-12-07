# Active 0.9.2 engineering recovery

Branch `mia/092-performance-recovery`. Read [0.9.2 recovery roadmap](092_RECOVERY_ROADMAP.md), [1A report](092_1A_PERFORMANCE_DIAGNOSIS.md), [CURRENT](CURRENT.md), AGENTS, both master handoffs and latest PR22 disposition. Stop at independent 1A review.

---

# MIA — START HERE (permanent recovery entry point)

Owner directive, 2026-12-05: GitHub is the permanent source of truth for MIA development roadmaps and ChatGPT/Codex handoffs. Every new or recovered ChatGPT/Codex session must first consult `docs/roadmaps/START_HERE.md` on `main` in `BitsTested/Mia` to resolve the active development branch; then read this directory on that branch. Do not rely on expired chat history or an old checkout.

## Read in this order
1. [Current roadmap and assignments](CURRENT.md).
2. [Engineering policy](../../AGENTS.md).
3. [Detailed development handoff](../DEVELOPMENT_HANDOFF.md).
4. [Master Word handoff](../MIA_Development_Handoff_0.8.5.docx) (versioned checkpoint, not a substitute for current Markdown).
5. Inspect the actual current branch tip, changed files and CI logs; reconcile any changes newer than the roadmap.

## Coordination protocol
The owner directs and approves milestone advancement. ChatGPT establishes scope, acceptance criteria, independent review and handoff prompts. Codex implements, debugs, tests and commits. GitHub is the shared communication channel; neither collaborator has direct access to the other's uncommitted workspace. Coordinate assignments before editing. Preserve local uncommitted work, fetch the current branch, and avoid simultaneous edits to the same files. Never force-push or overwrite another collaborator's work.

Before each increment update CURRENT.md with the active assignment, responsible collaborator, relevant files and acceptance gates. After each increment record immutable code checkpoint, CI links/results, blockers, review disposition and next assignment. Preserve old version roadmaps in this directory as numbered archives; keep CURRENT.md authoritative. Update the detailed Markdown handoff after each increment and Word handoff at major checkpoints. When changing branches, update the main-branch START_HERE pointer in a documentation-only commit. Do not merge unvalidated application code into main simply to update the pointer.

For a new Codex prompt, construct the assignment from current repository evidence and unresolved roadmap gates. Do not repeat completed work, invent test outcomes, or promote unvalidated builds. Keep private facts and credentials out of the public repository.


## 1A independent disposition and 1B authorization — 2026-12-07
[Management review 7499157151](https://github.com/BitsTested/Mia/pull/23#issuecomment-7499157151) conditionally approved diagnostic-only head `fafe16aece9784e9343f3afa956c8c7b752cc921`. Correct comparison: 11 documentation/evidence paths, 9 commits ahead and zero behind immutable 0.9.0; six documentation paths, one commit ahead of PR22 parent. Exact-head [hosted CI 47937075527](https://github.com/BitsTested/Mia/actions/runs/47937075527), job 147040465686, Python functional/full regression, browser and deterministic battery steps SUCCESS; separate from 15 static source predicates. Median matched prefill/wall 94.529% per management recheck. Director authorized 1B only. Original sequence: 1B CPU/GPU/Vulkan/runtime; 1C prompt/context; 1D memory/conversation; speech orchestration deferred to 1E integration or separate authorization. Historical proposed reassignment superseded. Actual Ally access unavailable; first collect existing read-only performance report and /timings when available, no physical tuning until controlled baseline and management approval. Pinned models, CPU fallback, profiles, artwork and all prior failures remain. No merge, publication or 1C work. Word layout remains unverified.


## 1B runtime diagnostics checkpoint — 2026-12-07
Director authorized 1B after [independent 1A disposition 7499157151](https://github.com/BitsTested/Mia/pull/23#issuecomment-7499157151). Documentation corrections committed 6cd74f3078c58997818ba2405e86ade1372f384d; main pointer e9706c0767ae7615195df27b597730fe13c357c1. Instrumentation code `f0dea96692e56b1951b46e01e1ddeea40c6469a2` on PR #23. [Runtime diagnosis and reproducible physical protocol](092_1B_RUNTIME_DIAGNOSTICS.md). New explicit read-only runtime baseline separates pinned digest, residency, allocation, ownership/generation, requested options and bounded observed backend evidence; utilization unknown, no tuning. Eleven focused tests added, no old tests changed. Exact-head push/PR cognitive runs 47943273739/47943282792 SUCCESS (400/401 with one platform skip, 11 new tests, browser 11/11, battery 33/33); Linux handheld proxy 147062037462 SUCCESS. Desktop 47943273781 and Windows/live CPU handheld jobs 47943273678 pending at snapshot (optional managed-runtime skipped). Direct checkout DNS unavailable; no physical Ally access or controlled hardware baseline. Historical CPU/prefill and physical failures preserved. No defaults, models, art, memory, speech, prompt or version changed; Lean experimental. 1B instrumentation submitted, tuning/physical acceptance deferred. Stop for independent management review and terminal CI; 1C prompt/context, 1D memory/conversation, 1E integration not authorized. No merge or publish. Word layout unverified.


## Independent 1B management review — 2026-12-07
**CORRECTIONS REQUIRED; do not advance to 1C.** Reviewed code `f0dea96692e56b1951b46e01e1ddeea40c6469a2`, docs `f330cca472ade23a3384696a6450be4b008447f7` on PR #23. All named CI terminal success: Windows 401/401; Linux 400/401 (Windows Job Object skip); 11 new probe tests, JS 11/11, battery 33/33; both native desktop jobs pass; optional managed-runtime skipped. Five live CPU tiers 50/50 scored +15 manual review, but generic turns 33.508–141.445 s; no Ally proof. [Independent report and corrective assignment](092_1B_MANAGEMENT_REVIEW.md). Source gap: latest runner generation lacks explicit model identity/digest binding; two matching /ps samples and single residency do not establish which model produced runner log evidence. Require conservative unknown absent binding, semantic endpoint validity separate from transport, actual EngineEvidence multi-model/stale tests and focused new menu dispatch regression. No tuning or changes outside 1B.1, no code approval or 1C until independent corrective review and director authorization. Physical baseline, backup/rehearsal, GPU/CPU fallback, real speech and all prior failed gates remain. Word XML CRC checked; visual layout unverified. Keep pinned model/voice, approved art, memory, defaults and immutable 0.9.0 unchanged.
