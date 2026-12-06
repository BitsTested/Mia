# 4A — Grounded memory and subject resolution

**Engineering submission; independent review required, live acceptance not established.** Director authorized 4A before physical 3G. Authoritative integration branch remains `mia/0.8.5-updater-reliability`; isolated review branch `mia/4-cognitive-accuracy`. Recovered both at `efd829d59c01cb96c3b58b2e982dad6e70339652`; no previous uncommitted code available from GitHub. 3F/3F.1 already approved and integrated through PR #17; no repeat work.

## Integrated baseline
Integrated cognitive 47609704661 passed 350/351 twice (one platform skip) and 11 browser checks; desktop 47609686454 both OSes, Windows migration 47609686491, offline memory stress 47609686422, both OS proxies 47609686442 passed. All five live inference configurations failed unchanged quality checks, prior live ASR failed, earlier actual synthesis passed. No physical or stable 0.8.5 update verified.

Existing model `qwen3:4b-instruct-2507-q4_K_M`, digest `0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0`. Original [3F memory 47581647705](https://github.com/BitsTested/Mia/actions/runs/47581647705) compact 15/16, lean 9/16. Completed [integrated memory 47609686422](https://github.com/BitsTested/Mia/actions/runs/47609686422) compact 15/16, lean 11/16; both failed. Integrated compact failure operator_beverage_after_restart: correct saved value plus contradictory denial. Integrated lean failures cross_language_memory and memory_correction (operator/MIA confusion), operator_beverage_after_restart and natural_memory_correction (contradictory denial), session_setup (literal acknowledgment followed by unwanted text). Each failed preference case had one relevant record. Earlier lean omitted creator names in both origin paraphrases despite retrieved records. Integrated lean origin paraphrases passed; variability does not establish a fix. Literal acknowledgment belongs to queued 4B.

| Baseline | Grade | Neural samples | First call wall s | Subsequent median wall s (12) | Median prompt ms (13) | Median decode ms (13) | Median gate ms (13) | Median load ms (13) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 3F compact | 15/16 | 13 | 95.737 | 56.198 | 50081.579 | 3882.733 | 0.002 | 116.236 |
| 3F lean | 9/16 | 13 | 61.351 | 41.173 | 35511.685 | 4166.875 | 0.002 | 97.024 |
| Integrated compact | 15/16 | 13 | 111.933 | 68.826 | 59537.216 | 7723.272 | 0.001 | 80.651 |
| Integrated lean | 11/16 | 13 | 77.050 | 53.891 | 44062.600 | 7100.578 | 0.002 | 133.742 |
| First 4A lean | 11/16 | 13 | 18.452 | 30.476 | 19240.546 | 2237.521 | 0.002 | not summarized |

First call load ms respectively 1526.065, 1581.907, 1405.573, 1832.418, 1481.377. First call is not a controlled cold start; subsequent calls can reload. Hosted adapter timings, not physical UI/audio measurements. 13 neural + 3 direct origin cases per run. No cross-run hardware speedup claim.

## Implementation and first-round evidence
- `5fc0a0d26492f24ad0d231fdd1eabbd08f7bf0f1`: whole-query subject/relation grounding for structured favorites and creator paraphrases; current metadata independent of lexical rank; provenance, missing/conflict/ambiguous status, canonical history and named testimony. Existing deterministic preference answers retained; ambiguous negative statement not affirmed, shared owner first-person records not mapped to another profile.
- `81fbb83155f07c88290924c378b24167fa92c4b6`: mixed subjects, explicit JSON requests, session-only evidence when no saved preference exists; bounded 2000-byte supplemental evidence and fallback. Added digest check and per-case route/call count/wall telemetry; original 16 prompts, predicates and generated_unverified requirement unchanged.
- First-code [lean run 47610898404](https://github.com/BitsTested/Mia/actions/runs/47610898404), job 145960119993: 11/16 failed. 13 neural calls each invoked model once, 3 direct origin calls zero neural. Corrected Spanish color passed; initial color wrong subject ("Mi color favorito es azul"); English restart and correction wrong subject; Spanish creator omitted names; session_setup unwanted text. All scoped cases wall s: cross_language 18.452 fail, correction 5.051 pass, English origin 30.459 pass, Spanish origin 30.492 fail, restart 16.431 fail, MIA beverage 16.492 pass, natural correction 16.421 fail, deletion 3.848 pass. General cases session_setup 65.773 fail, older_recall 48.715 pass, calculation followup 56.089 pass, labeled operator/MIA 75.030 pass, labeled third-party 51.083 pass. First narrow request 1568 bytes, 267 prompt tokens; speed did not establish accuracy.
- Final follow-up `cff04c8c022af114c216149a00f9df248410e993`: ask actual model for single known saved value without pronoun paraphrase, generic across languages/subjects/values; named-first creator evidence separates named testimony from canonical history. No scripted answer, hidden retry or post-hoc rewrite. Missing/conflict/session handling remains. Same model, schema, art, updater and performance defaults. Eight focused synthetic tests, including novel English/Spanish and named facts, restart/correction/deletion, conflict/negative/missing, profile isolation, mixed questions, JSON, session vs permanent, context bound and actual adapter payload. Scope is supported structured preferences and creator queries, not arbitrary facts; creator evidence bounded to five metadata rows, oversized evidence falls back. Model output remains unverified; no claims of universal accuracy. Context_bytes is assembled context; grounded_user_bytes and request_bytes describe actual focused wire size.
- First cognitive 47610898458 354/355 passed; second 47611134678 357/358; final 47611705994 358/359, one existing platform skip each, 11 browser checks; all eight new focused tests passed. No grading weakened.

## Exact-code CI snapshot
- [47611705994](https://github.com/BitsTested/Mia/actions/runs/47611705994): cognitive-tests = success.
- [47611705979](https://github.com/BitsTested/Mia/actions/runs/47611705979): Live recall — compact = in_progress; Live recall — lean = in_progress; stress = success.
- [47611706003](https://github.com/BitsTested/Mia/actions/runs/47611706003): windows = in_progress; desktop = success; managed-runtime = skipped.
- [47611706064](https://github.com/BitsTested/Mia/actions/runs/47611706064): Steam Deck OS proxy / Python 3.12 = success; Four-core CPU proxy — compact-context = in_progress; Four-core CPU proxy — lean-legacy = in_progress; Four-core CPU proxy — lean-native = in_progress; Four-core CPU proxy — compact-baseline = in_progress; Four-core CPU proxy — full-baseline = in_progress; Ally Z2 A OS proxy / Python 3.12 = in_progress.
- [47611134678](https://github.com/BitsTested/Mia/actions/runs/47611134678): cognitive-tests = success.
- [47611134786](https://github.com/BitsTested/Mia/actions/runs/47611134786): stress = success; Live recall — compact = in_progress; Live recall — lean = failure.
- [47611134773](https://github.com/BitsTested/Mia/actions/runs/47611134773): desktop = success; windows = success; managed-runtime = skipped.
- [47611134695](https://github.com/BitsTested/Mia/actions/runs/47611134695): Steam Deck OS proxy / Python 3.12 = success; Four-core CPU proxy — lean-native = failure; Ally Z2 A OS proxy / Python 3.12 = success; Four-core CPU proxy — compact-context = failure; Four-core CPU proxy — lean-legacy = failure; Four-core CPU proxy — full-baseline = in_progress; Four-core CPU proxy — compact-baseline = failure.
- [47611134667](https://github.com/BitsTested/Mia/actions/runs/47611134667): baseline = in_progress.
- [47611134674](https://github.com/BitsTested/Mia/actions/runs/47611134674): speech = failure.
- [47610898404](https://github.com/BitsTested/Mia/actions/runs/47610898404): Live recall — lean = failure; stress = success; Live recall — compact = failure.

Final actual compact and lean recall triggered. Pending/failed results remain blockers; no final candidate live improvement asserted until actual results. 4B/4C queued only, no physical 3G, no release. Local GitHub checkout/raw Word access unavailable, hosted CI used. Historical Word document appended with prior XML preserved; local visual render unverified.

## 4A completed live evidence — independent review pending
Final code `cff04c8c022af114c216149a00f9df248410e993`, review [PR #18](https://github.com/BitsTested/Mia/pull/18). [Actual live recall 47611705979](https://github.com/BitsTested/Mia/actions/runs/47611705979): Compact **16/16 PASS**, Lean **15/16 FAIL** (literal session acknowledgment only; all eight exact-grounded cases and three direct origin cases passed in both modes). Integrated baseline Compact 15/16, Lean 11/16; initial 4A 12/16, 11/16; second 14/16, 11/16. Lean remains experimental; no default change. [Final cognitive](https://github.com/BitsTested/Mia/actions/runs/47611705994) 358/359 twice, one existing platform skip, 11 browser, eight new focused regressions; [desktop](https://github.com/BitsTested/Mia/actions/runs/47611706003) Windows/Linux passed, managed-runtime optional skip; offline memory stress passed; both OS proxies passed [47611706064](https://github.com/BitsTested/Mia/actions/runs/47611706064). Live CPU quality failures remain and recognition failed 47611134674. Actual hardware and real stable update not tested. Remaining qualitative defects: creator speculation, awkward/contradictory calculation follow-up and Lean instruction compliance. No general reliability or physical speedup claim. Independent 4A review required; no 4B/4C, 3G or release authorization.

### Completed live run details (supersede running snapshots, preserve history)
All actual runs used existing Qwen3 4B model/digest, original evaluator predicates, 13 neural calls and three direct origin cases per mode in final run. No generated answer replaced by a scripted benchmark response. Final results: [Compact job 145962639154](https://github.com/BitsTested/Mia/actions/runs/47611705979/job/145962639154), [Lean job 145962639332](https://github.com/BitsTested/Mia/actions/runs/47611705979/job/145962639332).

| Run | Compact score | Lean score | Compact subsequent median adapter wall s | Lean subsequent median adapter wall s |
|---|---:|---:|---:|---:|
| 3F baseline 47581647705 | 15/16 | 9/16 | 56.198 | 41.173 |
| Integrated 47609686422 | 15/16 | 11/16 | 68.826 | 53.891 |
| First 4A 47610898404 | 12/16 | 11/16 | 30.764 | 30.476 |
| Second 4A 47611134786 | 14/16 | 11/16 | 29.991 | 38.222 |
| Final 47611705979 | 16/16 | 15/16 | 22.466 | 26.867 |

First implementation compact failed cross-language, Spanish creator, restart and natural correction; Lean additionally failed session setup. Second compact failed restart and natural correction; Lean failed cross-language, session setup, English creator, restart and natural correction. Final only Lean session_setup failed (requested literal acknowledgment, extra unrelated identity text). Final adapter first call wall Compact 5.542s / Lean 6.955s, first load 1385.611 / 1528.043ms; subsequent median across 12 neural calls. Median prompt eval 7623.866 / 10381.924ms; decode 437.610 / 1173.069ms; gate 0.001 / 0.001ms; load 69.806 / 86.288ms. Host-run variation and mixed workload limit comparison; not controlled physical benchmarks.

| Final case | Compact pass / turn s | Lean pass / turn s | Route |
|---|---|---|---|
| cross_language_memory | PASS 5.620 | PASS 7.516 | exact |
| memory_correction | PASS 1.303 | PASS 1.960 | exact |
| session_setup | PASS 61.223 | FAIL 56.133 | general |
| older_recall | PASS 36.042 | PASS 41.785 | general |
| verified_result_followup | PASS 38.670 | PASS 44.455 | general |
| neural_origin_paraphrase | PASS 24.328 | PASS 29.152 | exact |
| neural_origin_spanish | PASS 20.609 | PASS 24.597 | exact |
| direct_origin (three variants) | PASS .003/.002/.002 | PASS .003/.002/.002 | deterministic |
| operator_beverage_after_restart | PASS 4.118 | PASS 5.418 | exact |
| mia_beverage_after_new_chat | PASS 1.508 | PASS 1.967 | exact |
| labeled_operator_and_mia | PASS 70.997 | PASS 61.833 | general |
| labeled_third_party | PASS 33.573 | PASS 35.928 | general |
| natural_memory_correction | PASS 4.093 | PASS 7.828 | exact |
| deleted_memory_not_recalled | PASS 6.104 | PASS 7.899 | exact |

All eight exact-grounded cases passed both modes; five simple saved-value cases in Compact had 99–105 prompt tokens. General and creator turns still expensive. Passing graded names does not eliminate speculation: both English creator outputs unjustifiably suggest saved names might be illustrative placeholders; Lean calculation follow-up contradicts itself before correcting; Compact calculation follow-up inaccurately describes source. These are remaining qualitative concerns, not new passed gates. Keep original grader; independent review to disposition scope and residual defects. No permission to start 4B, 4C, 3G or publish.


## 4A.1 — Final memory grounding corrections (engineering checkpoint)
4A conditionally approved by independent management [PR #18 comment 7452625141](https://github.com/BitsTested/Mia/pull/18#issuecomment-7452625141). 4A.1 implemented on isolated branch `mia/4-cognitive-accuracy`, code `700ee95a034fd2a30e4822fab50407d1e1c4de49`, pending independent review. Creator output now requests exactly four evidence-attributed lines (private testimony, shared testimony, canonical history, verification); report distinct accounts without assuming contradiction or inferring authenticity. Missing evidence is explicit; speaker attribution remains neutral. Narrow terminal literal-acknowledgment instructions use a focused neural prompt without old persona/retrieved facts; original full statement remains in the current session, no persistent write. No hidden retries, response replacement or hardcoded benchmark answers. Original live evaluator blob `1ac65b1c34286bc6bb1e2dfdbeb4ec9d7f939164` is identical. Additional live qualitative suite independently scores seven new cases, rejecting extra unsupported creator assertions or scope changes and requiring one actual neural call plus no persistent write.

Final code [cognitive 47619332750](https://github.com/BitsTested/Mia/actions/runs/47619332750) 363/364 passed twice, one existing platform-specific skip, 11 browser checks, five new focused regressions. Windows offline memory stress, Linux desktop and both OS proxies passed. Actual original Compact/Lean recall and additional qualitative checks [47619332675](https://github.com/BitsTested/Mia/actions/runs/47619332675) pending at checkpoint; inspect completed logs before acceptance. All five prior live CPU profiles 47611706064 failed; ASR remains failed. No change to underlying pinned model, artwork, database schema, updater, hardware or performance defaults. Lean remains experimental. See [4A.1 evidence](4A1_FINAL_GROUNDING.md). No 4B/4C, physical 3G, merge or publication authorized.


## 4A.1 — first live round and corrective follow-up (2026-12-06)
Initial code `700ee95a034fd2a30e4822fab50407d1e1c4de49` actual [live 47619332675](https://github.com/BitsTested/Mia/actions/runs/47619332675): original Compact **16/16**, Lean **16/16**, exact OK in both, 13 neural calls per mode plus 3 deterministic origin cases. Additional qualitative **3/7 each**, failed the independent strict label requirement in four English creator cases. Actual values, private/shared attribution, history and uncertainty were correct, with no speculative dismissal or leaked private name; outputs used internal snake_case labels. Spanish distinct-profile and both novel literal acknowledgments passed. Keep the grader unchanged. Follow-up code `f46f8620a2e4e281fab4f90fe2179e3bec181a9d` maps evidence JSON keys directly to readable localized labels; asks actual model to copy label and value, not rewrite responses. Added sixth focused test. [Final cognitive 47620175130](https://github.com/BitsTested/Mia/actions/runs/47620175130) 364/365 twice, one existing platform-specific skip, 11 browser, six new focused tests. Final actual [memory/quality 47620175152](https://github.com/BitsTested/Mia/actions/runs/47620175152), [desktop 47620175115](https://github.com/BitsTested/Mia/actions/runs/47620175115), [handheld 47620175135](https://github.com/BitsTested/Mia/actions/runs/47620175135) are separate exact-code reruns. No final live acceptance claim until completed. Lean remains experimental; no model/art/schema/default/hardware change. 4B/4C, physical 3G, merge and release remain blocked. [Full evidence](4A1_FINAL_GROUNDING.md).
