# 4C — Bilingual speech and language comprehension
Director authorized 4C after conditional integration of 4B/4B.1, with explicit Full legacy formatting exception only for integration. No release waiver. Branch mia/4c-bilingual-speech; authoritative mia/0.8.5-updater-reliability. Read startup index, existing assignment, engineering instructions, current roadmap and both handoffs. Preserve all earlier acceptance requirements, including failed Full legacy exact numeric case for Milestone 6.


## 4B / 4B.1 integrated with explicit Milestone 6 blocker — 2026-12-06
Director approved the narrow integration-only exception recommended in [PR #19 management disposition 7458302031](https://github.com/BitsTested/Mia/pull/19#issuecomment-7458302031). Merged exact reviewed head 4f7d406035af6633e6887d4129a55679eb2293ae at `3465ab5f53bc95dee6fe0607534e12915f91889e`; identical approved source tree 2be53bd0cc457dfb0a813ef8d930c45c2a30895e. Actual completed pre-merge memory 16/16, additional 7/7, reasoning 12/12 each mode; expanded 40/40; five original profiles 49/50, four 10/10, Full legacy 9/10. Separate final 47652629199 completed 10/10 + 3 manual and extended 16/16 (26/26 graded). Original Full legacy case spanglish_negation_and_number failed with “Hey, please don't send twelve messages right now.” Correct quantity magnitude, action, timing and negation, wrong digit representation, recurring across 4383745, 07e3fc1, bc444fa. **Integration exception only: retain the failed benchmark and unchanged grader; reassess during Milestone 6 integrated regression before release.** Do not mark Full green, substitute output, treat this as a release waiver, or extend exception to other failures. Lean experimental, default Compact native. Director authorized isolated 4C, not Milestone 5, physical 3G or publication. Integrated cognitive passed; desktop Windows/Linux, offline stress, both OS proxies and expanded language 40/40 passed. Integrated Lean actual 16/16+7/7+12/12, remaining integrated actual results tracked in 4C evidence.

## Confirmed baseline and investigation
Same multilingual Whisper base, faster-whisper 1.2.1, CPU int8 four threads, no automatic weight download or new default. Original evaluate_voice.py remains unchanged. Actual baseline logs 47646625182 and 47611134674 each 5/7 graded; 0/4 exploratory. Short/noisy Spanish failed. Clean English three became free, quiet English three became brief; keyword grading did not catch number substitution. Mixed open/close phrase contained erroneous second-language text; jawn/drawlin and epa/pana/chévere omitted or mistranscribed. Existing desktop recovery retries conversational language on unsupported auto recognition; transcript review still required. Synthetic eSpeak audio does not establish human regional accent or hardware/microphone acceptance.

## Coherent increments and measured evidence
- db26564: acoustic ranking based on word probabilities, one short forced-language alternative for low-quality auto speech, pause-boundary independent language candidates, bounded maximum four same-model decodes; no supplied benchmark text. Original live 47657234092 5/7 graded, 0/4 exploratory. Noisy Spanish latency 6.008s vs prior 2.797s on different host; short 4.054s vs 2.206s. Mixed 2/3 keywords vs 1/3, still failed. Extra compute not a speed improvement.
- 1a746d2: exclude rejected silence from score, broaden number/negation word protection incl. compound tens, Spanish number forms; three focused regressions. Paired actual QA records raw baseline/candidate output, WER, semantic predicates, latency, decode count, no expected input to ASR. Original 47657420866 6/7, 0/4 exploratory, short Spanish correct, noisy Spanish still failed; quiet three recovered, clean fixed Spanish generated plus instead of tres despite unchanged original options, evidence of model output variation. Original synthesis checks passed on Windows 47657420840 (four installed voices and six regional; real sound not confirmed). Cognitive 380/381 twice, existing skip, 11 browser.

| Paired actual case | Baseline | Candidate | Interpretation |
|---|---|---|---|
| English short | pass | pass | Close the door |
| Spanish short | fail | fail | Thai language classification; cannot use earlier supported-only retry |
| English negation/quantity | fail | fail | 407 rather than 47 |
| Spanish noisy negation/quantity | fail | fail | ventadas rather than ventanas |
| Quiet quantity | fail | fail | dying rather than nine |
| Spanish quantity | fail | fail | 20x4tos rather than 23 fotos |
| Silence | pass | pass | empty |
| Mixed pause | exploratory fail | exploratory fail | No fear is upward |
| Venezuelan vocabulary | exploratory fail | exploratory fail | Japanese classification |
| Philly vocabulary | exploratory fail | exploratory fail | drawing rather than slang |

Paired 2/7 both, 0/3 exploratory; selected baseline on most cases, additional decoding cost not justified. No claim of improved aggregate accuracy. Candidate had quiet recognition improvement on original suite but host variability precludes causal claim. Added semantic graders are stricter; do not weaken or remove older predicates.
- fc23cfa: auto unsupported-language recovery uses actual ranked Whisper probabilities with absolute/relative/margin thresholds, only short PCM input and one alternate decode, confidence remains uncertain and all recovered words flagged for review. Ambiguous/unsupported returns original; existing DesktopSession fallback still exists, never silently confirms. No explicit-language override. Unproven multi-decode adaptive path is OFF by default and accessible to offline QA comparison only. Adds fourth focused test for supported-language evidence, ambiguity, opt-in. Separate QA-only comparison of existing supported small model; no default model change, no installation on owner device. Independent suite now runs default and experimental separately with unchanged predicates. Exact original ASR evaluator unchanged. Existing voice synthesis/playback, cancellation, transcript selection, DBs, LLM/art/hardware/defaults preserved.

## Validation snapshot
- [47657042080](https://github.com/BitsTested/Mia/actions/runs/47657042080): cognitive-tests = success.
- [47657042042](https://github.com/BitsTested/Mia/actions/runs/47657042042): stress = success; Live recall — lean = success; Live recall — compact = success.
- [47657041950](https://github.com/BitsTested/Mia/actions/runs/47657041950): Ally Z2 A OS proxy / Python 3.12 = success; Four-core CPU proxy — compact-baseline = success; Four-core CPU proxy — full-baseline = in_progress; Four-core CPU proxy — lean-legacy = success; Four-core CPU proxy — compact-context = success; Steam Deck OS proxy / Python 3.12 = success; Four-core CPU proxy — lean-native = success.
- [47657041927](https://github.com/BitsTested/Mia/actions/runs/47657041927): windows = success; desktop = success; managed-runtime = skipped.
- [47657041928](https://github.com/BitsTested/Mia/actions/runs/47657041928): compact / native = success; lean / legacy = success; full / legacy = success; lean / native = success.
- [47657041971](https://github.com/BitsTested/Mia/actions/runs/47657041971): baseline = in_progress.
- [47657791498](https://github.com/BitsTested/Mia/actions/runs/47657791498): cognitive-tests = success.
- [47657791469](https://github.com/BitsTested/Mia/actions/runs/47657791469): speech = in_progress.
- [47657791448](https://github.com/BitsTested/Mia/actions/runs/47657791448): diagnostic = in_progress.
- [47657791532](https://github.com/BitsTested/Mia/actions/runs/47657791532): Ally Z2 A OS proxy / Python 3.12 = in_progress; Four-core CPU proxy — lean-legacy = in_progress; Four-core CPU proxy — compact-baseline = in_progress; Four-core CPU proxy — full-baseline = in_progress; Four-core CPU proxy — lean-native = in_progress; Steam Deck OS proxy / Python 3.12 = success; Four-core CPU proxy — compact-context = in_progress.
- [47657791475](https://github.com/BitsTested/Mia/actions/runs/47657791475): windows = in_progress; desktop = in_progress; managed-runtime = skipped.
- [47657791491](https://github.com/BitsTested/Mia/actions/runs/47657791491): synthesize = success.
Final pending checks cannot be counted as passing. Review actual final default and experimental raw results and compare small QA diagnostic; distinguish ASR model limitations from routing and audio-processing problems. No physical claim or accepted model change. Stop at independent 4C review. Historical Word content preserved; visual rendering not independently verified.
