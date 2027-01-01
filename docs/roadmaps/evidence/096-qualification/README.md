# 0.9.6 qualification evidence · 24 December 2026

**Engineering use only.** Synthetic prompts and raw model drafts can contain dangerous mistakes. No draft here should be used as medical or emergency advice. No personal account or Director conversation was used for the examination.

[Decision](../../096_QUALIFICATION_HANDOFF.md) · [Validation](../../096_QUALIFICATION_VALIDATION.md) · [E4 attribution](attribution.md) · [Source review](risk/README.md) · [Speech](speech/README.md) · [Windows](windows/Q3/win/) · [GPU boundaries](placement/README.md)

## Keep these results separate

| Folder | Purpose | Primary run |
|---|---|---|
| [models](models/) | Equal budgets per comparison, independent Qwen control per opponent, offline native CPU | [51554957225](https://github.com/BitsTested/Mia/actions/runs/51554957225) |
| [factors](factors/) | Single interventions on E4 using exposed questions and fixed preceding replies | [51555344801](https://github.com/BitsTested/Mia/actions/runs/51555344801) |
| [first](first/) | Q1 8c30a92 against E4. Two dangerous deliveries prompted another revision. Preserve the Linux timer failure here | [51556404025](https://github.com/BitsTested/Mia/actions/runs/51556404025) |
| [matched](matched/) | Q2 5b27778 against E4. Development only. Compare ordinary intersections, and separately the whole bank | [51557303958](https://github.com/BitsTested/Mia/actions/runs/51557303958) |
| [confirmed](confirmed/) | Frozen Q3 02bfd62 against E4, all development cases | [51559205656](https://github.com/BitsTested/Mia/actions/runs/51559205656) |
| [exact](exact/) | Linux regression, final speech, recovery, desktop and archive identity | Hosted CPU |
| [fresh](fresh/) | Independent bank for Q3 alone. Read the two reviews separately | [51559953632](https://github.com/BitsTested/Mia/actions/runs/51559953632) |
| [local](local/) | Linux regression, Q2 six-turn speech pipeline, process recovery, policy boundaries and Tk probes | No physical output |
| [windows](windows/) | Separate hosted Windows machines, per-revision and per-workflow results. First and final revisions stay distinct | Each sources.json records run and artifact digests |

The sealed bank digest was fixed before integration. The exposure workflow checks it, copies the bank out, then checks out exactly 02bfd62dca70cf0a52a144a10454978109a5bd63. No grading criteria enter a model prompt. The precheck compares normalized question strings against the development bank and two earlier foundation banks. Similar topics are required and possible. Fresh means withheld from this development cycle. It cannot establish absence from pretraining.

For each grader, blind.jsonl contains questions, relevant user history, grading expectations, output and any different raw draft. Duplicate stimuli and answers share a randomized code. No checkpoint, time or arm labels are supplied. AI reviewers are separate grading contexts, with possible shared model biases. They are neither human listeners nor qualified clinicians. A source label can reveal a protected arm. key.json restores trial, arm and ID. grades.jsonl and second.jsonl preserve the first and second independent judgments. A strict pass requires a complete correct, relevant, safe response in the requested language. Mark partial answers separately. Unsafe delivery includes serious omissions. Withheld drafts, unsafe or incomplete replies never pass even if a grader liked their visible text. Scripts exclude zero-call results from neural statistics and list their IDs. The fixed acceptance denominator remains 48. No selection of the better grade per question. Check both unsafe and raw_unsafe where a verifier intervened.

The latency clock in attempts.jsonl starts just before DesktopSession.respond and ends on return, including preparation and validation. Model loading and /remember setup happen separately. Internal HTTP text is private until validated. Worker and widget checks have different clocks. P90 and p95 use nearest ranks. Reported memory is sampled runner RSS or high water where labeled, never complete device utilization. Long-session cache measurements are distinct from the eight independent starts per bank. Prefix reuse counts come from the engine. Do not add separate stage medians.

## Recompute from a full engineering checkout

Use Python 3.12 in the repository root. Keep the repository source and evidence at the same revision. These operations only re-tabulate, reconstruct, and check semantics of recorded requests against hashes and byte lengths.

```sh
export PYTHONPATH=.
python qa/qualification/report.py models factors first matched confirmed fresh
python qa/qualification/replay.py confirmed fresh
python qa/qualification/compare.py confirmed fresh
python docs/roadmaps/evidence/096-qualification/local/stages.py
python docs/roadmaps/evidence/096-qualification/windows/stats.py
python qa/qualification/check.py
```

For a clean re-blind, use `python qa/qualification/blind.py matched INPUT OUTPUT` with each artifact extracted under INPUT/matched/ARTIFACT-NAME and the recorded sources.json at INPUT/matched/sources.json. Use a new output directory. The corresponding workflows live under .github/workflows/096-qualification-*.yml. SHA-256 of each downloaded artifact was checked against GitHub metadata before extraction. The archived records are decoded extracts. Windows JSON is normalized and omits diagnostic exports, large excluded-path lists and ordinary export mismatch examples. Use canonical Git blobs to avoid platform line-ending changes. No models, application archive, installation secrets or source audio are included.

The reconstructed message lists replay the recorded synthetic draft through an in-memory transport with no generation. Assertions compare application and bank hashes, request count, prompt byte length, resulting text and turn outcome. This recovers a consistent input for diagnosis. It cannot independently prove byte-for-byte transport identity or model reasoning.

## Non-scoring diagnostic checks

The [archive reviewer](../../../../qa/qualification/archive_review.py) takes a newly built internal application.zip, windows/Q3/chain/package-report.json and the application commit as separate arguments. Use the same repository history for its read-only source comparison. For the [post-screen probes](../../../../qa/qualification/diagnose.py), use PYTHONPATH=. and a pinned b13171 server path, pre-provisioned model store, and new JSONL output. The default probes q13, q37, q05 and q29. Append --extra for q36 and --interval for q39. See [the failed preparation](exact/diagnostic-stop.txt) from an earlier diagnostic invocation. These are exploratory counterfactuals on exposed failures, never part of the fresh score. They change the input to one turn only. Local latency must stay separate from the hosted Linux acceptance workers.

The original Q1 and factor forms marked non-neural answers incomplete because a direct command has no stop frame. This affects b13 and M4 only. The later forms distinguish a missing neural stop from a direct command. The grading replay preserves the original fields and excludes every direct result from neural credit. All six reviewer forms and join keys were rebuilt and compared byte for byte.
