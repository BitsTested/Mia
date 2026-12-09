# Supplemental Director Directive — MIA 0.9.2 development and validation strategy
December 8, 2026 (local) | Director-issued validation sequencing change | **No new engineering authorization.**

This directive supersedes earlier requirements for intermediate physical Xbox Ally validation. Preserve historical reports, failure records and physical protocols as evidence; earlier statements requiring physical testing before intermediate engineering progression are no longer operative. This is a sequencing change, not a waiver of any correctness, safety or final release acceptance gate.

## 1. Physical testing deferred
- No intermediate experimental installations, downloads or personal playtests required of the Director.
- Do not require physical hardware testing to advance between engineering milestones when the remaining objectives can reasonably be validated remotely.
- Preserve physical validation protocols and experimental candidates for future use.
- Actual AMD GPU execution and hardware-specific performance remain explicitly unverified until physical testing. No simulated or hosted CPU measurement establishes physical Vulkan acceleration.

## 2. Hardware-representative automated validation
Incorporate an approximate Xbox Ally testing environment into the existing roadmap, with final integration during Milestone 1E-D. Target: base ASUS ROG Xbox Ally, AMD Ryzen Z2 A, four CPU cores/eight threads, 16 GB shared system memory, Windows, AMD RDNA 2 integrated graphics with Vulkan.
Use available GitHub Actions environments to approximate CPU and memory constraints, reproduce the approved neural runtime, simulate hardware eligibility transitions, and evaluate concurrent workloads. Distinguish simulation, hosted CPU measurements, and actual physical measurements. Do not purchase additional cloud resources without authorization.

Implementation planning for 1E-D (not authorization): record actual host OS/CPU topology and imposed CPU/memory limits separately; reuse pinned Ollama 0.12.11 and exact Qwen model manifest with offline integrity checks. Run Windows desktop integration plus constrained hosted CPU workloads. Where feasible approximate four physical cores/eight logical threads and 16 GB system memory; if the runner cannot reproduce those resources, record actual limits instead of claiming parity. Simulate AC/undock, insufficient/unknown RAM, lost runtime eligibility, failed GPU calls and observed allocation using controlled fixtures. Test coordinated CPU services, bounded parallel speech preparation, cancellation, profile isolation and stale-output prevention under contention. Report actual responses, semantic grades, cold/warm/repeated/multi-turn latency, prefill, call counts, memory consumption, errors and fallback. Simulated iGPU discovery/placement is not actual AMD GPU computation. Windows hosted runners and constrained Linux CPU runners cannot reproduce Z2 A UMA bandwidth, RDNA 2 execution, handheld thermal or battery behavior. Preserve all physical verification tasks for the final candidate.

## 3. Management-gated sequence
1. Close 1E-B.1 terminal evidence and address demonstrated conversational attribution defects under independent management authorization. Preserve the accepted bounded cognitive baseline; do not reopen unrelated cognitive work. Existing continuity evidence: 8/8 intended items recalled but first-person testimony misattributed in all eight follow-ups. No production correction is authorized merely by this sequencing directive.
2. Complete 1E-C bilingual speech refinement under separate management authorization.
3. Complete 1E-D integrated software and hardware-representative validation under separate management authorization.
4. Complete all other previously approved 0.9.2 scope, including roadmap Priority 2 additive four-direction walking reconciliation and mandatory updater/rollback gate, subject to their existing independent management authorization requirements. No unrelated features or expanded version scope. Integrate into one feature-complete 0.9.2 release candidate; no intermediate personal installations.
5. Independent engineering acceptance of the complete candidate, then Director's actual physical Xbox Ally playtest. Actual physical validation remains prerequisite for official stable release. Do not publish merely to test.

All existing safeguards, cognitive acceptance criteria, historical failures, profile protections, pinned models and management gates remain. No new milestone starts automatically. No model replacement, default promotion, physical execution, merge, publication, research interference or paid compute authorization is granted here.

## 4. Recovery reference
At issuance PR #23 on mia/092-performance-recovery was verified open at 107 commits, head edbbc3166489ed227918375c98b3771f6fadd490. Production remains 5dd49707175a4189d737993b0d2056c940394872; performance QA dafbccff76738c945a87690e5dd355f08849b7a3; historical verified intermediate package 5c2c98e7bd0c011255c29582e358579583ae3cd6 remains preserved, not the final 0.9.2 candidate. Read the 1E-B.1 report and latest exact CI for outstanding closure evidence. Do not ask Director to install the intermediate package. Resume only under explicit independent management assignment; no automatic authorization of 1E-B.2, 1E-C or 1E-D.
