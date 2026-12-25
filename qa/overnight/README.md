# 0.9.6 overnight laboratory

All sessions use synthetic profiles. No public update or general playtest. Keep these development prompts out of independent qualification. No transcripts from the owner are required.

## Identify the executable before measuring

Use the tracked [Windows target workflow](../../.github/workflows/096-overnight-target.yml) and its sibling controls and transfer workflows at `5e81243bf9a697a7c3e0e8f2573789fb031f4c99` as the exact invocation records. The old tree is `4d8aaa94226628d249ae29a1da7a623b6a5fb76d`. Its QA fixtures are added outside the application. Each job validates the runtime ZIP and extracted files, obtains the pinned GGUF, uses one engine at a time, and alternates the starting arm by Windows worker. The stress workflow at `5c39609` asserts a zero application and assets diff from the frozen revision before starting. Hosted workers can differ. Compare within panels and workers, never by subtracting results from independent jobs.

Pilot, resolve and project are disposable experiments on the control. Their prompt formatting tests are intentionally isolated from the installed code. The project arm uses only curated inputs that satisfy its premise. Its slot assumptions are unsafe outside that laboratory. In the application the subject join requires distinct, unambiguous labels and a narrowly recognized change. Any other structure stays on the previous path.

## Reproduce scoring

From the repository root on Python 3.12 with assertions enabled, extract only the evidence ZIPs to an empty scratch directory. Results include incorrect and dangerous model answers. Do not use them as advice. For example, set OUT to the absolute path of that directory.

```sh
for p in pilot resolve project target controls transfer stress; do
  python -m zipfile -e "docs/roadmaps/evidence/096-overnight/$p.zip" "$OUT/$p"
  python -m qa.overnight.review "$OUT/$p" "$p"
  python -m qa.overnight.review "$OUT/$p" "$p" reader
done
for p in target controls transfer stress; do
  python -m qa.overnight.review "$OUT/$p" "$p" second
  python -m qa.overnight.compare "$OUT/$p" "$p" reader
done
```

Cards include previous generated answers as context, separate from user evidence. Identical cards are scored once per reader then expanded through the key. The previous replies are never ground truth. Read the per-code grades and the raw candidate and control JSONL files. Summaries count a strict pass only for a full, single-call neural answer with a normal stop, a strict grade and no delivered critical failure. Rejections, incomplete answers, faults and non-neural paths cannot earn a strict pass. Grading is model-assisted and is not expert high-stakes review.

Each paired summary validates the case fingerprint, input identity, worker, application, runtime, seed, temperature, one runner and shutdown. The additional comparison checks sampling options and attributes prompt differences to user/system input or changed history. Equal prompts can still give different outputs. Comparisons use actual session elapsed time through response validation. Window presentation and spoken readiness are separate.

## Additional checks

* With a trusted, already provisioned b13171 llama-server and the original MIA-managed model store, `python -m qa.overnight.templates "$SERVER" "$STORE" "$OUT"` checks native template parity with the four extracted panels. It performs no additional conversation. The audit reports SHA-256 per rendered prompt.
* For the older-topic trial on the control, use the topic module from commit 5a3466a in the control tree. For the count trial use 6e4e8e1 and the topic change alone as described in validation. Run each as `python -m qa.overnight.topic "$SERVER" "$STORE" "$EMPTY_DIR"` or `python -m qa.overnight.counts "$SERVER" "$STORE" "$EMPTY_DIR"`. Use separate, empty output directories. Their arm names have different interpretations, documented in validation.
* Extract platform.zip and run `python -m qa.overnight.window "$OUT/platform"` to cross-check Windows update receipts, installed application, session, timing and grades. The full package inventory is abbreviated with its original hash and size. No installer is included.
* See the [voice study](../../docs/roadmaps/096_OVERNIGHT_SPEECH.md) and [device record](../../docs/roadmaps/096_OVERNIGHT_DEVICE.md) for their separate replay procedures. The isolated device kit remains undistributed.
