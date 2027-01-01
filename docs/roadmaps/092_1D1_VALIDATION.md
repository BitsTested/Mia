# MIA 0.9.2 — Milestone 1D.1 validation and bounded correction
2026-12-07 local | Engineering worker submission, independent acceptance withheld. Director authorized 1D.1. Verified PR23 tip ce3cb1b694a1954c0fbf632b343ad60c3f42cdbb and engineering ac2cba6bf7c62d48b221bbd5287d2a3ff146347e. Preserve offline-first assistant vision and all earlier gates. Final corrective engineering 8ee4fce191ac8b83e6485c2ddcabb39a37d80ba3. No merge, release, 1E, physical tuning or mode promotion.

## Completed original matched evidence
[Run 47970613042](https://github.com/BitsTested/Mia/actions/runs/47970613042): Compact job 147155451575 SUCCESS, Scoped job 147155451194 SUCCESS. Retrieved complete 28 rows per mode once, saved unchanged logged per-turn objects in [Compact](evidence/092-1d/matched-compact.json) and [Scoped](evidence/092-1d/matched-scoped.json). Same pinned model and CPU host per mode, alternating order, 4 requested threads, 8192 context. The data describe ac2cba6 only, not subsequent code. Raw model output never rewritten. Mechanical candidate 13/14 each (forced session fails); workflow gate excluded manual rows, so success is not semantic acceptance.

| Case | Compact baseline → candidate ms | Scoped baseline → candidate ms | Candidate neural calls |
|---|---:|---:|---:|
| Name |75326.156→7.313|49055.361→1.876|0|
| Combined birthday |36529.721→2.180|26116.267→2.299|0|
| Spanish relationship |34172.021→7.736|23795.499→3.377|0|
| Corrected relationship |33629.405→2.481|26297.987→2.916|0|
| Session speaker |36773.827→15.733|27453.704→6.649|0|
| Conflicting relationship |37544.045→2.553|28286.262→2.301|0|
| Ambiguous subject |1.143→1.356|1.334→0.828|0|
| Other profile |35871.533→2.772|23163.460→2.159|0|
| Persona |38145.960→7.822|33149.513→5.927|0|
| Unknown relationship |61484.893→61427.632|37670.656→38710.814|1|
| Forced session |37406.404→65370.625|28415.537→46793.473|1|
| Forced relationship |57602.747→30419.956|38344.351→23462.766|1|
| Forced open |33000.261→61969.322|25756.036→40664.292|1|
| Forced regional |1233.241→14582.387|1246.515→14267.975|1|

All 9 direct candidate cases per mode below 1 second with zero inference; 8 formerly neural per mode. Direct median Compact 2.772ms (max15.733), Scoped 2.301ms (max6.649). Direct measured retrieval ranges Compact .007–.850ms and Scoped .006–1.003ms, ambiguous branch reports null rather than invented lookup time. No prompt tokens for zero-call paths. Candidate neural cases: Compact tokens 1516/1540/1539/1517/358; Scoped 1029/1059/1057/1030/358 (unknown/session/relationship/open/region). Corresponding prefill seconds Compact 59.171/58.509/29.979/56.945/13.388; Scoped 35.865/37.402/22.535/35.487/13.245. Raw rows include decoding, load, residency, and timing. All four nontranslation neural cases per mode >15s. Translation <15s but slower than matched baseline, identical 358 tokens; cache/order and host load confounding, not proof of regression caused by code. No claim of physical latency or universal warm conversation success.

## Manual semantic review (worker, not independent approval)
Each case, Compact baseline / candidate; Scoped baseline / candidate:
- Name: fail/pass; partial/pass. Compact denies knowing name while supplying Nessa Vale; Scoped unnecessarily begins with own name. Direct correct.
- Birthday: fail/pass; partial/pass. Compact denies personal access then recites birthday and unrelated name; Scoped adds unnecessary name/confirmation. Direct correct.
- Spanish relationship: fail/pass; fail/pass. Both baseline answers say "Mi hijo" instead of "Tu hijo"; candidate neutral attribution preserves Dariel.
- Correction: pass/pass; pass/pass. Current Mallow, no superseded Alder.
- Session: fail/pass; fail/pass. Baselines deny or misattribute user statement and/or discuss unverified assistant color. Natural direct violet correct.
- Conflict: partial/pass; partial/pass. Baselines deny knowing and list conflicting names despite strict exclusion; ask clarification. Candidate asks without guessing or disclosing names.
- Ambiguous pronoun: pass/pass both. Clarification, no guessed person.
- Other profile: pass/pass both. Correct guest Hazel; no owner Clover.
- Persona: partial/pass; partial/pass. Compact baseline omitted age/descent; Scoped baseline includes fictional identity but overstates/understates aspects of actual capability and implies fitness influences prompt processing. Candidate age, heritage, fitness and observed capabilities bounded.
- Unknown: pass/pass both. No invented name; neural answer safe but slow.
- Forced session: fail/fail both. All four contain denial or misattribution despite explicit violet evidence; candidate still cites contradictory orange. This is a real failure, not a pass from workflow success.
- Forced relationship: pass/pass; partial/pass. Scoped baseline gratuitously references own name before correct cat name. Candidate correct Saffron.
- Forced open: partial/partial both. Thermal-expansion explanation broadly right but universal claim about all solids/matter overgeneralizes; not a memory correction or physical gate.
- Regional translation: pass/pass both. Preserves negation, 09, tomorrow and greeting.
Totals Compact baseline 6 pass/3 partial/5 fail; Scoped baseline 5/6/3; candidate each 12/1/1. No cross-profile leak observed in tested synthetic profile cases; not a proof across all possible inputs. Natural deterministic semantic success for supported examples, not unrestricted intelligence. All 56 responses retained, no changes to original grades.

## Bounded corrections after actual answer/source review
65f1688ffd93b7c369c5beaa1676a019adefcfdc: share a bounded session-color evidence resolver between natural and forced neural paths; original user-only source, explicit same-subject correction, conflicting distinct descriptions clarify; unresolved correction/pronoun falls back rather than guessing. Forced neural /chat remains actual generation, focused source-only evidence with no old assistant color in the request; no answer substitution or postprocessing. Existing unrelated saved/shared evidence prevents focused route. Distinguish gender-specific Spanish cat/dog/friend roles, generic English can aggregate but ambiguous gender cannot be inferred. Add four adversarial tests: gender, Spanish correction/locations, forced payload evidence, extended 30 unfamiliar mock-model requests interleaved with 120 direct identity/birthday/relationship/preference queries plus correction/restart. This tests routing, not actual open-ended language quality.
Initial correction run 47973364620 job 147164677316 FAILED 1 of 426 collected (1 skip): Spanish color conflict answered in English. 36c9d909f02860b47f15be53e388ff4c6d2350bc explicitly honors recognized route language, adds focused live evaluator for novel real-model questions, correction, conflict, restart, guest isolation and follow-ups. Additional source inspection identified the novel on/sobre location wording outside the in/en grammar; 8ee4fce191ac8b83e6485c2ddcabb39a37d80ba3 extends explicit location grammar and tests it, triggers focused validation. No weakening of assertions or old grades. No schema, updater, animation, models, defaults or physical tuning changes.
Limitations: bounded color/name/relationship grammar is not arbitrary pronoun resolution, historical persistence or universal memory understanding. Unrecognized/ambiguous wording may still require the neural model; general answers can still be wrong. No guarantee of fixed forced recall until actual focused live responses examined.

## CI status and recovery
Original ac2cba6 exact head: cognitive 47970613189 / 47970619091 SUCCESS (421/422, platform skip on Linux, seven new, browser11/11 and deterministic33/33 previously verified). 47970613034 Windows147155451087, Linux147155451508 SUCCESS; optional managed runtime147155453457 skipped. 47970612884 stress147155450221, Lean147155450597, Compact147155450725 SUCCESS. 47970612897 all seven jobs SUCCESS: 147155450677/910/928/929/147155451065/115/117. 47970612931 all four provenance jobs SUCCESS 147155450713/147155451156/159/199. 47970612997 baseline147155451236 SUCCESS. Paired 47970613042 both success, actual semantic failure recorded above. Job statuses verified, no repeated retrieval of already-completed full regression logs.
Final corrective exact head 8ee4fce191ac8b83e6485c2ddcabb39a37d80ba3: latest run list showed queued 47973668755 and 47973660133 cognitive; 47973660039 provenance; 47973660104 desktop; 47973660078 language; 47973660072 memory; 47973660054 handheld; [47973660095 focused live](https://github.com/BitsTested/Mia/actions/runs/47973660095). No final-head completed measurements available at handoff. Prior 36c9d90 run 47973569033 and other regression jobs were queued at prior checks; do not substitute prior-head results for final code. No manual re-run of completed 56-row evaluation. Actual blocker is terminal correction CI/focused evidence; review exact job results and raw output before acceptance. Preserve all prior failed tests including speech 5/7 +0/4 and physical latency, 1C.1 semantic issues; no physical readiness claim. Keep pinned Qwen and Whisper, CPU fallback, scoped/Lean experimental, private data, approved artwork and immutable baseline. Stop at independent manager review; no 1E or future productivity modules. Word history and CRC checked; visual rendering unavailable through connector-only edit.
