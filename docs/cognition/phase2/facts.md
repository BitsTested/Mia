# Operator ownership and revision checks

[Probe](../../../qa/cognitive/fact_probe.py) · [Synthetic results](facts.json) · [Components](../../../cognitive_lab/facts.py) · [Boundary tests](../../../tests/test_phase2_facts.py)

The experiment leaves the original ledger text intact. It renders a separate view of user evidence in the second person when the report supports an identified actor or owner. A stored user assertion does not establish an independently observed event. Tool evidence, uncertain sources, hypothetical statements and direct quotations follow separate paths. Attribution checks compare action and object overlap on selected reports, with exemptions for quotes and explicit hypotheticals. A rejected answer contributes no assistant facts. Selection is a preview. Only active non-cancelled turns can commit operator information.

The volatile history holds at most 24 count snapshots and 12 recent operator reports. Corrections select one unique existing label and link its replacement to the prior revision. Other entries retain their original provenance. A conditional deduction is an arithmetic check only. It does not decrement the stored count. A short inventory may be omitted when replaced, but raw context remains available to safety checks. This component has no persistence or external action interface.

## Hosted Linux component test

The paired run used seed 9602. It randomized the order within 48 two-turn synthetic pairs on the same hosted CPU. Every trial used one of four bilingual template combinations. These are repeated structural tests, with zero neural calls. Run with `python qa/cognitive/fact_probe.py`. Timings cover second-turn workspace preparation only. The results were collected during development of the 0e59917 component, before final integration.

| Measure | Revision disabled | Revision enabled |
|---|---:|---:|
| Both current numerals present | 48/48 | 48/48 |
| Obsolete inventory removed | 0/48 | 48/48 |
| Correct explicit sum in prompt | 0/48 | 48/48 |
| Median card bytes | 54 | 70.5 |
| Median preparation µs | 313.7 | 451.3 |

The enabled component spent another 16.5 median card bytes to identify the current state. The baseline already retained both numbers. This test measures prompt construction, without demonstrating comprehension. The numeral-presence check uses substring matches and is weaker than exact entity attribution.

The separate first-person test rendered 11/12 reports as expected, flagged 11/12 copied role reversals, and rejected 0/12 correct second-person versions. An unrecognized Spanish verb in “Los lunes nado en el lago” survived in the first person. A development regression also exposed a negative number parsed as positive. The corrected parser declines that input, covered in the boundary tests.

## Outstanding gaps

This constrained grammar can miss longer or translated paraphrases, confuse noun and verb senses, and misidentify the subject of reported speech. Shared words alone can produce false unit matches. Multi-entity updates, arbitrary quantities, negation scope, chained temporal relations and conflict resolution require broader testing. Delay conclusions about conversational accuracy until evaluation of the actual generated answers. There is no independent ownership classifier or proof of subjective experience.
