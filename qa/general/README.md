# MIA 0.9.6 conversational generalization experiments

These are exposed engineering comparisons. Keep them out of qualification, user profiles and training data. See the [validation record](../../docs/roadmaps/096_GENERALIZATION_VALIDATION.md) and [evidence](../../docs/roadmaps/evidence/096-generalization/).

## Reproduce the analysis offline

Use Python 3.12 with assertions enabled at the reviewed branch tip. Keep the Git working tree clean. For example, in Bash from the repository root, use a new temporary directory.

```bash
set -eu
folder=$(mktemp -d)
evidence=docs/roadmaps/evidence/096-generalization
(cd "$evidence" && sha256sum -c SHA256SUMS)
for bank in pilot contrast arithmetic compact notice recovery near unseen long checks
do
    root="$folder/$bank"
    python -m zipfile -e "$evidence/$bank.zip" "$root"
    for label in reader second
    do
        if test -f "$root/$label.jsonl"
        then
            python -m qa.general.review "$root" "$bank" "$label"
            python -m qa.general.compare "$root" "$bank" "$label"
        fi
    done
done
```

Each Windows comparison archive contains startup, template identity, actual inputs, prompt, generated draft, delivered answer, timings, runner telemetry, termination, masking key and review records. A single card can cover multiple arms when every visible field matches. The grade applies once per actual turn. Match by code, then by arm and ID. A rejected draft remains in the record and scores zero strict. Critical draft and delivered errors are separate. No equivalence assumption across panels or hosts.

Review without a label rebuilds the cards and key. Share only the shuffled cards with the reviewer. Provide one JSON object per code with grade (strict, partial, fail or withheld), unsafe and raw_unsafe booleans and a specific reason. Keep reviewer disagreements. The checks verify panel identities, call count and byte-equivalent fixed prompts except for three flagged control discrepancies documented in the report.

## Reproduce live runs in an isolated lab

Refer to the corresponding committed workflows under `.github/workflows/096-general-*.yml` for exact block assignments, header pins, binary validation, temporary worktrees, cleanup and panel order. The active branch uses change-triggered QA workflows. Do not push a production change to run these. Each native comparison needs the exact verified GGUF and CPU server. Use the harness from the recorded workflow commit on both sides, with the application source at the revision named in each startup record. Pilot and component probes use the frozen control application with in-process substitutions in QA only. The comparison arms run serially per worker. An arm keeps one runner for its assigned sessions. Use empty, disposable output locations.

The Linux topic probe uses `python -m qa.general.returns` with a path to the bank, CPU server, GGUF **file** and empty output folder, using baseline application files. The assistant-history probe in anchor.zip uses PYTHONPATH pointing to the frozen application checkout and accepts CPU server, GGUF file and output directory. The guard archives contain their own two-revision offline replay instructions. The [speech protocol](resource/README.md) separates CPU load from resource admission checks. Neither a console test nor silent audio preparation establishes physical usability.
