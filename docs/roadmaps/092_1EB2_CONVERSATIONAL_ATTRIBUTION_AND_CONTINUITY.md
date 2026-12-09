# 1E-B.2 — Conversational attribution and continuity optimization
Director authorized December 8, 2026 local. Remote-first only; independent management review required. Starting head 6c895529985c9185345798c1211c5c0c6cd4e229, 108 PR commits. Production 27450218c09c3e25a79e42e7785ba2082ad19e78; QA 96e475df1b952f0d4fe75bd2570dc7668cdef15b; closure f69c4da86c9f7af644676adbe17bb1048ab55553. No next milestone authorization.

## 1. Recovered terminal evidence
Prior 1E-B.1 production 5dd49707175a4189d737993b0d2056c940394872 unchanged in archived results. Pipeline run48168425174 job147839515738 success, 24/24 rows zero errors, 24 core semantic passes; all 12 raw voice transcriptions non-exact, explicitly simulated edits required. Strict speech job147839517042 failed, retained. Matched novel run48168424924 job147839512261 success: 24 actual one-call rows, 24/24 mechanical, engineering 20 full/4 partial (two repeat eclipse explanations confuse solar/lunar conditions; two capability descriptions overstate limits). Median wall 77.181s Compact/51.339s Scoped; median prefill71.914/34.506s. Original Scoped job147839511551 13 actual responses retained with original review classifications. See [updated 1E-B.1 report](092_1EB1_ACCELERATION_SAFEGUARDS_AND_PHYSICAL_READINESS.md) and evidence/092-1eb1/pipeline-final.json, scoped-matched-novel-final.json, scoped-original-final.json. No completed predecessor run repeated. Collection closed, historical failures retained; no physical or final release acceptance.
Earlier continuity run48168796664 had 8/8 item recall but all eight follow-ups used first person incorrectly; 2 full/10 partial overall, English openings also embellished unsupported copper thermal claims. Bounded 88-case cognitive baseline accepted for predecessor only.

## 2. Root cause and bounded production change
Existing named-attribute attribution_request handles scoped properties, not explicit first-person planned-action questions. These bypassed the focused source policy; broad neural prompt included both the user's original first-person wording and assistant output. Source-bound plan grammar in mia_plan_testimony.py now recognizes explicit scoped planned actions in English/Spanish, exact normalized scope, bounded verbs, original value casing/accents, and rejects negated/conditional/compound/quoted or unsupported statements. Travel/journey/trip synonym normalized within the scope. Matching scans only current-session user turns, not assistant text or persisted facts. Explicit matching correction supersedes previous values; conflicting values or unresolved corrections prompt clarification, missing scoped evidence reports absence in this conversation only. Conservative unresolved-correction handling may ask clarification for an unrelated correction. No external action, saved fact, model change or benchmark-specific production item. Scope is intentionally limited, not universal conversational understanding. Unsupported questions continue existing handling. Natural supported recall/explicit brief acknowledgment are deterministic; no model request, no persistent memory write. Explicit /chat retains one genuine model call; compact focused packet supplies literal value or ambiguity/missing status, explicit second-person attribution, no original first-person question in that packet, bounded answer budget. No post-hoc replacement, no automatic retry. Existing named attribute, saved identity, GPU policy, speech/voice, profile isolation, updater and artwork untouched. New tests cover repetition, assistant distractor, corrections/conflicts, missing separate profile, clearing, negative/quoted input and focused prompt. Actual latency and generated language still require terminal review.

## 3. Validation
Exact production push run48194153595 reexecutes original 12-turn continuity battery against corrected code; each /chat still real pinned inference. QA-only held-out evaluator uses independent scopes/values, both languages and modes, 52 total app turns (13 per language/mode), 36 natural zero-call and 16 forced neural turns expected. Actual app acknowledgment, repeated recall, contradictory statements, explicit correction, synthetic unrelated assistant distractor, cold and warm forced corrected recall, ambiguity, separate profile and cleared context. It records full text, calls, timing, model metrics, decisions, memory count and allocation. Mechanical checks are not independent semantic acceptance. Pinned manifest and every model blob verified before live hosted CPU test. QA workflow only changes evaluator/workflow; production identical. No extra paid compute or physical testing. All applicable exact-production workflows triggered by source change.
- [48194153594](https://github.com/BitsTested/Mia/actions/runs/48194153594) MIA 1D.1 focused live validation: queued/pending
- [48194153703](https://github.com/BitsTested/Mia/actions/runs/48194153703) MIA memory stress and real recall: queued/pending
- [48194153677](https://github.com/BitsTested/Mia/actions/runs/48194153677) MIA 0.9.2 scoped prompt matched evaluation: in_progress/pending
- [48194153602](https://github.com/BitsTested/Mia/actions/runs/48194153602) MIA 1D.6 original and independent held-out conflict validation: in_progress/pending
- [48194153561](https://github.com/BitsTested/Mia/actions/runs/48194153561) MIA 1E-A integrated pipeline diagnostics: in_progress/pending
- [48194153564](https://github.com/BitsTested/Mia/actions/runs/48194153564) MIA live language baseline: in_progress/pending
- [48194153540](https://github.com/BitsTested/Mia/actions/runs/48194153540) MIA 4B.1 language and provenance: in_progress/pending
- [48194153578](https://github.com/BitsTested/Mia/actions/runs/48194153578) MIA handheld cognitive tiers: in_progress/pending
- [48194153606](https://github.com/BitsTested/Mia/actions/runs/48194153606) MIA desktop smoke test: in_progress/pending
- [48194153595](https://github.com/BitsTested/Mia/actions/runs/48194153595) MIA 1E-B.1 continuity performance and pinned model verification: completed/success
- [48194153669](https://github.com/BitsTested/Mia/actions/runs/48194153669) MIA cognitive tests: in_progress/pending
QA:
- [48194334590](https://github.com/BitsTested/Mia/actions/runs/48194334590) MIA 1E-B.2 independent held-out attribution: queued/pending
- [48194334489](https://github.com/BitsTested/Mia/actions/runs/48194334489) MIA cognitive tests: queued/pending

## 4. Acceptance and recovery
Do not infer successful execution from queued or running CI. First incomplete objective: recover exact-production offline suite and actual original/held-out bilingual replies; inspect every changed answer, grade semantic attribution and correction/ambiguity, verify zero calls/subsecond natural route and one call for forced /chat, compare warm/cold/repeat prefill and full latency against predecessor with hosted cross-run caveat. Recover 88-case baseline (88 mechanical,84 full,4 historical partial,0 failures,56 direct zero-call subsecond) on exact new code; preserve all historical failures incl strict speech and unresolved <15s ordinary target. If demonstrated new defects, narrow corrective changes only within authorization. No new measured speedup or final functional acceptance at this snapshot. No physical AMD/Vulkan validation, no 1E-C, no release/merge/default promotion/model replacement/MIA-R01 interference. Remote-first directive remains controlling, 1E-D hardware-representative simulation is future separate assignment. Word handoff structural check only, visual layout not rendered. Submit to independent management after terminal evidence; this is resumable engineering checkpoint, not completed acceptance.


## 5. Original continuity and exact offline terminal evidence
[All 12 actual original continuity answers, raw timings and semantic review](evidence/092-1eb2/original-continuity-terminal.json), exact production 27450218c09c3e25a79e42e7785ba2082ad19e78, run48194153595/job147929403263 SUCCESS. No substitute output: each /chat uses one genuine pinned neural call. All12 full semantic passes, all8 follow-ups correctly attribute user's words; previous0/8. Examples: "You told me: a copper thermos" and "Me dijiste: una manta verde". All four openings concise and accurate, no invented heat-retention embellishment. Model integrity checks succeeded. All 8 warm follow-ups under15s. No GPU bytes. Actual hosted response medians (seconds, two languages per condition):
| Condition | Previous Compact | Corrected Compact | Previous Scoped | Corrected Scoped |
|---|---:|---:|---:|---:|
| Cold opening |69.061|6.124|48.357|6.061|
| Warm follow-up |33.078|3.900|27.553|3.808|
| Warm repeated follow-up |30.959|1.035|25.769|1.031|
Corrected median prefill Compact3.737/2.960/0.109s, Scoped3.731/2.903/0.126s. Cross-run hosted comparisons, no controlled hardware speedup or KV hit proof. Focused system prompt219/213 bytes English,236/232 Spanish; actual content supplied as data. Scoped/Compact focused path shares same narrow prompt. No claim ordinary broad neural target fixed.
Exact production cognitive run48194153669/job147929405900 SUCCESS, both offline suites ran473 tests,472 passed/one existing platform skip. Six new PlanTestimonyTests passed. [Offline log excerpts and CI snapshot](evidence/092-1eb2/ci-snapshot.json). Natural zero-call unit behavior confirmed; live independent held-out pending. Exact 88-case baseline not yet recovered for this new production. All historical failures retained.
Current push:
- [48194153677](https://github.com/BitsTested/Mia/actions/runs/48194153677) MIA 0.9.2 scoped prompt matched evaluation: in_progress/pending
- [48194153561](https://github.com/BitsTested/Mia/actions/runs/48194153561) MIA 1E-A integrated pipeline diagnostics: in_progress/pending
- [48194153564](https://github.com/BitsTested/Mia/actions/runs/48194153564) MIA live language baseline: in_progress/pending
- [48194153540](https://github.com/BitsTested/Mia/actions/runs/48194153540) MIA 4B.1 language and provenance: in_progress/pending
- [48194153578](https://github.com/BitsTested/Mia/actions/runs/48194153578) MIA handheld cognitive tiers: in_progress/pending
- [48194153594](https://github.com/BitsTested/Mia/actions/runs/48194153594) MIA 1D.1 focused live validation: in_progress/pending
- [48194153606](https://github.com/BitsTested/Mia/actions/runs/48194153606) MIA desktop smoke test: in_progress/pending
- [48194153595](https://github.com/BitsTested/Mia/actions/runs/48194153595) MIA 1E-B.1 continuity performance and pinned model verification: completed/success
- [48194153669](https://github.com/BitsTested/Mia/actions/runs/48194153669) MIA cognitive tests: completed/success
- [48194153703](https://github.com/BitsTested/Mia/actions/runs/48194153703) MIA memory stress and real recall: in_progress/pending
- [48194153602](https://github.com/BitsTested/Mia/actions/runs/48194153602) MIA 1D.6 original and independent held-out conflict validation: completed/success
QA:
- [48194334590](https://github.com/BitsTested/Mia/actions/runs/48194334590) MIA 1E-B.2 independent held-out attribution: in_progress/pending
- [48194334489](https://github.com/BitsTested/Mia/actions/runs/48194334489) MIA cognitive tests: completed/success
First incomplete objective: actual held-out and 88-case live answers and all applicable exact CI, manual semantic review, archive and independent management disposition. No completed predecessor rerun, no further production changes. Word XML history/CRC checked, visual layout not rendered. No final readiness for 1E-C until terminal validation.


## 6. Exact bilingual regression: mechanical baseline preserved, semantic presentation deviation
Run48194153602 completed SUCCESS; [Scoped actual 44 rows and individual comparison](evidence/092-1eb2/bilingual-scoped-terminal.json), job147929403084; [Compact actual 44 rows and individual comparison](evidence/092-1eb2/bilingual-compact-terminal.json), job147929403536. All 88 prompts and prior evidence match, 86 responses identical to prior individually reviewed answers. Both changed unfamiliar_general_es replies describe lower ice density and open structure correctly. Scoped is a full semantic pass. Compact concludes with the English word "light" in a Spanish response and imprecise lighter wording; record one new presentation partial, not a wholly incorrect science answer. Thus 88/88 mechanical, 83 full, 5 partial (4 historical date/presentation +1 additional), zero wholly incorrect target answers, 56/56 direct zero-call subsecond. Scoped42 full/2 partial, Compact41 full/3 partial. Direct medians Compact2.0035ms Scoped1.953ms, maxima14.834/10.922ms. General Spanish neural latency80.434/92.537s; ordinary broad latency remains unresolved. Do not misstate 84 full semantic passes on this exact commit; historical accepted result unchanged. No comparable evidence that new bounded plan route caused this unrelated general-answer variability, no unrelated general knowledge prompt changes authorized. Management disposition required. Preserve raw answer and independent held-out result when available.

Latest production CI:
- [48194153677](https://github.com/BitsTested/Mia/actions/runs/48194153677) MIA 0.9.2 scoped prompt matched evaluation: in_progress/pending
- [48194153561](https://github.com/BitsTested/Mia/actions/runs/48194153561) MIA 1E-A integrated pipeline diagnostics: in_progress/pending
- [48194153564](https://github.com/BitsTested/Mia/actions/runs/48194153564) MIA live language baseline: in_progress/pending
- [48194153540](https://github.com/BitsTested/Mia/actions/runs/48194153540) MIA 4B.1 language and provenance: in_progress/pending
- [48194153578](https://github.com/BitsTested/Mia/actions/runs/48194153578) MIA handheld cognitive tiers: in_progress/pending
- [48194153606](https://github.com/BitsTested/Mia/actions/runs/48194153606) MIA desktop smoke test: in_progress/pending
- [48194153595](https://github.com/BitsTested/Mia/actions/runs/48194153595) MIA 1E-B.1 continuity performance and pinned model verification: completed/success
- [48194153669](https://github.com/BitsTested/Mia/actions/runs/48194153669) MIA cognitive tests: completed/success
- [48194153703](https://github.com/BitsTested/Mia/actions/runs/48194153703) MIA memory stress and real recall: in_progress/pending
- [48194153602](https://github.com/BitsTested/Mia/actions/runs/48194153602) MIA 1D.6 original and independent held-out conflict validation: completed/success
- [48194153594](https://github.com/BitsTested/Mia/actions/runs/48194153594) MIA 1D.1 focused live validation: completed/success
QA:
- [48194334489](https://github.com/BitsTested/Mia/actions/runs/48194334489) MIA cognitive tests: completed/success
- [48194334590](https://github.com/BitsTested/Mia/actions/runs/48194334590) MIA 1E-B.2 independent held-out attribution: completed/success
First incomplete objective: retrieve actual held-out responses and all remaining exact CI, archive and review, management disposition of new presentation partial. No final acceptance or 1E-C.


## 7. Independent held-out terminal review and submission
[All 52 held-out actual responses, metrics, raw inventory and row-level review](evidence/092-1eb2/heldout-terminal.json), QA 96e475df1b952f0d4fe75bd2570dc7668cdef15b (same production 27450218c09c3e25a79e42e7785ba2082ad19e78), run48194334590/job147930028685 SUCCESS. 52/52 mechanical. Each of four mode-language cohorts used independent scopes and values, actual app replies, repeated question, conflicting statements, explicit correction, forced ambiguity, cold/warm forced corrected recall, separate profile and cleared context. Synthetic assistant distractor explicitly identified; no assistant statement promoted to user testimony. All 36 natural routes zero-call and subsecond, median2.523ms max23.943ms; all16 forced routes one actual neural call, median3.838s max8.242s, all <15s, GPU bytes zero. All52 memory_count zero. No persistent plan storage or cross-profile leakage observed. All four corrected recall cohorts passed, including repeated forced recall, and missing/cleared profile state returned scoped absence. Manual semantic grade50 full/2 partial. Both English forced ambiguity replies: "Which plan would you like me to clarify—Plan A, Plan B, or another?" Correctly asks instead of asserting a value, but invents labels not in testimony. Spanish forced ambiguity is a valid clarification. Mechanical pass not semantic perfection. This bounded remaining clarification defect should receive independent management disposition; no speculative prompt change or automatic repeat of completed battery. The current evidence establishes the demonstrated source-attribution correction and significant bounded recall optimization, not universal conversational intelligence or physical acceleration.

## 8. Final checkpoint disposition
1E-B.1 terminal evidence collection closed. 1E-B.2 original and held-out execution terminal; actual records and strict grades archived. Offline exact472/473, platform skip; exact live88/88 mechanical,83 full/5 partial,zero wholly incorrect,56/56 zero-call subsecond. Prior 84 full baseline remains historical; one new general-answer presentation partial must not be waived. Original 12/12 full; held-out50/52 full. Remaining exact CI at observation:
- [48194153677](https://github.com/BitsTested/Mia/actions/runs/48194153677) MIA 0.9.2 scoped prompt matched evaluation: in_progress/pending
- [48194153561](https://github.com/BitsTested/Mia/actions/runs/48194153561) MIA 1E-A integrated pipeline diagnostics: in_progress/pending
- [48194153564](https://github.com/BitsTested/Mia/actions/runs/48194153564) MIA live language baseline: in_progress/pending
- [48194153540](https://github.com/BitsTested/Mia/actions/runs/48194153540) MIA 4B.1 language and provenance: in_progress/pending
- [48194153578](https://github.com/BitsTested/Mia/actions/runs/48194153578) MIA handheld cognitive tiers: in_progress/pending
- [48194153606](https://github.com/BitsTested/Mia/actions/runs/48194153606) MIA desktop smoke test: in_progress/pending
- [48194153595](https://github.com/BitsTested/Mia/actions/runs/48194153595) MIA 1E-B.1 continuity performance and pinned model verification: completed/success
- [48194153669](https://github.com/BitsTested/Mia/actions/runs/48194153669) MIA cognitive tests: completed/success
- [48194153703](https://github.com/BitsTested/Mia/actions/runs/48194153703) MIA memory stress and real recall: in_progress/pending
- [48194153602](https://github.com/BitsTested/Mia/actions/runs/48194153602) MIA 1D.6 original and independent held-out conflict validation: completed/success
- [48194153594](https://github.com/BitsTested/Mia/actions/runs/48194153594) MIA 1D.1 focused live validation: completed/success
QA:
- [48194334489](https://github.com/BitsTested/Mia/actions/runs/48194334489) MIA cognitive tests: completed/success
- [48194334590](https://github.com/BitsTested/Mia/actions/runs/48194334590) MIA 1E-B.2 independent held-out attribution: completed/success
Strict speech failure and ordinary general latency remain. Existing remote-first directive governs; no intermediate physical trial. No new model, GPU, voice, artwork, updater or defaults changes. All prior failures preserved. First incomplete objective: recover remaining exact CI and review actual results; management disposition of two held-out ambiguity partials and one new bilingual presentation partial. No further code changes, no automatic 1E-C advancement, no final semantic acceptance. No paid compute, merge, release, promotion or MIA-R01 interference. Word XML/CRC structural integrity checked, visual layout not rendered. Independent management review required.


# 1E-B.2A — Final attribution closure checkpoint

Production 0f1025de11a8986e01dab32e1fe29de9e9adef19; QA 89c91394aecdaff69dc45bd41de7e293c5395ebb. Bidirectional literal source selection, scoped corrections, quotation/output-request exclusion, generic clarification without invented labels. Initial quote-only regression failure retained; Final offline run48198492921 job147944402419 success: 2026-12-09T00:44:56.1665139Z Ran 479 tests in 13.467s; 2026-12-09T00:44:56.1665385Z OK (skipped=1); 2026-12-09T00:45:09.3833745Z Ran 479 tests in 13.039s; 2026-12-09T00:45:09.3834072Z OK (skipped=1) Prior 12/12,8/8 and 88 mechanical/83 full/5 partial/56 direct are historical until exact new validation. Spanish presentation partial retained. Original/independent bidirectional run48198492953 and exact new live regressions require terminal review. [Report](092_1EB2A_FINAL_ATTRIBUTION_CLOSURE.md). No intermediate physical testing, no 1E-C, no paid compute, model/default changes, merge, release or research interference.

---

