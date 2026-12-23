# Session timing transfer and authorized reflection

[Probe](../../../qa/cognitive/phase2_learning.py) · [Raw forecasts and timings](learning.json) · [Prior hosted screen](screen/raw.jsonl)

**Keep per-kind timing estimates experimental.** On earlier hosted traces, grouping by request type increased mean absolute error by 0.223 seconds and returned fewer estimates. The component records recent durations and identifies repeated failures. This experiment provides no evidence of improved conversational reasoning or persistent learning.

## Forecasts before observing the next result

Run `python qa/cognitive/phase2_learning.py` with Python 3.12 from the repository root. This hosted Linux run used the controller from `b0611c2e35edbf4ed277c5dee4f7b7a3b496d58e`. Source hashes and input rows are in the JSON. Wall times vary. There were zero new model calls. The independent examination and management replay were excluded.

Both estimators use the median of successful durations in the previous eight attempts, abstaining with no successes or after two consecutive failures. The global estimator uses all inference calls. The alternative groups greetings, ordinary turns, complex decisions or revisions, and recall separately, matching the session mapping. The host would have to know the family before offering an estimate. No future timing or success enters the forecast.

| Evaluation stream | Attempts | Successful | Paired | Global MAE (s) | Per-kind MAE (s) | Global drops | Per-kind drops |
|---|---:|---:|---:|---:|---:|---:|---:|
| Distinct synthetic durations | 216 | 204 | 199 | 3.981 | 0.874 | 6 | 2 |
| Shifted synthetic durations | 216 | 204 | 199 | 4.633 | 2.142 | 6 | 2 |
| Interchangeable synthetic durations | 216 | 204 | 199 | 0.738 | 0.742 | 6 | 2 |
| Prior hosted screen E | 52 | 36 | 27 | 2.282 | 2.505 | 10 | 14 |

Drops count missing forecasts across all attempts. Error uses only successful rows with both forecasts to compare identical outcomes. No imputation. On the screen, 5 global and 7 per-kind drops affected successful turns. Maximum paired absolute errors were 9.155 and 13.368 seconds respectively.

Each synthetic stream used seeds 9606–9608 with 24 initial round-robin observations per seed followed by 72 new randomized attempts. Four failures per seed tested missing forecasts and recovery. The distinct stream gave the four families different underlying speeds by design. After initialization the shifted stream increased the mean duration for every family. The interchangeable control assigned all families the same timing distribution. The paired seeds reuse random draws across conditions.

The prior screen used the first E record per item ID in file order at `0e59917`, without initial training. We fed recorded total turn seconds to a single simulated history across experimental blocks. Sixteen verifier rejections counted as failures, even when generation completed. Success means no recorded failure, independent of semantic grading. This retrospective treatment combines cold and warm turns and session boundaries. It cannot establish live runtime accuracy on the frozen build or on the Ally.

## Bounded maintenance

All 23 synthetic checks matched expectations. Missing permission, reduced operation, low or unknown RAM or commit, an active request, injected deadline expiry and interruption blocked consolidation. A permitted idle call flagged two large ordinary underestimates and repeated complex failures. A relevant goal exposed the tags, unrelated requests did not, new evidence invalidated the affected tag, cancellation suppressed suggestions and revocation cleared notes. A separate controller started empty. Shutting down the original session removed its estimates. Consolidation left the forecasts unchanged.

The single measured authorized idle call took 18.779 µs. Median cost of two predictions and two records ranged from 10.711 to 11.117 µs across streams, maximum 149.455 µs. The largest retained history ended at 32 attempts per metric. The separate lab-control suite passed 16/16. Synthetic clock interruption checks the cancellation boundary only. No background scheduling, actual memory exhaustion, physical sleep, GPU activity or audible latency was tested.

The next timing experiment should separate cold starts from warm turns and distinguish withheld responses from runtime failures. Compare coverage and error on another previously unused trace before enabling any estimate in a user-facing decision.
