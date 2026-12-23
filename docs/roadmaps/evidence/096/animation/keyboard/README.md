# First touch keyboard load while MIA walks

Six fresh Linux Tk sessions on a 1280 × 800 Xvfb display, with the actual MIA App and a synthetic session, speech sink and delayed model. Each fresh process opened the keyboard through the button on the initial down walk and exercised down, left, right and up through two loops each. Edits rotate ñ, space and two backspaces through the app keyboard methods. Timing is on the hosted machine. It excludes physical touch, scanout, native Windows pointer delivery, inference and hardware measurements.

## Matched AB BA subset

The first four sessions ran before 02:14:22 UTC. A is d3fe0f82cc86d09e8c2b486151cdd72333c2d1ec. B is 3c33228d60b6b4c746270b54bfa3661d1ec73a64. Both built 18,301 entries every time.

| Measure | A | B |
| --- | --- | --- |
| Keyboard button invocation, ms | 231.145, 157.222 | 100.829, 205.656 |
| Gesture geometry within invocation, ms | 205.809, 140.964 | 85.674, 164.991 |
| First animation callback gap, ms | 233.669, 159.685 | 103.257, 211.946 |
| Callback gap median / p95 / max, ms | 65.087 / 85.423 / 233.669 | 65.273 / 86.138 / 211.946 |
| Keyboard edit median / p95 / max, ms | 0.266 / 0.604 / 20.223 | 0.266 / 0.834 / 27.779 |
| Validated edits | 962 | 955 |

Median keyboard launch fell from 194.18 to 153.24 ms. The second pair got slower. The initial opening still blocks the UI, with a 211.946 ms gap in the slower candidate trial. Steady edit and animation tail latency did not improve. Both arms produced 336 ordered renders in 16 loops, 8 successful stops, all drafts preserved, zero key and portrait errors and zero poll misses. Two observations per build cannot establish a population speedup.

## Separate load evidence

The parent started an unrelated endurance workload at 02:14:22 UTC. Trial 5 opened the baseline keyboard before that and ended at 02:14:26.459. Trial 6 started at 02:14:28.061. These trials add 466 and 471 successful edits, respectively, and 168 callbacks and 8 loops each, with no order, portrait, edit, stop or draft errors. Their timings are separate in keyboard.json and excluded from matched estimates.

The portable copy of the application harness with button and geometry instrumentation is measure.py, run against exact Git archives via the scratch environment in run.sh. Each run folder contains raw callbacks and edits in frames.json plus a summary from summarize.py. overview.py stratifies the six runs for this specific overlap and writes keyboard.json. Remove the final .txt extension and run from a scratch directory with REPO set to the Git checkout. The final two runs retain their original overlap classification.
