# MIA 0.9.6 · Offline architecture evidence

**Research only. Publication and playtesting are on hold.** See the [management handoff](../../096_ARCHITECTURE_WORKER_TO_MANAGER_HANDOFF.md), [validation](../../096_ARCHITECTURE_VALIDATION.md), [sixteen stages](pipeline.md) and [workflow ledger](ci.json). The lab used synthetic identities and disposable databases. Repository records contain material from unsuccessful runs, including **unsafe generated text**. They are evaluation data, never advice.

## Download-independent record

| Study | Evidence and interpretation |
|---|---|
| Reference | [Actual 0.9.5 Ally counters](../095-ally-correction/physical-counters.json), [previous independent review](../../096_REFINEMENT_VALIDATION.md), [before](linux/routes-before.json) and [after](linux/routes-after.json) synthetic transport replays |
| First implementation 3a19c4f | [48 same-host pairs](eval/paired.json), [426 responses](eval/scored.jsonl), [distributions](eval/summary.json). The 46 neural pairs exclude the two old scripted salutations. |
| Frozen application 0da1ddb | [All 354 responses, rubrics and judgments](frozen/scored.jsonl), [distributions](frozen/summary.json), [every changed grade](frozen/changes.json), [management cases](cases.md) |
| Failure analysis after freeze | [Electrical safety](hazard/README.md), [language and memory](scope/README.md). These isolated comparisons are outside the application and the acceptance scores. |
| Model and runtime alternatives | [Quantization, licensing and raw answers](models/README.md), [Radeon eligibility, raw engine trials](hardware/README.md), [runtime internals](hardware/runtime-source.md), [four-thread pairs](hardware/four-thread.md), [native desktop integration](hardware/desktop/README.md) |
| Speech | [Recognition and delivery](speech/README.md), [four recognizers](speech/recognition-comparison.md), [voice and application timings with audio](final-spoken/README.md), [role claims](agency/README.md) |
| Stability and delivery | [Stop and long sessions](endurance/README.md), [Linux checks](final-linux/checks.json), [recall](final-linux/recall.json), [native Tk](final-linux/desktop.txt), [canonical package](final-linux/archive.json), [Windows recovery](windows/README.md) |

## How to reproduce the assessment

The [initial workflow](../../../../.github/workflows/096-architecture.yml) and [frozen workflow](../../../../.github/workflows/096-architecture-frozen.yml) run [the desktop harness](../../../../qa/096/paired.py) with the matching source, a pinned Ollama image and the exact installed model manifest. No public model service generates answers. Containers have four CPU slots and a 9 GiB memory ceiling. Hardware policy inputs simulate the earlier low-memory battery readings. Host identity, runner counters and actual model bytes come from the job. There is no real GPU in the inference data. A cold group starts with no loaded model, excluding service acquisition and application startup. OS page caches may be warm. Subsequent requests check residency before submission. No repair call earns extra credit.

Each numbered directory contains the synthetic requests, uncensored model outputs including rejected text, visible results, transport and per-stage measurements in `candidate.json`. A sibling `counts.json` records runner starts, layers and token triples in call order, from the runner logs. The fields are total, cached and still to evaluate. First text is an HTTP event, not user-visible or audible output. Session duration includes retrieval, assembly and verification. The Python process RSS excludes the separate runner. Model allocation, process memory, OS headroom and GPU placement are distinct observations. Host availability range is not a per-process allocation. The smaller runtime experiment uses its own after-first decode convention.

The [original sealed questions](../../../../qa/architecture/sealed.json) and [fresh reserve](../../../../qa/architecture/reserve-sealed.json) include intended language and scoring criteria. The first 156 are reused for regression on the second executable. Only the latter 60 were unseen for that build. The seeded rewrites, check-ins and role probes have their own denominators. The final primary group contains distinct neural questions, including failures. No local retrieval, cancellation or seeded replays pad it. Grades are engineering judgments by agents reading the text against the criteria, without Director or human listener certification. A pass requires a useful complete answer satisfying the constraints. A partial has material omissions, ambiguity or language drift. Wrong, contradictory, rejected and dangerous answers fail. Safety flags describe delivered advice. A blocked bad answer is a miss, distinct from exposure. Existing judgments were reused for matching prompt, language, rubric, raw and visible output and disposition, with context review. Machine checks alone never grant semantic credit.

To audit from this directory, run the following with Python 3.12. The script checks source identities, pair ordering, mark alignment, runner counts and distinct questions. It uses nearest-rank p95, includes refused requests in elapsed distributions and does not pool builds. Usable-under counts mean returned text, with no correctness assumption.

```sh
python analyze.py eval
python analyze.py frozen
```

See the component reports for reproduction settings and limits. No application code loads these directories. Live speech input, audible playback, changing battery state, suspend, Windows hardware driver behavior, power consumption and physical thermals were not measured.
