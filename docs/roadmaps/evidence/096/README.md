# 0.9.6 evidence index

[Validation](../../096_VALIDATION.md) · [Handoff](../../096_WORKER_TO_MANAGER_HANDOFF.md) · [Procedure](../../096_PHYSICAL_PROTOCOL.md)

| Question | Evidence | Scope |
|---|---|---|
| What happened on the white Ally? | [Sanitized counters](../095-ally-correction/physical-counters.json) | Physical **0.9.5** only. Original text unavailable. |
| Did the corrective path survive the same prompt load? | [Released](pipeline/isolated095.json), [corrected](pipeline/isolated096.json) | Synthetic reproduction of 1,974 new tokens on the old route, same question on the new route. Real model, Linux CPU. |
| Was there a semantic improvement? | [Paired comparisons](conversations/README.md), [24 new questions](../../096_ANSWERS.md), [advice failures](conversations/safety/README.md) | 168 distinct prompted cases. See per-answer judgments and both generations. No broad readiness inference. |
| Did conversation state hold up? | [20 turns](pipeline/extended.json), [review](pipeline/extended-review.json), [interruption](pipeline/interruption.json), [offline simulation](pipeline/soak.json) | Real neural turns and interrupted request. Separate simulated long-run workload. |
| Did recall remain local? | [Two-profile recheck](recall/retested-recall.json), [history reconstruction](recall/final-names.json) | Real SQLite, synthetic identities. Separate from neural timings. |
| How did acceleration behave? | [Memory admission](hardware/ally-policy.json), [pressure](hardware/ally-stress.json), [Windows](windows/) | Synthetic RAM and power scenarios and real hosted CPU. GPU bytes do not measure GPU utilization. |
| How did speech and the interface behave? | [Audio](speech/SPEECH.md), [active render trace](animation/README.md), [keyboard test](animation/keyboard/README.md), [instrumented smoke](animation/observed-smoke.json) | Real ASR and synthesis with recorded input. Virtual display and simulated keys. No physical microphone or speaker. |
| Can stock update and roll back? | [Final receipts](update/c70d145/), [manifest rejection](update/first-error.txt), [desktop poll failure](update/c70d145/desktop.txt) | Controlled delivery on Windows and Linux. Large dependency acquisition tested separately. |
| Where are the CI records? | [Release source](ci/c70d145.json), [initial app](ci/initial-app.json), [manifest fix](ci/d3fe0f8.json), [second review](ci/3c33228.json), [tests](ci/tests.json), [legacy controls](ci/legacy-comparisons.json), [artifact links and digests](ci/artifacts.json) | Inspect outcomes and failures. The legacy hosted jobs still use older runtime and prompt modes. GitHub artifacts are temporary. |

The example profiles are fictional. No original owner transcript, voice recording, model weights or private database accompanies these records. QA-only harnesses are excluded from the canonical application. Scripts ending in .py.txt are stored as reproducibility notes.
