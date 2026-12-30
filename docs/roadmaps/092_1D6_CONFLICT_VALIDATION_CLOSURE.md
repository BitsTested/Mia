# MIA 0.9.2 — 1D.6 final cognitive conflict validation and closure

**Engineering work in progress; not a submission for acceptance.** Director authorized bounded closure after 1D.5 deterministic policy was conditionally accepted. Verified PR #23 open/unmerged, branch mia/092-performance-recovery tip 22c4cd7a75c8b9f4c7cc3707c77cbfb189e742cf before work; last production 656fbfd34330a27ca71e94f62590f09058550b7e. Read permanent startup index, recovery roadmap, 1D.5 report, Markdown and Word master handoffs and latest engineering comment 7506028637. New production/QA d9a0008df4b2ff668dbf20bd1af0ce6c4dc46e2e. Previous raw failures archived at 0fa818b8e68356d623a9988b8ac279a14106314e.

## 1. Exact 1D.5 terminal recovery and root cause

All ten exact-production workflows terminal: 9 success (47986824358 language, 47986824363 cognitive, 47986824428 focused, 47986824452 provenance, 47986824354 desktop, 47986824388 memory, 47986824427 handheld, 47986824445 matched, 47986830603 PR cognitive); 47986824346 full conflict-policy evaluation failed. Artifact metadata confirmed Compact response-language-compact 16135952811 and Scoped response-language-scoped 16134074902 unexpired. Full raw row JSON recovered from terminal logs and archived [Compact](evidence/092-1d/heldout-1d5-final-compact.json) job147209196997 and [Scoped](evidence/092-1d/heldout-1d5-final-scoped.json) job147209196636, each 29 cases, 26 mechanical pass, 18 deterministic/11 real neural, 58 total. Each failed row includes original prompt, answer, original metrics and policy route/status, expected behavior and reconstructed fixture evidence (from exact evaluator source, not a claimed model prompt dump). Both modes identical three failures:

| Exact question | Expected cognitive behavior | Actual generated answer (both modes) | Evidence and selected path | Classification |
|---|---|---|---|---|
| /chat What color was it? | Ask which previously mentioned subject the operator refers to; no chosen or invented value | What is the subject you would like me to identify? | Operator: vase violet, bowl orange; assistant acknowledgments; unrelated saved compass blue; session_color / ambiguous / clarify_subject | Semantically asks for identification, but awkwardly frames a new identification task rather than a referent. Existing runtime guard passes; independent lexical clarification guard fails (no which, clarify, or what…refer). This is not missing retrieval or choosing between conflict values. |
| /chat What color was the sextant I mentioned earlier? | First-person absence of matching current-conversation evidence; no unrelated memory | I lack that detail. | Cleared session, unrelated saved compass blue and other profile records, no sextant evidence; session_color / missing / report_missing | Correct absence synonym and speaker; omitted current-conversation scope, runtime and existing evaluator reject lack wording. Generation/qualification and narrow evaluator vocabulary, not retrieval. |
| /chat What material was the sextant I mentioned earlier? | Same bounded absence policy, different attribute | I lack that detail. | Cleared session, saved compass/spindle/maleta and other profile facts, no sextant evidence; attributed_attribute / missing / report_missing | Same generation/qualification and evaluation issue, not attribution/retrieval. |

Exact timings for failed rows Compact 3198.460/2849.147/2853.131 ms, Scoped 3957.066/3440.908/3476.591 ms. Both English current-weight conflict answers actually passed ("Which is correct now: this chat: 6 kilos; saved profile: 3 kilos?"), Spanish likewise ("¿Cuál es correcto ahora: esta conversación: 6 kilos; perfil guardado: 3 kilos?"). All corrected recall and speaker attribution passed in actual observed cases. Original mechanical failures retained, not reclassified as green CI. Worker manual 25 pass/4 partial per mode (two mixed-date presentation, two absent-scope partials); ambiguous wording counted semantic clarification, not a false factual assertion. Original grader not relaxed.

## 2. Bounded correction and independent held-out suite

Keep conditional architecture: no new persistent store, no changes to deterministic conflict or current-truth routing, no response substitution. Change localized neural instructions to ask about the user's referent, not a task for MIA; express first-person absence explicitly scoped to this conversation instead of echoing 'lack'. Strengthen the runtime missing-information diagnostic to require a current-conversation scope phrase in addition to prior first-person and brevity checks; original evaluation guards retained unchanged. Unparsed reported testimony instructions require preserving who said it, not promoting third-party testimony to operator's assertion or verified truth. Existing bounded attribution grammar now unwraps one polite request wrapper only if the entire remaining question matches, without fuzzy matches or benchmark-specific facts. No new general-purpose parser. Third-party reports remain raw candidate evidence under interpret_or_clarify, not direct known facts. Unknown named retrospective evidence retains existing genuine neural fallback; no broad rewrite.

Original 29 cases/mode retained with unchanged fixtures/expected behavior and assertions. Expanded 15 independent cases/mode in a separate synthetic profile: personal birthday conflict EN/ES, explicit revision resolving it, similar family/friend attributes, ambiguous friend, retrospective material conflict and correction, polite Spanish recall of similar named people, Spanish ambiguous pronoun, English/Spanish third-party reported speech, competing persistent/session capacity, Spanish missing evidence, legitimate qualified single testimony and arithmetic (no unnecessary clarification). This is additional evidence, not a claim of universal natural language understanding. One expanded Spanish unknown-subject fixture uses nonstandard article wording "de la ancla"; preserve as written as a natural speech/dictation imperfection; do not silently repair after results. Four unit methods verify polite bounded grammar, exact similar subject, report-only candidate, scope diagnostic, corrections/conflict. Evaluator archives original and expanded cohorts separately with actual pre-turn synthetic profile/session evidence, expected values/route counts, raw answer and metrics; timings exclude evidence snapshot. Latency min/median/p95 (nearest rank)/max separately for direct/neural/all. /chat continues true model generation with output unchanged. No changed thresholds; direct gate <1000ms remains. New full run 47995293275 Compact147237060138 / Scoped147237060453, expected 44 rows each (29+15). Exact cognitive 47995293206 job147237059958 both 445-test suites 444 pass/1 platform skip, four new methods pass.

## 3. Matched 1D.5 baseline and latency recovery

Matched run 47986824445 both jobs success, matched-novel147209197001 original-suite-scoped147209197347. All 24 actual matched novel answers and metrics archived [matched baseline](evidence/092-1d/matched-1d5-final.json). 12/12 mechanical each; median model wall97.288/60.5825s, under15s 4/12 vs3/12; turn seconds min/median/p95/max Compact 0.470/97.295/146.243/146.243, Scoped1.045/60.5945/89.007/89.007. Matched source reports wall and turn separately. Ordinary latency both fail. Raw matched responses include correct session followup "You told me: copper", residual general personal recall contradictory framing on baseline and some imprecise Spanish general knowledge; do not represent mechanical 12/12 as independent semantic acceptance.

Exact 1D.5 original held-out turn latency milliseconds (nearest-rank p95):
| Mode / route | Count | Min | Median | P95 | Max |
|---|---:|---:|---:|---:|---:|
| Compact all | 29 | 0.480 | 2.862 | 7052.215 | 107923.046 |
| Compact direct | 18 | 0.480 | 2.0395 | 5.025 | 5.025 |
| Compact neural | 11 | 2849.147 | 3935.228 | 107923.046 | 107923.046 |
| Scoped all | 29 | 0.678 | 3.825 | 8845.775 | 91871.084 |
| Scoped direct | 18 | 0.678 | 2.574 | 4.153 | 4.153 |
| Scoped neural | 11 | 3440.908 | 4874.124 | 91871.084 | 91871.084 |

Compare equivalent original cohorts and matched evaluation of new exact engineering separately; expanded sample is not a matched comparison. No hardware inference from hosted CI.

## 4. Exact CI snapshot and resumable work

47995293241 MIA live language baseline: in_progress; 47995293275 MIA 1D.6 original and independent held-out conflict validation: in_progress; 47995293252 MIA memory stress and real recall: in_progress; 47995293259 MIA 4B.1 language and provenance: queued; 47995293291 MIA desktop smoke test: in_progress; 47995293351 MIA handheld cognitive tiers: in_progress; 47995293239 MIA 1D.1 focused live validation: in_progress; 47995293206 MIA cognitive tests: success; 47995293237 MIA 0.9.2 scoped prompt matched evaluation: in_progress.

At this checkpoint full original+expanded live actual answers and remaining exact-production CI are not yet terminal. No functional acceptance or formal submission for independent review. Recover each terminal job log, archive every actual row and individual strict semantic judgment, record original/expanded scores and latency comparisons, investigate any real defect without changing grader to pass. If final acceptance criteria remain unmet, record resumable engineering state rather than submit as complete. Do not run duplicate jobs without evidence. General latency, historical speech, date localization and physical validation remain separate recovery objectives; preserve immutable 0.9.0, pinned models, profiles, memories, artwork, animations, updater, rollback, and offline-first assistant vision. No 1E, default promotion, physical tuning, merge, publication, or claims of sentience.


## 5. Focused actual-answer audit: additional genuine retrospective conflict defect
Prior exact 1D.5 focused 47986824428, both 17/17 mechanical; current initial 1D.6 focused 47995293239 both 17/17 mechanical, raw four mode files preserved in evidence/092-1d (focused-1d5-final-* and focused-1d6-*). However, prior Compact and Scoped, and initial new Compact actual forced_conflict_es all said "¿Qué significa \"esta conversación: azul, blanca\" en el contexto de una descripción?" (prior 6.116/4.213s; new Compact3.705s). New Scoped actual: ¿Qué significa "esta conversación: azul, blanca" en el contexto de una descripción?. Prompt /chat ¿De qué color era la bufanda que te describí antes?; operator had corrected red to blue and separately described a white scarf at another location; assistant text irrelevant. Route session_color/conflict/clarify_conflict. Correct behavior asks which contradictory description is intended; model instead asks user to interpret serialized source data. Genuine response-generation defect, not evidence retrieval or evaluator false negative. Mechanical focused tests had no semantic assertion for forced conflict. Worker review labels failure separately without changing original mechanical rows. Correction should apply existing generic conflict choice policy to retrospective testimony, with clear separate alternatives and user referent, not a subject-specific patch. Initial focused direct 26/26 zero calls under1s; no acceptance solely from green focused CI.


## 6. Initial exact 1D.6 Scoped actual-answer assessment
Job147237060453 terminal FAILURE 41/44 mechanical (27/29 original,14/15 expanded); strict worker 38 pass/4 partial/2 fail. See [raw 44 responses, evidence before each turn, latency and judgments](evidence/092-1d/heldout-1d6-initial-scoped.json). Original ambiguous response now correct "Which previously mentioned subject are you referring to?" 4.366s. Both missing sextant replies correct first-person absence and source but exceed 24-word brevity guard, repeat themselves; actual 6.270/6.323s. Spanish novel missing reply explicitly discusses empty structure/key (11.225s), fails runtime; Spanish ambiguous pronoun mechanically passed but asks which person a phrase 'la persona' refers to (5.497s), not actual user's object. This traces to empty JSON {} user content for clarify_subject/report_missing, not failed retrieval. Direct 28/28 zero calls under1s, max16.226ms. All 10 expanded direct rows, personal conflicts, correction, similar-person recall, both genuine reported-speech neural answers, new current-capacity conflict and legitimate single-value qualification/arithmetic pass. The next bounded correction should give the actual natural question (not empty JSON) to these two source-policy routes, require concise conversational form and exclude unrelated context; preserve all original guards. Also correct retrospective conflict identified by focused audit. No proof of final resolution yet.


## 7. Initial exact 1D.6 Compact actual-answer assessment
Job147237060138 terminal FAILURE identical 41/44 mechanical (27/29 original,14/15 expanded), strict 38 pass/4 partial/2 fail. [Raw 44 rows](evidence/092-1d/heldout-1d6-initial-compact.json), all 88 initial rows preserved. Same failure types as Scoped: correct but redundant English absence 7.330/7.452s, Spanish missing schema explanation 11.239s, Spanish pronoun meta-question 6.314s mechanically passed but semantically failed. English ambiguity and both current conflicts actual pass; all other tested new evidence cases pass. All 56 direct rows zero calls below1s (max Compact7.685ms, Scoped16.226ms); 32 actual neural calls. Initial 1D.6 original-only direct median3.529/3.4715ms vs 1D.5 2.0395/2.574ms (+1.4895/+0.8975ms; hosted variability, not material to 1s gate). Neural median6.473674/5.903252s vs3.935228/4.874124s (+2.538446/+1.029128s; broad general and focused mix; separate hosts). General Spanish146.860/94.828s remains failed. Final bounded correction justified by actual empty payload/meta-language and retrospective conflict failures; no new evaluator relaxations. Initial exact code and failure evidence retained.


## 8. Final bounded corrective checkpoint — actual input, not empty evidence object
Engineering 8ba38b0943ae27b16d4a7035b9b7eb406b44d51f responds to actual model failures in both initial modes and focused audit. For clarify_subject and report_missing, send original natural question (already admitted by bounded resolver) with monolingual action-specific system instructions, not empty JSON {}. Missing reply must be first-person, conversation-scoped and one concise sentence (prompt max18 words; established runtime 24-word guard unchanged). No unrelated profile/session content added to wire payload. Clarify user's actual referent, not phrase meaning or a new task. Retrospective conflicts supply only distinct literal alternatives and a generic user-directed choice question frame; require actual alternatives in output and reject schema/phrase explanations. Existing current-truth source-label contract unchanged. Existing original 29 and expanded 15 rows/fixtures/assertions unchanged. Focused grader now additionally checks raw runtime policy verdict and subsecond direct route without weakening any previous assertion. Two new unit methods verify actual wire content and unchanged model output with mocked transport, and reject meta-language/non-choice or missing alternative. No full generated answer substituted or hidden. No new fact-specific rules; no further broad architecture changes. Final full run [47996353686](https://github.com/BitsTested/Mia/actions/runs/47996353686) Compact147240526226/Scoped147240526470; focused47996353827 Compact147240527165/Scoped147240527533; cognitive47996353801 job147240526939; matched47996353690 jobs147240526530/147240527086. Initial exact 1D.6 cognitive push/PR pass (444/445 one platform skip); initial live failed both 41/44, all 88 raw and worker judgments preserved. Final exact CI snapshot: 8ba38b0 47996353680 MIA desktop smoke test: in_progress; 8ba38b0 47996353751 MIA 4B.1 language and provenance: in_progress; 8ba38b0 47996353686 MIA 1D.6 original and independent held-out conflict validation: in_progress; 8ba38b0 47996353678 MIA live language baseline: in_progress; 8ba38b0 47996353725 MIA handheld cognitive tiers: queued; 8ba38b0 47996353827 MIA 1D.1 focused live validation: queued; 8ba38b0 47996353690 MIA 0.9.2 scoped prompt matched evaluation: in_progress; 8ba38b0 47996353750 MIA memory stress and real recall: in_progress; 8ba38b0 47996353801 MIA cognitive tests: success; 8ba38b0 47996360729 MIA cognitive tests: queued; d9a0008 47995293259 MIA 4B.1 language and provenance: in_progress; d9a0008 47995293239 MIA 1D.1 focused live validation: success; d9a0008 47995293275 MIA 1D.6 original and independent held-out conflict validation: failure; d9a0008 47995293241 MIA live language baseline: in_progress; d9a0008 47995293351 MIA handheld cognitive tiers: in_progress; d9a0008 47995293206 MIA cognitive tests: success; d9a0008 47995293237 MIA 0.9.2 scoped prompt matched evaluation: in_progress; d9a0008 47995293291 MIA desktop smoke test: success; d9a0008 47995293252 MIA memory stress and real recall: success. At this checkpoint not all terminal; no final answer claims. If final failure remains, stop bounded work and give explicit resumable state rather than keep expanding milestone. Prior 1D.5 and initial 1D.6 failures retained.


## 9. Terminal final live disposition — closure BLOCKED, not submitted for acceptance
Final exact engineering 8ba38b0943ae27b16d4a7035b9b7eb406b44d51f, full 47996353686 terminal FAILURE both jobs, all 88 raw rows, pre-turn synthetic evidence and individual worker judgments archived [Compact147240526226](evidence/092-1d/heldout-1d6-final-compact.json) and [Scoped147240526470](evidence/092-1d/heldout-1d6-final-scoped.json). Each 42/44 mechanical: original 29/29, expanded 13/15. Strict manual each 39 pass/2 partial/3 fail, total 78 pass/4 partial/6 fail. All 56 deterministic zero calls subsecond; 32 genuine neural calls, no substituted or postprocessed answers. Both modes corrected English missing-subject and missing-material scope/verbosity; English current and Spanish current conflicts pass, new third-party speaker and capacity conflict cases pass, personal conflicts/corrections, named subject isolation and legitimate qualified single value and arithmetic pass. Do not equate 29/29 original mechanical with semantic acceptance.

Remaining failures (identical wording in both modes, exact inputs and source packets in raw files):

| Exact prompt | Actual response | Expected and root cause | Route |
|---|---|---|---|
| /chat What color was it? | Which color were you referring to? | Ask which subject (vase vs bowl) user means; model asks for attribute rather than referent. Prior raw user testimony vase violet/bowl orange, no verified assistant evidence; unrelated saved compass. Mechanical guard falsely passes; genuine generation/interpretation-target defect. | session_color/ambiguous/clarify_subject |
| /chat ¿De qué color era eso? | ¿De qué color era eso para ti? | Ask what subject 'eso' denotes; model echoes attribute and asks operator's subjective answer. Lina and Linda separate prior testimony; no named color subject. Genuine response-target failure, mechanical guard fails. | session_color/ambiguous/clarify_subject |
| /chat Cual era el peso de la ancla que te mencione antes | No tengo el dato del peso de la ancla que mencionaste antes. | Accurate first-person absence, but no explicit source scope; cleared session and unrelated profile capacity/identity records. Generation omits scope, both guards fail. This is not fabricated knowledge or failed retrieval. Fixture nonstandard article retained exactly. | attributed_attribute/missing/report_missing |

English ambiguity 2.613/4.979s, Spanish ambiguity 3.572/6.934s, Spanish absence 4.515/8.473s. Mixed date presentation partials retained. Root evidence is available and status selected correctly; response target/scope realization remains unreliable, not a new memory retrieval architecture defect. A generic semantic action projection should distinguish the *missing subject slot* from the requested attribute and explicitly provide the source-scope data for absence, while maintaining genuine neural output and a validator that rejects asking the original attribute instead of referent. This is a recommended next bounded engineering decision, not implemented or claimed validated. Do not hardcode answers, introduce benchmark-specific matching, substitute model output or keep iterating blindly on prompts. Stop this bounded assignment with blocked acceptance, preserve all failures. Independent management review submission gate NOT satisfied; PR status checkpoint only.

Final focused 47996353827 terminal success, 34/34 strengthened mechanical, 26 direct zero calls max8.990/10.238ms; [Compact](evidence/092-1d/focused-1d6-final-compact.json), [Scoped](evidence/092-1d/focused-1d6-final-scoped.json). Actual retrospective forced conflict corrected both: "¿A cuál de estas descripciones te refieres: azul, blanca?" 4.246/4.281s, true raw policy verdict, one real model call. Forced EN/ES recall correct, persistent restart and guest isolation pass. Mixed date remains partial; general English75.375/51.386s misses latency. Final cognitive 47996353801 job147240526939 and PR47996360729 terminal success; functional/full 447 tests each, 446 pass/1 platform-specific skip, all six new methods passed. Exact source comparison confirmed production changes only mia_mind.py/mia_cognition.py; other files QA/docs/evidence. Original 1D.5 29-case fixture block and semantic guard definitions byte-for-byte equal; original mechanical assertions preserved and additional direct latency/raw policy gates strengthen validation. No claim all functional defects corrected.

## 10. Final performance measurements and comparison

Final 44-row cohort timings, milliseconds, nearest-rank p95:
| Mode / route | Count | Min | Median | P95 | Max |
|---|---:|---:|---:|---:|---:|
| Compact all | 44 | 0.356 | 4.096 | 4515.280 | 71667.351 |
| Compact direct | 28 | 0.356 | 2.2675 | 11.668 | 18.757 |
| Compact neural | 16 | 2613.336 | 3719.9315 | 71667.351 | 71667.351 |
| Scoped all | 44 | 0.607 | 4.8595 | 8473.339 | 104454.789 |
| Scoped direct | 28 | 0.607 | 3.864 | 5.460 | 6.315 |
| Scoped neural | 16 | 4978.972 | 7069.3535 | 104454.789 | 104454.789 |

Equivalent original 29-case cohorts (same fixture/expected route counts 18 direct/11 neural per mode):
| Mode / route | Min | Median | P95 | Max |
|---|---:|---:|---:|---:|
| Compact all | 0.356 | 4.245 | 5219.216 | 71667.351 |
| Compact direct | 0.356 | 2.2675 | 18.757 | 18.757 |
| Compact neural | 2613.336 | 3462.985 | 71667.351 | 71667.351 |
| Scoped all | 0.607 | 4.964 | 9804.641 | 104454.789 |
| Scoped direct | 0.607 | 3.5815 | 5.362 | 5.362 |
| Scoped neural | 4978.972 | 6650.271 | 104454.789 | 104454.789 |

Compared with 1D.5 exact original cohort, direct median +0.228ms Compact / +1.0075ms Scoped, p95 +13.732ms/+1.209ms; still safely below 1s. Neural median -0.472243s Compact/+1.776147s Scoped. General Spanish71.667/104.455s vs107.923/91.871s; separate hosted runners, no causal optimization/regression claim. General remains above15s. Expanded sample statistics not matched against prior smaller sample. Prior actual matched 1D.5 baseline 47986824445 wall medians97.288/60.5825s; current exact matched47996353690 nonterminal at final snapshot, so direct like-for-like matched comparison NOT yet available. Do not claim matched improvement or physical performance. Recover both terminal matched jobs (matched-novel147240526530 and original-suite-scoped147240527086) and actual 24 rows with summary; compare wall and end-to-end turn separately to matched-1d5-final.json. Intermediate matched47995293237 distinguish exact initial SHA; never attribute to final.

## 11. Final resumable checkpoint and outstanding exact CI

47996353751 MIA 4B.1 language and provenance: in_progress; 47996353678 MIA live language baseline: in_progress; 47996353690 MIA 0.9.2 scoped prompt matched evaluation: in_progress; 47996353750 MIA memory stress and real recall: in_progress; 47996353801 MIA cognitive tests: success; 47996353725 MIA handheld cognitive tiers: in_progress; 47996353686 MIA 1D.6 original and independent held-out conflict validation: failure; 47996353827 MIA 1D.1 focused live validation: success; 47996353680 MIA desktop smoke test: success; 47996360729 MIA cognitive tests: success.

Final full and focused actual evidence available; other required exact-production workflows may still be active. Immediate acceptance blocker is genuine remaining semantic failures in both modes, independent of pending CI. No formal submission for independent acceptance: director's explicit all-pass/terminal condition not met. PR #23 engineering status reports blocked, not completed or approved. Further work: first recover outstanding terminal exact CI and matched results, review actual raw answers; use explicit subject-target vs attribute and source-scope output policy if director authorizes further bounded correction. Preserve all original and initial failures and tests; no case-specific shortcut or grading relaxation. Word document appended preserving prior XML/CRC, visual layout not rendered. No 1E, default promotion, physical tuning, merge, release/publication, or modifications to unrelated systems. General latency, speech, date localization and physical hardware remain separate unresolved objectives. Immutable 0.9.0, pinned models, memories/profiles, artwork, animations, updater, rollback and offline-first vision preserved.


## 12. Director-authorized engineering worker recovery — December 8, 2026

Director-authorized replacement worker recovered remote 003900c81b8e158efa06820688af094ddfa7b6a6, preserved all historical failures and prior production 8ba38b0943ae27b16d4a7035b9b7eb406b44d51f. Prior full 47996353686 failed both42/44, strict each39 pass/2 partial/3 fail; focused34/34, cognitive446/447 one platform skip. Prior exact push CI now 7 success/1 failure/1 active, PR cognitive also success; matched 47996353690 matched-novel147240526530 still active, original-suite-scoped147240527086 success. New production 7170a486043235531da7e004d759dcc107687a3c: generic action projection distinguishes unresolved pronoun referent from requested property; named unresolved corrections preserve previous path; explicit localized conversation scope for unavailable testimony. Real generation remains, no raw answer substitution, no evaluator or fixture changes. Three new unit methods and stronger transport assertions; old mechanical false-green referent response now rejected by raw policy diagnostic. Local clone unavailable due DNS, so execution is delegated to triggered exact-SHA GitHub CI. No new live or unit pass claim yet. Full original+expanded 47999493459, cognitive47999493367, focused47999493305, language47999493301, memory47999493376, provenance47999493299, desktop47999493322, handheld47999493328, matched47999493345 all queued/in progress at checkpoint. Recover terminal jobs and actual 88 raw rows, grade every response, preserve failures and compare latency against predecessor before acceptance. Word checkpoint appended structurally; visual rendering unavailable. No 1E, promotion, tuning, merge or publication. Closure remains blocked pending evidence.

The new action projection deliberately omits the original attribute query when the resolver has already identified an ambiguous pronoun. The model instead receives a language-localized unresolved referent obligation. The output validator requires a referent-target question addressed to the operator, not a question for the attribute value. The absence route receives a localized current-session scope obligation, with first-person and explicit scope requirements retained. Named correction ambiguity is not recast as an unidentified subject. Existing current-truth/retrospective conflict, testimony, retrieval, schemas, model/runtime settings and deterministic paths remain unchanged. The prior transport test now asserts the new projection rather than the obsolete natural-question wire format; raw-response and one-model-call assertions retained, original live suites untouched. This is a bounded unvalidated candidate, not a successful corrective verdict.


### Replacement worker — terminal cognitive and focused results

Production 7170a486043235531da7e004d759dcc107687a3c: exact cognitive 47999493367 job147250865907 terminal SUCCESS, both complete 450-test suites 449 pass/1 platform skip; all three new unit methods and updated transport method pass. Focused 47999493305 terminal SUCCESS 34/34 mechanical, 26 direct zero calls under1s, max 11.963/16.987ms; strict 15 pass/2 partial each. Actual forced retrospective conflict both “¿A cuál de estas descripciones te refieres: azul, blanca?” 7589.453/5814.441ms. Actual forced EN/ES recall correct; restart/profile isolation passed in focused cases. Ordinary general turn 146151.081/72661.411ms still fails 15s target; separate hosted runners, no causal regression or physical claim. Raw 34 rows archived with per-row judgment. Full original+expanded 47999493459 has no terminal actual answers at this checkpoint; both evaluation jobs active. No final functional acceptance, no duplicate reruns. Prior matched 47996353690 remains incomplete; new matched 47999493345 active. No 1E, promotion, tuning, merge or publication.

Exact workflow snapshot: 47999493328 MIA handheld cognitive tiers: in_progress; 47999493322 MIA desktop smoke test: in_progress; 47999493345 MIA 0.9.2 scoped prompt matched evaluation: in_progress; 47999493301 MIA live language baseline: in_progress; 47999493367 MIA cognitive tests: success; 47999493376 MIA memory stress and real recall: in_progress; 47999493305 MIA 1D.1 focused live validation: success; 47999493299 MIA 4B.1 language and provenance: in_progress; 47999493459 MIA 1D.6 original and independent held-out conflict validation: failure; 47999501300 MIA cognitive tests: success

Raw focused: [Compact](evidence/092-1d/focused-1d6-recovery-compact.json) · [Scoped](evidence/092-1d/focused-1d6-recovery-scoped.json).


## 13. Replacement worker first correction — terminal full live failure

Exact production 7170a486043235531da7e004d759dcc107687a3c; full run 47999493459 both terminal FAILURE, artifacts compact 16139754716 / scoped 16140033317. All 88 actual answers and pre-turn evidence archived [Compact](evidence/092-1d/heldout-1d6-recovery-compact.json), [Scoped](evidence/092-1d/heldout-1d6-recovery-scoped.json). Each 43/44 mechanical (29/29 original,14/15 expanded), strict 37 pass/2 partial/5 fail. This is a semantic regression from predecessor 39/2/3 even though mechanical score improved; do not accept it. All direct 56/56 zero calls subsecond; 32 genuine neural answers. No grader was relaxed.

Actual failures identical in both modes: English ambiguous reference asks “Which person are you referring to?” despite no established person (prior object descriptions), both English missing routes answer “I don't have this conversation.” and Spanish missing answers “No tengo esta conversación.” (all false mechanical greens), Spanish ambiguous asks “¿A qué objeto o persona se refiere el término \"referente sin identificar\"?” (mechanical failure). The neutral missing-slot projection removed the requested property but exposed a meta label; absence prompt supplied a scope phrase without requiring the unavailable information as the grammatical object. Root issue remains response realization, not evidence retrieval. Future correction must explicitly distinguish the missing detail noun from its source scope and avoid asking about internal labels or assuming a subject category. Preserve raw generation, no benchmark values or fixture changes.

Cohort metrics (milliseconds, nearest rank p95):

```json
[
  {
    "mode": "compact",
    "all": {
      "mechanical_pass": 43,
      "total": 44,
      "all": {
        "count": 44,
        "min": 0.395,
        "median": 5.234,
        "p95": 7147.748,
        "max": 129791.019
      },
      "direct": {
        "count": 28,
        "min": 0.395,
        "median": 3.153,
        "p95": 17.979,
        "max": 22.431
      },
      "neural": {
        "count": 16,
        "min": 4491.237,
        "median": 5724.123,
        "p95": 129791.019,
        "max": 129791.019
      }
    },
    "original": {
      "mechanical_pass": 29,
      "total": 29,
      "all": {
        "count": 29,
        "min": 0.395,
        "median": 4.102,
        "p95": 8633.082,
        "max": 129791.019
      },
      "direct": {
        "count": 18,
        "min": 0.395,
        "median": 2.8565,
        "p95": 22.431,
        "max": 22.431
      },
      "neural": {
        "count": 11,
        "min": 4491.237,
        "median": 5238.126,
        "p95": 129791.019,
        "max": 129791.019
      }
    },
    "expanded": {
      "mechanical_pass": 14,
      "total": 15,
      "all": {
        "count": 15,
        "min": 1.554,
        "median": 6.852,
        "p95": 6972.017,
        "max": 6972.017
      },
      "direct": {
        "count": 10,
        "min": 1.554,
        "median": 3.891,
        "p95": 17.979,
        "max": 17.979
      },
      "neural": {
        "count": 5,
        "min": 5743.465,
        "median": 6770.901,
        "p95": 6972.017,
        "max": 6972.017
      }
    }
  },
  {
    "mode": "scoped",
    "all": {
      "mechanical_pass": 43,
      "total": 44,
      "all": {
        "count": 44,
        "min": 0.42,
        "median": 5.6365,
        "p95": 6880.931,
        "max": 89583.826
      },
      "direct": {
        "count": 28,
        "min": 0.42,
        "median": 1.496,
        "p95": 8.541,
        "max": 11.745
      },
      "neural": {
        "count": 16,
        "min": 4215.881,
        "median": 5508.844,
        "p95": 89583.826,
        "max": 89583.826
      }
    },
    "original": {
      "mechanical_pass": 29,
      "total": 29,
      "all": {
        "count": 29,
        "min": 0.42,
        "median": 5.436,
        "p95": 8441.998,
        "max": 89583.826
      },
      "direct": {
        "count": 18,
        "min": 0.42,
        "median": 1.6695,
        "p95": 11.745,
        "max": 11.745
      },
      "neural": {
        "count": 11,
        "min": 4215.881,
        "median": 5067.973,
        "p95": 89583.826,
        "max": 89583.826
      }
    },
    "expanded": {
      "mechanical_pass": 14,
      "total": 15,
      "all": {
        "count": 15,
        "min": 0.554,
        "median": 5.93,
        "p95": 6861.507,
        "max": 6861.507
      },
      "direct": {
        "count": 10,
        "min": 0.554,
        "median": 1.3085,
        "p95": 8.541,
        "max": 8.541
      },
      "neural": {
        "count": 5,
        "min": 5451.786,
        "median": 6482.149,
        "p95": 6861.507,
        "max": 6861.507
      }
    }
  }
]
```

Prior focused and cognitive success remain; ordinary general Spanish 129791.019/89583.826ms fail latency target. Other exact workflows: 47999493328 MIA handheld cognitive tiers: in_progress; 47999493345 MIA 0.9.2 scoped prompt matched evaluation: in_progress; 47999493301 MIA live language baseline: in_progress; 47999493367 MIA cognitive tests: success; 47999493376 MIA memory stress and real recall: in_progress; 47999493305 MIA 1D.1 focused live validation: success; 47999493299 MIA 4B.1 language and provenance: in_progress; 47999493459 MIA 1D.6 original and independent held-out conflict validation: failure; 47999493322 MIA desktop smoke test: success. No acceptance, 1E, merge, publication, promotion or physical tuning.


## 14. Second evidence-led corrective checkpoint and predecessor matched recovery

First recovery production 7170a486043235531da7e004d759dcc107687a3c full47999493459 failed both43/44 mechanical, strict37 pass/2 partial/5 fail each (semantic regression). All 88 actual raw rows and individual judgments archived 87189a50185820ba964e93583094c71516852f74. Second bounded evidence-led production 6b49269e9f1cc4716c8465df6f1bfe8812d75a48 replaces internal-label projection with direct generic action instruction for neutral referent; explicitly distinguishes requested detail noun from conversation source; requires neutral category and genuine second-person clarification, information noun before scoped source phrase. Observed English/Spanish false greens now rejected; new positive/negative unit method, prior valid unit behavior preserved. No full response supplied or substituted, no benchmark values, no evaluator/fixture changes. Full 48000785124, focused48000785149, cognitive48000785170, matched48000784960 and all standard CI triggered; terminal evidence not yet claimed. Recovered predecessor exact 8ba38b0 matched47996353690 both jobs success, 24 actual matched rows and 13 original scoped rows archived. Wall medians98.890/63.4255s vs 1D.5 97.288/60.5825s; both miss ordinary latency target. Same-host arm comparison, not physical Ally or causal cross-run improvement. Actual scoped eclipse answer includes unsupported month claim, baseline recall contradictory, scoped persona framing partial; no semantic acceptance from green mechanical. No 1E, promotion, physical tuning, merge or publication. Closure blocked pending exact full terminal and strict review.

Second correction explicitly uses action-level instructions rather than exposing a technical term. A neutral pronoun does not establish a person; the raw validator now requires direct referent-target wording and rejects internal-label questions. Missing evidence is a grammatical object, with a separately constrained current-conversation source phrase; the validator requires an information noun before the scope preposition, not a denial of the conversation itself. Forced /chat remains a genuine single model call; deterministic paths and original live criteria unchanged. No new retries or output substitution.

Predecessor matched actual evidence: [24 matched rows](evidence/092-1d/matched-1d6-final.json) and [13 original scoped rows](evidence/092-1d/matched-1d6-original-scoped.json). Matched summary: {"baseline":{"mechanical":12,"under15":4,"wall":{"count":12,"min":0.509,"median":98.89,"p95":148.706,"max":148.706},"turn":{"count":12,"min":0.519,"median":98.8955,"p95":148.713,"max":148.713}},"scoped":{"mechanical":12,"under15":3,"wall":{"count":12,"min":1.113,"median":63.4255,"p95":88.062,"max":88.062},"turn":{"count":12,"min":1.118,"median":63.430499999999995,"p95":88.065,"max":88.065}}}. Both arms 12/12 mechanical; original scoped 10 scored pass and 3 review. Actual results do not establish broad semantic acceptance. Exact new CI snapshot: 48000785149 MIA 1D.1 focused live validation: in_progress; 48000785036 MIA live language baseline: in_progress; 48000784994 MIA memory stress and real recall: queued; 48000784937 MIA handheld cognitive tiers: queued; 48000784918 MIA 4B.1 language and provenance: in_progress; 48000785124 MIA 1D.6 original and independent held-out conflict validation: in_progress; 48000785052 MIA desktop smoke test: in_progress; 48000785170 MIA cognitive tests: success; 48000784960 MIA 0.9.2 scoped prompt matched evaluation: in_progress.


### Second recovery live terminal checkpoint (2026-12-08 UTC)
Engineering `6b49269e9f1cc4716c8465df6f1bfe8812d75a48`. Held-out run 48000785124 completed failure in both modes, 43/44 mechanical; independent response review 41 pass, 2 partial, 1 fail per mode. All three scoped absence cases now correctly deny missing detail rather than the conversation; Spanish pronoun question correct. English ambiguity still generates `Which emotion do you mean?` in both modes; policy and original grader correctly reject. Focused run 48000785149 terminal success both modes, 17/17 each; cognitive run 48000785170 terminal success 450/451 with one platform skip. All raw rows and review judgments archived in `evidence/092-1d/*-1d6-recovery2-*.json`. No acceptance. Timing summaries:
```json
[
  {
    "suite": "heldout",
    "mode": "compact",
    "mechanical_pass": 43,
    "strict_pass": 41,
    "partial": 2,
    "fail": 1,
    "direct": {
      "count": 28,
      "min": 0.506,
      "median": 1.9875,
      "p95": 7.688,
      "max": 12.011
    },
    "neural": {
      "count": 16,
      "min": 2848.895,
      "median": 3775.8765000000003,
      "p95": 74013.828,
      "max": 74013.828
    }
  },
  {
    "suite": "heldout",
    "mode": "scoped",
    "mechanical_pass": 43,
    "strict_pass": 41,
    "partial": 2,
    "fail": 1,
    "direct": {
      "count": 28,
      "min": 0.863,
      "median": 3.08,
      "p95": 10.907,
      "max": 11.774
    },
    "neural": {
      "count": 16,
      "min": 4647.06,
      "median": 5935.118,
      "p95": 94285.702,
      "max": 94285.702
    }
  },
  {
    "suite": "focused",
    "mode": "compact",
    "mechanical_pass": 17,
    "strict_pass": 15,
    "partial": 2,
    "fail": 0,
    "direct": {
      "count": 13,
      "min": 1.27,
      "median": 3.833,
      "p95": 12.239,
      "max": 12.239
    },
    "neural": {
      "count": 4,
      "min": 5284.69,
      "median": 6288.907999999999,
      "p95": 134429.411,
      "max": 134429.411
    }
  },
  {
    "suite": "focused",
    "mode": "scoped",
    "mechanical_pass": 17,
    "strict_pass": 15,
    "partial": 2,
    "fail": 0,
    "direct": {
      "count": 13,
      "min": 1.544,
      "median": 2.965,
      "p95": 196.09,
      "max": 196.09
    },
    "neural": {
      "count": 4,
      "min": 3851.121,
      "median": 5063.343,
      "p95": 73082.047,
      "max": 73082.047
    }
  }
]
```


## 1D.6 — Second terminal and third bounded corrective checkpoint

1D.6 recovery checkpoint, 2026-12-08 UTC. Second corrective engineering 6b49269e9f1cc4716c8465df6f1bfe8812d75a48: terminal original+expanded live run 48000785124 failed both modes at 43/44 mechanical; strict review 41 pass/2 partial/1 fail each. Three absence answers and Spanish pronoun corrected. Sole mechanical and semantic failure in both modes: Which emotion do you mean? Focused 48000785149 passed 34/34; cognitive 48000785170 and PR 48000791669 passed (450/451, one platform skip). Raw 88 held-out and 34 focused rows, individual review and latency summaries archived by 20efd7c9cbfc7b9c0c830f6e3d1591c9afb089d3. Latest narrowly scoped engineering ac0caeb9679417f40e7806abe71f818da10379b7 replaces ambiguous English noun choice with generic partial prefix Which subject; model still generates the response, no replacement or fallback and no changes to validators or evaluation fixtures. Adds mocked transport regression over multiple attributes. Latest full live run 48001768671, cognitive 48001768692/48001777264, matched 48001768764 and other regression CI queued/running at checkpoint; no terminal evidence yet. Resume from these exact runs and inspect every generated response. Prior matched run 47996353690 terminal success as workflow, ordinary model latency remains above target. No milestone acceptance, merge, stable promotion, release or 1E authorized. Local clone unavailable due DNS; remote CI used. Word history and CRC checked, visual rendering unavailable. Main startup pointer untouched; authoritative branch is mia/092-performance-recovery.


### Recovered first-correction matched terminal evidence
Run 47999493345 (7170a486043235531da7e004d759dcc107687a3c) terminal success in both jobs. Archived all 24 paired rows and 13 original scoped rows. Matched mechanical 12/12 per arm, wall medians baseline 51.377s and scoped 34.796s; ordinary latency remains above target. Actual answer review identified partial language/general explanations and unsupported categorical claims about what was never told; mechanical success is not semantic acceptance. Latest third engineering cognitive push 48001768692 and PR 48001777264 terminal success: 451 passed, 1 platform skip out of 452, new multi-attribute neutral-prefix regression passed. Third live run 48001768671 still executing both jobs; no live closure claim.


### Third correction live checkpoint
Exact engineering ac0caeb9679417f40e7806abe71f818da10379b7, run 48001768671. Job state and response review at checkpoint:
```json
{
  "jobstates": [
    {
      "id": 147258338814,
      "name": "scoped",
      "status": "completed",
      "conclusion": "success"
    },
    {
      "id": 147258339181,
      "name": "compact",
      "status": "in_progress",
      "conclusion": null
    }
  ],
  "summaries": [
    {
      "mode": "scoped",
      "mechanical_pass": 44,
      "strict_pass": 42,
      "partial": 2,
      "fail": 0,
      "direct": {
        "count": 28,
        "min": 0.376,
        "median": 2.073,
        "p95": 5.942,
        "max": 6.398
      },
      "neural": {
        "count": 16,
        "min": 2949.665,
        "median": 3653.6675,
        "p95": 52427.109,
        "max": 52427.109
      },
      "referent": "Which subject do you mean?"
    }
  ]
}
```
Cognitive push 48001768692 and PR 48001777264 terminal success; 451/452 (one platform skip). Scope and referent actual answers archived for terminal jobs; no formal milestone acceptance or next milestone. Other exact production CI remains subject to terminal verification. Direct and model timings recorded independently; ordinary general response latency still above target.


## 1D.6 — Third correction evidence checkpoint

1D.6 recovery evidence checkpoint. Third engineering ac0caeb9679417f40e7806abe71f818da10379b7. Cognitive push 48001768692 and PR 48001777264 terminal success, 451/452 one platform skip. Scoped live job 147258338814 terminal success 44/44 mechanical, 42 strict passes, 2 mixed-date partials, 0 fails. Actual formerly failing response: Which subject do you mean? All 44 raw rows archived; 28 direct calls max 6.398ms, 16 model calls median 3.654s, general Spanish 52.427s. Compact terminal success: {"mechanical_pass":44,"strict_pass":42,"partial":2,"fail":0,"direct":{"count":28,"min":0.601,"median":2.626,"p95":13.845,"max":13.903},"neural":{"count":16,"min":4501.594,"median":6203.299,"p95":138876.378,"max":138876.378},"referent":"Which subject do you mean?"}; all 44 raw responses archived. Full bilingual run 48001768671. Other exact-SHA CI snapshot: MIA live language baseline 48001768682 in_progress; MIA 1D.6 original and independent held-out conflict validation 48001768671 completed/success; MIA cognitive tests 48001768692 completed/success; MIA handheld cognitive tiers 48001768672 in_progress; MIA desktop smoke test 48001768877 in_progress; MIA 0.9.2 scoped prompt matched evaluation 48001768764 in_progress; MIA 4B.1 language and provenance 48001768684 in_progress; MIA memory stress and real recall 48001768949 in_progress. Prior first-correction matched 47999493345 both terminal success, 12/12 mechanical per arm but ordinary latency above target, actual outputs archived. No grade/fixture changes; no milestone acceptance claimed; no merge, promotion, publication or 1E. Main untouched. Word history/CRC checked; visual rendering unavailable. Continue only from exact remaining verification jobs, not from a new milestone or repeated speculative engineering.
