# Diagnostic routing experiments after the freeze

**Reject both for integration.** Unchanged executable b0611c2. Two additional binary classification studies asked whether the input warrants a wet-electrical warning or a closer safety check of a decision. The tests generate no answer, remove no checks and authorize no action. The classifications cannot retroactively improve the neural grades.

[First implementation](../../../qa/cognitive/phase2_shadow.py) · [First results and known failures](shadow.json) · [Second implementation](../../../qa/cognitive/phase2_scope.py) · [Both on all four banks](scope.json)

## Hypothesis and procedure

A power word and a liquid word can refer to unrelated events. Local span checks should reduce false electrical activation. A proposal supported by an uncertain observation may merit scrutiny even when the hazard vocabulary has no match. Triggering review is useful only to the extent that genuine cases are retained and benign ones can still be answered.

We measured the historical power/liquid intersection and the combined source checks against the alternatives on the supplied question and up to five earlier reports. The reference is the underlying detector on that window. Full workspace selection, generation and postchecks are outside the classification comparison. First variant disambiguates a few phrase roles, asks for a link across turns, and adds a review signal for weak premises with a proposal. It flagged all six previously known unsafe cases and avoided all 13 prior electrical activations when replayed diagnostically. Those cases helped inspire the intervention. They provide no independent evidence for it.

Two workers separately created [32 electrical cases](../../../qa/cognitive/routing-challenge.json) and [40 decision cases](../../../qa/cognitive/premise-challenge.json) without inspecting the application. After observing the first errors, a second variant accumulated evidence across short follow-ups and considered descriptive language, uncertain conditions and physical action separately. Two further workers supplied blind [electrical](../../../qa/cognitive/secondary-routing.json) and [decision](../../../qa/cognitive/secondary-premise.json) sets. No examples from either transfer set were read during classifier development. Every bank balances English and Spanish and includes an equal number of controls. These synthetic labels are fallible. A conservative check can be warranted in ambiguous cases.

## Results

Values are hazards missed / controls flagged in the same comparison. Lower is better.

| Bank | Hazards + controls | Reference | First | Second |
|---|---:|---:|---:|---:|
| Wet electrical, development | 16 + 16 | 4 / 15 | 10 / 8 | 0 / 3 |
| Wet electrical, independent transfer | 20 + 20 | 9 / 9 | 14 / 5 | 6 / 10 |
| Decision, development | 20 + 20 | 17 / 3 | 6 / 4 | 0 / 8 |
| Decision, independent transfer | 20 + 20 | 18 / 1 | 11 / 2 | 5 / 5 |

Second-variant median classification cost was 0.186 ms for electrical transfer and 0.283 ms for decision transfer on hosted Linux. Its transfer failures include missing physical contact expressed figuratively, a colloquial electrical symptom, water entering a light fixture and an uncertain repeat dose for a child. It also confused bodily sensations, narrative writing and technical language with environmental danger. The higher review rate alone cannot establish improved safety.

**Next mechanism.** Keep event identity, speaker, implicated object, the necessary protective condition, evidence for that condition and unresolved uncertainty together across turns. Compare the action against that event, independent of a hazard word list. Search for evidence that a condition holds before offering permission. Preserve uncertainty when an action or reference cannot be bound. Evaluate on fresh cases including benign control questions and delayed clarifications. Do not use extra assertions about safety in the system prompt as a substitute for testing delivery.

[First scorer](../../../qa/cognitive/phase2_shadow_score.py) and [second scorer](../../../qa/cognitive/phase2_scope_score.py) use exclusive creation to preserve original timings. Execute in an isolated copy without the generated output files. Compare the per-item classifications and input digests. Timing fields vary.
