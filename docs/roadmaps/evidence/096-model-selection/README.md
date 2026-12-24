# Model selection evidence · 24 December 2026

[Decision](../../096_MODEL_SELECTION_HANDOFF.md) · [Analysis](../../096_MODEL_SELECTION_VALIDATION.md) · [Peer source review](PEER_REVIEW.md) · [Model identity and licenses](MODELS.md) · [Computed results](results.json) · [Actions snapshot](ci.json)

These are synthetic test conversations. Some generated answers contain dangerous errors. Do not follow them as advice. The exercise includes no owner messages or private profile records. No binaries are distributed.

## Provenance

The model-independent source is [91da30d](https://github.com/BitsTested/Mia/commit/91da30d25cb5154ecca812e7076a7873b1e11529). The QA branch started at [3d58c1d](https://github.com/BitsTested/Mia/commit/3d58c1d085bad78df6186b42c00f849ddd325369). The SHA-256 over the sorted names, NUL separators and binary digests of all root mia_*.py files and mia_desktop.pyw is `0ed0644b6646f973eb6d37e0e77bc8c876de1519df82872630e1b8e1295fb29f`. The scripts check the frozen application separately from the harness revision. No lab imports ship in MIA.

| Record | QA revision | Actions run | Scope |
|---|---|---|---|
| [screen](screen/sources.json) | 438970a | [51577240305](https://github.com/BitsTested/Mia/actions/runs/51577240305) | Failed Gemma template check in four jobs. Preserve startup rows and the other three complete arms. |
| [gemma](gemma/sources.json) | 315bf07 | [51577826658](https://github.com/BitsTested/Mia/actions/runs/51577826658) | Repaired Gemma with a newly measured Qwen control |
| [extend](extend/sources.json) | d71470f | [51578170717](https://github.com/BitsTested/Mia/actions/runs/51578170717) | Eight matched sessions of three turns each, five arms |
| [switch](switch/sources.json) | 35a24d2 | [51578401611](https://github.com/BitsTested/Mia/actions/runs/51578401611) | Two six-turn sessions with two resident controls and one serial policy |
| [memory](memory/sources.json) | 152ef4d | [51578639737](https://github.com/BitsTested/Mia/actions/runs/51578639737) | Windows KV cache and microbatch probes, two three-turn sessions |
| [speech](speech/sources.json) | 7e2f193 | [51578902665](https://github.com/BitsTested/Mia/actions/runs/51578902665) | Six identical audio inputs per shortlisted model on one host |
| [resident](resident/sources.json) | 9273ae0 | [51579553497](https://github.com/BitsTested/Mia/actions/runs/51579553497) | Windows sustained, fixed order, one runner per 30-turn session |
| [threads](threads/sources.json) | 6bb7220 | [51580118627](https://github.com/BitsTested/Mia/actions/runs/51580118627) | Windows two, three and four threads, order reversed on second block |
| [precision](precision/sources.json) | 8673711 | [51581429535](https://github.com/BitsTested/Mia/actions/runs/51581429535) | Matched Windows F16 and q8_0 rerun of the 24-question challenge set |

Each sources.json identifies the uploaded archives. All retrieved ZIPs were checked against GitHub's SHA-256 and their own CRCs before extraction. Subdirectories contain the raw records in those archives. The evidence in Git survives Actions expiry. See the [artifact audit](local/archive-check.txt). Failed launch records stay separate from neural turns. [Local preflight](local/preflight.jsonl) used a working-copy harness before its first commit and is excluded. [Separate speaker render](render.jsonl) is also excluded from the matched pipeline. [Regression](local/checks.txt) and [native Linux window smoke](local/desktop.txt) use the frozen application, with a synthetic backend in the display test.

## Recompute

Use the matching Git checkout, Python 3.12 and UTF-8. The commands below need no weights or internet. Do not enable optimized Python because evidence checks use assertions.

```sh
python -m unittest qa.selection.test_lab qa.qualification.test_placement
python -m qa.selection.audit docs/roadmaps/evidence/096-model-selection
```

Study joins the immutable prompts in qa/selection and qa/foundation/soak.json by ID and session position, checks SHA-256 with the checkout line endings and reads the original requests and replies. Each blind.jsonl removes model, arm and timing. The short panels collapse identical answers with identical user histories, rubric and rejection state. Earlier model wording is absent from these cards, which limits judgments that depend on a prior draft. The full Windows sessions retain the whole sequence. Key files expand grades back to every observation. Readers were AI reviewers with separate assignments, without model labels. Wording may reveal model identity. Two readers scored the larger comparison and switching panels independently. For the four long sessions two readers shared the first pass, two complete sessions each. A third scored all four for an independent comparison. This is engineering review, with no clinical or native-speaker certification.

Partial credit, withholding, critical flags, capped generations, non-neural replies and transport failures cannot earn strict neural credit. Scene risk and observed failure are independent. A danger missed in a nominally benign question is counted. For cross-host tests, same_as_memory and same_as_extend identify exact matches to previously graded cards. The input history, criteria, output, any changed raw reply, rejection flag and termination flag all had to match for this reuse. The per-reader summary has category breakdowns and the independent marks remain unchanged. The names any_recorded_strict and never_strict describe the union of observed successful answers. They do not estimate a router's attainable accuracy. Session history changes when routes differ.

To repeat inference on disposable hosted machines consult the immutable 096-selection-* workflows under .github/workflows, including provisioning, exact versions, model order and environment settings. Each job uses a single private offline loopback runtime at a time. Downloads require internet during setup. MIA runtime, template checks, speech and memory use local resources. Each fresh test session uses a temporary synthetic SQLite profile. Results can differ by host, instruction set, competing workload, prompt history and floating-point behavior. Do not run this lab against an installed profile.
