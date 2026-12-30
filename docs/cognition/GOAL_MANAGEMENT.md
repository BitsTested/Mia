# Experimental session controls, reflection and prediction

## Authority

`cognitive_lab.control.Control` is a trusted host component scoped to one profile and one session. It does no I/O and starts no tasks. Only explicit operator actions may grant a resource, authorize a new goal, mark it complete or change style. A model has no dispatch path to these methods. Boolean authorization flags alone cannot authenticate a caller. The host must enforce that boundary.

* Optional memory, speech, microphone, observations and reflection start disabled. Even an authorized goal cannot grant a resource. Camera, general tools, shell and network are outside this control domain. This is an application gate with no system-wide enforcement.
* Begin returns a fresh cancellation event. The current worker must finish before another can start. Interrupt, pause, stop and revocation of an in-use resource signal it. Resume leaves the old request cancelled. Shutdown is terminal, clears goals, statistics and preferences from the session, and cannot undo an earlier authorized persistent save.
* Check the original token before dispatch and delivery. A short, synchronous working-memory commit is serialized with revocation, executes at most once, and fails closed on an exception. It accepts only the trusted host update. It cannot undo an already completed commit. Never run model inference, I/O, waiting code or untrusted callbacks inside the commit. Worker cancellation depends on cooperative transport and speech adapters.
* Foreground checks observe expiration at selection, commit and request boundaries, including after resume. There is no timer or independent process. An expired, explicitly cancelled or completed bound goal invalidates its request. Operator control is required to cancel or finish a goal. Textual deferral simply suppresses optional context on that turn.

## Bounded operation

A session admits at most 16 goal records with a title, topic scope, completion criterion, origin, explicit authority, priority, required permissions, creation time, expiry, opaque ID and status. Expiry must be within 90 days. Inactive slots can be reused. All goals disappear on shutdown. A lexical scope match selects at most one title as quoted context. Equal relevance and priority cause abstention. Selecting context never authorizes execution. `inspect()` is for the profile owner only because goal metadata can contain sensitive text.

The lab predicts the duration of each known operation using the median of successful durations among the last eight attempts, abstaining after consecutive failures. Each metric stores up to 32 durations, success flags and errors scored against the prediction made before incorporating the new result. The owner can inspect sample counts, failures, next prediction and mean absolute error. No transcripts enter these summaries.

With reflection explicitly enabled, the host can call `maintain(idle=True)` between requests. A single bounded pass counts repeated failures and large underestimates, produces only review tags and yields to new work. Its cooperative deadline defaults to 4 ms and allows up to 10 ms. No scheduler, background generation, permission change, goal creation or persistent write occurs. Revoking reflection clears the notes. A relevant authorized topic and a matching metric word are required to suggest a review. The observations are operational feedback only. No claim about experience or consciousness follows.

The optional tone is a fixed operator-selected delivery preference. After a measured failure it requests calm delivery for up to 60 seconds or until success. This simulates conversational adjustment. No feeling or relationship is inferred. The neutral default contributes no prompt. Persistent preferences require separate explicit authorization via the lab session.

## Reproduction and limitations

```sh
python -m unittest discover -s tests -p test_lab_control.py
PYTHONPATH=. python tests/test_lab_control.py --evaluate
```

Hosted Linux Python 3.12, no model calls. Sixteen unit tests passed. In development, reviewing a suggestion during an unrelated request could inadvertently bind that goal and later cancel the unrelated turn. Selection for suggestions now has no binding effect. Explicit deferrals previously leaked context and pausing blocked neutral style reset. Both have regression checks.

The bilingual topic challenge contains ten relevant and twelve irrelevant turns involving two scopes. An always-include policy gets 10/22 classifications right, never-include gets 12/22 and scoped selection gets **16/22**. The latter selects 6 relevant turns, misses 4 indirect follow-ups and misclassifies 2 irrelevant turns using the same words in different senses. Failures are rows 4, 5, 9, 15, 16 and 20 in the evaluation function. No suggested action executed. This small development fixture measures retrieval decisions only. Ambiguous references require better disambiguation or clarification before broader use.

Simulated durations use seed 19571 and 30 independent 80-observation traces per regime. Uniform noise is ±1 second around 6 seconds, a change from 6 to 20 seconds after turn 40, or an alternating 6 and 20 seconds. Scoring begins after eight observations. Lower mean absolute error in seconds is better.

| Regime | Scored | Fixed first-eight median | Last duration | Rolling median |
| --- | ---: | ---: | ---: | ---: |
| Stationary | 2160 | 0.5445 | 0.6717 | 0.5502 |
| Step change | 2160 | 8.0232 | 0.8540 | 1.3845 |
| Alternating | 2160 | 6.9965 | 13.9973 | 6.9956 |

The median adapts after a sustained change. It lags a last-observation estimate after a sudden change and performs poorly on alternating loads. Forecasts remain advisory. Real workloads would need separate measurements by operating profile, backend and task.

For 512 host-only cycles with 16 active goals, begin through selection, empty commit, metric update and finish took median 0.0478 ms, p95 0.1735 ms and maximum 1.3390 ms. In a separate 1,024-cycle run with periodic maintenance, Python allocations traced after warmup measured 1,424, 1,576, 1,696 and 1,816 bytes retained after successive 256-cycle blocks and 9,151 bytes peak. The harness itself allocates samples. These are incremental Python allocations with small positive growth. Process memory, sustained stability and physical Ally operation remain unverified.
