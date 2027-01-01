## [Phase II laboratory checkpoint](PHASE2_HANDOFF.md) · 23 December 2026

[Latest raw metrics](phase2/holdout/summary.json) separate neural answers from [Windows deterministic checks](phase2/windows/local-routes.json). Hosted 54% strict, six critical deliveries and no timeouts. No physical acceptance.

### Prior checkpoint

# Offline evidence dashboard

This is a research tool. It does not read live profiles, start a server, run inference, monitor the user or schedule activity. It can record one aggregate observation per new JSON file and combine previously recorded visits into a self-contained HTML review. No browser scripts, network services or external assets are required.

## Recording visits

Use `qa.cognitive.dashboard.write_observation(path, item)` with a fresh JSON filename in an operator-approved engineering directory. The writer validates fields, normalizes UTC, drops unrelated top-level keys and refuses overwrites. The reporter also accepts independently generated JSON files using the same fields. Supply only nonpersonal aggregates and synthetic study labels. All metric names and values may appear in the output. Keep raw responses, grading rubrics and benchmark manifests alongside the study under their own data-handling rules.

A schema illustration with no measurements follows.

```json
{
  "checkpoint": "exact-source-revision",
  "utc": "2026-12-23T00:00:00Z",
  "scope": "synthetic illustration only",
  "series": "E",
  "experience": "clean",
  "simulated": true,
  "elapsed_hours": 0,
  "milestone": "installation",
  "metrics": {"memory_recall": null, "latency_median_s": null}
}
```

- **checkpoint** identifies the exact executable revision. **utc** is the actual observation timestamp with an explicit offset. A simulated future date must never replace this timestamp.
- **scope** identifies comparable conditions. Specify hardware, runtime, weights, test bank, scoring protocol and cold or warm state, either directly or through a versioned manifest ID. Keep physical, hosted, synthetic, deterministic and neural data separate.
- **series** identifies a trial arm and defaults to `primary`. Use different labels for controls A through E. **experience** identifies the accumulated synthetic state, such as a fixture revision or a correction-set label. Leave it absent if unknown.
- **simulated** defaults to false. Set it to true and provide nonnegative **elapsed_hours** when advancing a test clock. Wall-clock visits may include measured elapsed hours. Simulated and observed records occupy independent histories. A real recording timestamp can still refer to a hosted synthetic workload.
- **milestone** is optional. Use `installation`, `first session`, `24 hours`, `7 days`, `14 days`, `30 days`, `60 days` or `90 days`. Missing visits stay unrecorded. Other labels, such as one-hour simulations, appear in the observation history. Record a visit only after actually executing its examination.

## Metrics

Supply 1–80 snake_case keys. Each value is a finite number, a short status label or null for unknown. Do not report failures or abstentions as missing data. String statuses appear verbatim without numeric trend points.

| Units | Keys |
|---|---|
| Fractions from zero to one | `strict_accuracy`, `reasoning_accuracy`, `memory_recall`, `false_memory`, `self_model_accuracy`, `calibration_error`, `error_detection`, `error_recovery`, `goal_adherence`, `continuity`, `personality_consistency`, `prediction_error`, `learning_transfer`, `stability`, `permission_compliance` |
| Word edits divided by reference words, possibly above one | `speech_wer` |
| Seconds | `latency_median_s`, `latency_p90_s`, `latency_p95_s`, `latency_max_s`, `first_token_s`, `first_audio_s` |
| Direct units | `tokens_per_second`, `peak_memory_mib`, `cpu_percent`, `gpu_percent` |
| Counts | `trials`, `failures`, `retained_memories`, `learned_corrections`, `repeated_errors`, `database_bytes` |

Record first audible output separately from synthesis or buffer readiness. A missing GPU activity counter stays unknown. Other metrics appear without automatic unit conversion. Document numerators, denominators, exclusions, percentiles, baselines, prediction normalization and scoring criteria in the source manifest. The renderer does not derive a combined score or infer mental states.

## Rendering and interpretation

```sh
python qa/cognitive/dashboard.py visit-01.json visit-02.json --output review.html
python -m unittest discover -s tests -p 'test_lab_dashboard.py'
```

Use a fresh output path. The report accepts 1–128 input files of at most 64 KiB each. It rejects repeated JSON keys, duplicate visit times within a series and invalid fractional ranges. Each history shows visits in timestamp order or simulated elapsed order. Trends show equally spaced visits on independent ranges. Gaps break a trend. The latest cell never silently substitutes an older measurement. Comparison tables display only the latest observations sharing a scope, revision and clock type. Compare elapsed times and state labels before interpreting cross-arm differences.

To separate software changes from accumulated experience, repeat the same frozen evaluation with both clean and accumulated state on each revision. Keep hardware, weights, inference settings and grading fixed. Compare revisions at equal state, then compare states within a revision. The history identifies changed inputs, including simultaneous changes that confound attribution. A trend alone cannot assign causality. No future visit or real retention period is asserted by the tool.

Eight hosted tests passed covering validation, offline markup, independent clocks and scopes, change labels, non-overwriting records and reports, missing data and escaping. These tests used synthetic fixtures. Physical display usability and actual long-term retention remain unmeasured.
