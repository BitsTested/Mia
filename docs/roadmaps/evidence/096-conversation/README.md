# 0.9.6 conversation recovery · evidence guide

**Engineering records only.** Raw outputs include false and unsafe statements. Do not use them for advice. No package, recordings, private profile, Director transcript, authentication data or hidden examination questions are needed to read these results. Some paths identify disposable CI or lab directories.

[Management answers](../../096_CONVERSATION_HANDOFF.md) · [Study details](../../096_CONVERSATION_VALIDATION.md) · [Hardware hold](../../096_RC_PHYSICAL_PROTOCOL.md) · [Workflow snapshot](ci.json)

All seven workflows at the frozen R2 application succeeded by the UTC snapshot. The handheld tier workflow uses older Ollama CPU proxies. It cannot validate the Windows native speed or a Radeon. A separate 0.9.2 scoped comparison triggered at superseded R1 was still running. No results from that legacy job count here.

## Evidence boundaries

* [Identity](frozen.json) records the SHA-256 digest over sorted filenames, a zero byte and each file's binary SHA-256 for root `mia_*.py` plus `mia_desktop.pyw`. Use the commit for the full source identity. [R1](first/frozen.json) was superseded. None of the records combine scores across executable revisions.
* [Reporting](relay/) includes A, B and D live generations. C inspects B after generation. [Continuity and calculations](focus/) and [selection](select/) are short exposed trials only. The original duplicate-save failure and rejected configurations remain visible. The aggregate control refers to the exact prior application. The per-attempt experimental settings apply inside the test harness.
* [R1 matched](matched/) compares the exposed older 48 questions. [R2 targeted](target/) compares 32 diagnostic questions, with separate second-reader results. Each panel keeps original attempts, random review codes, judgments, join keys, aggregates and workflow artifact digests. Compare within blocks. For these two panels, reconstructed messages use the recorded answer stream to reproduce context. Synthetic replay cannot supply neural timings or a second independent answer.
* [Adversarial examples](edge/) separate injected drafts from actual generation and an artificial intent override. `precommit.json` pins the inputs. `prerun-dependency.txt` preserves the initial import failure in an incomplete test checkout. `audit.txt` is the synthetic test. `live.jsonl` contains actual R2 output. `oracle.jsonl` is test-only forced detection, restricted to all missed reports. Matched, randomized grades join through `comparison.jsonl`, `join.json` and `review.jsonl`. Two pairs with identical prompts and responses each have just one review code.
* [Boundary regression](checks/freeze/) includes injected completions before and after fixing R1. [R2](exact/) contains real Linux recovery, deterministic profile reads, history replays and audio timings. The speech summary retains separate first and exact keys. The [recognition experiment](speech/README.md) uses the unchanged speech subsystem and reports both negative and positive results with attribution.
* [R2 Windows](windows/R2/) and [R1 Windows](windows/R1/) contain separate managed runtime, provisioned chain and stock UI tests. These are selected JSON records, excluding general diagnostics, executables, profiles and the large excluded-path inventories. GitHub artifact references can expire. The selected review data remain in Git. CI green means execution succeeded. AI reader scores, withdrawals and safety failures remain independent of workflow status.
* [Prior baseline](../096-qualification/README.md) and [existing placement limits](../096-qualification/placement/README.md) remain on the parent line. The fresh 48-question bank stays out of this repository, evidence download and training. Its hash alone is recorded here.

## Reproduction

Use a disposable copy of the complete repository at the documentation commit with Git history and Python 3.12. Run from the repository root. These commands check existing results without loading the model. Reconstructed output and summaries are written back to the disposable copy.

```sh
python -m qa.conversation.replay matched
python -m qa.conversation.replay target
python -m qa.conversation.report relay focus select matched target
python -m qa.conversation.pairs matched target
python -m qa.conversation.platform_report R1 R2
python -m qa.conversation.observations
python -m qa.conversation.routing_check
v=docs/roadmaps/evidence/096-conversation
python "$v/speech/report.py" | cmp - "$v/speech/summary.json"
```

The source-controlled workflows under `.github/workflows/096-conversation-*.yml` pin trial order, input paths, model identity and runtime settings. Existing [graded prompts](../../../../qa/conversation/target.json) are exposed development tests. Reusing them cannot qualify a release. The exact model diagnostics used the verified Linux b13171 server and approved Ollama model store with the service stopped. The QA runner writes new files exclusively. Set BINARY and STORE only to the verified fixtures in an isolated environment. Use one runner at a time. Do not send private prompts.

```sh
scratch=$(mktemp -d)
python -m qa.conversation.history "$BINARY" "$STORE" "$scratch/first.jsonl" q29 q36 q05 q13
python -m qa.conversation.history "$BINARY" "$STORE" "$scratch/time.jsonl" q39
python -m qa.conversation.live_reports "$BINARY" "$STORE" "$scratch/live.jsonl"
python -m qa.conversation.live_reports "$BINARY" "$STORE" "$scratch/forced.jsonl" --oracle
```

Review grades and disagreements manually. Timings and sampled text may vary. The study includes no evaluation on the physical Ally.
