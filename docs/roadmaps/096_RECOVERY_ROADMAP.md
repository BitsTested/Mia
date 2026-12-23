# MIA 0.9.6 · Recovery roadmap

23 December 2026 · Owner feature freeze · **Hold for independent review**

[Management handoff](096_WORKER_TO_MANAGER_HANDOFF.md) · [Engineering validation](096_VALIDATION.md) · [Fresh paired responses](096_ANSWERS.md) · [Rehearsal](096_PHYSICAL_PROTOCOL.md)

Recover **mia/095-performance-recovery** at the newest non-divergent head. App source [c70d1451fb8079f16a392be9735d75e812278f58](https://github.com/BitsTested/Mia/commit/c70d1451fb8079f16a392be9735d75e812278f58) follows the December 18 [handoff](095_ALLY_CORRECTION_WORKER_TO_MANAGER_HANDOFF.md) and retains [the original hardware evidence](evidence/095-ally-correction/physical-counters.json). The latest live update is 0.9.5. Do not replace that tag, publish, merge into production or change the owner's device. The review archive is pinned to the app source, independent of later evidence commits.

## Recovery order

1. Read [the performance mandate](095_PERFORMANCE_RECOVERY_MANDATE.md), [engineering rules](../../AGENTS.md), handoff and [hardware and test limits](096_VALIDATION.md). Fetch the branch and preserve local edits before any source change.
2. The first unresolved software objective is safe handling of a new exclusion after earlier suggestions. Start with [the actual request for #62](evidence/096/conversations/review/diagnostic-context.json), [six unsuccessful paired probes](evidence/096/conversations/safety/README.md) and new held-out prompts. Avoid guarantees of safety, invented resources or changes of language. The failed prompt experiment is outside the application. Verify the generated messages, memory, speech and language switch together. Preserve the frozen model and offline safeguards.
3. Then address cases where the operator's original facts or later corrections drop out of a long conversation. Trace #130, #132 and #144 separately from #214 and #226. Keep the relevant original user statements and correction chain without reattaching unrelated preferences, device data or old advice. Retain the small runner and one inference call. Review all nine composite regressions and the first-round failures. Do not add per-question answers.
4. Speech review remains mandatory. Prioritize dropped negatives, names, mixed speech and noisy utterances. Keep all approved assets. Use the [instrumented desktop trace](evidence/096/animation/README.md) for missed samples and measure actual touchscreen, presentation, speaker and resume behavior if hardware access is approved.
5. After review and specific permission, use one isolated [base Ally examination](096_PHYSICAL_PROTOCOL.md). Record memory, layer placement and compute activity on AC and 15 W battery. A blocked trial is evidence. Keep CPU fallback. Recheck recovery, preference and synthetic-memory survival. Do not equate physical examination with publication approval.

## Evidence policy

Reuse the existing measurements. [Paired evidence](evidence/096/conversations/README.md) explains selection of the two sets of matched jobs, including timeouts. [The archive](evidence/096/README.md) separates hosted Windows, Linux, real inference, prerecorded speech, simulated device state and real owner data. Keep failed runs. A source change invalidates the release digest. Rebuild the canonical ZIP and bridge and test with the actual stock 0.9.5 source before any replacement candidate.
