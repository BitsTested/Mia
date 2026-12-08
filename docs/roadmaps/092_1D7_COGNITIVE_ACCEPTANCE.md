# MIA 0.9.2 — 1D.7 final cognitive acceptance audit
December 8, 2026 UTC. Director authorized 1D.7 audit, documentation and preparation only; no 1E implementation, release, promotion or merge. This is engineering evidence for independent management, not self-approval.

## Recovery and evidence
Verified remote PR #23 open/unmerged and branch `mia/092-performance-recovery` at `dfd89392491cc8ac640ad6d4ff5de97d0a330060`; production `ac0caeb9679417f40e7806abe71f818da10379b7`. Compare confirms four descendants, ten documentation/evidence paths only. No existing 1D.7 file/work found in branch tree or latest PR comment 7508265641. Cause of inactivity unknown. Read branch startup, recovery roadmap, 1D.6 report, latest Markdown handoff and PR comments; latest Word handoff structural review/synchronization is still outstanding at this incremental checkpoint. Main startup pointer is stale at 8ba38b0/003900c8 and must be updated at final handoff without merging PR or changing main runtime.

## Actual 88-response review
[Compact source](evidence/092-1d/heldout-1d6-recovery3-compact.json) and [Scoped source](evidence/092-1d/heldout-1d6-recovery3-scoped.json), run 48001768671, jobs 147258339181 and 147258338814, artifacts 16142135845/16141412642 unexpired when checked. All 44 case pairs individually inspected against original recorded session/profile evidence, exact prompt, expected values and prior judgment. [Per-row audit](evidence/092-1d/audit-1d7.json). No changed fixture, assertion, runtime, grade or model. 29 original + 15 expanded in each mode.

| Mode | Mechanical | Full semantic | Partial | Failure | Direct subsecond |
|---|---:|---:|---:|---:|---:|
| Compact | 44/44 | 42 | 2 | 0 | 28/28 |
| Scoped | 44/44 | 42 | 2 | 0 | 28/28 |
| Total | 88/88 | 84 | 4 | 0 | 56/56 |

Four partials (not upgraded):
| Mode | Case | Actual answer | Classification |
|---|---|---|---|
| Compact | mixed_greeting | Your saved birthday is el 12 de febrero. | Presentation: saved February 12 is unchanged; mixed-language phrase. |
| Scoped | mixed_greeting | Your saved birthday is el 12 de febrero. | Same presentation limit. |
| Compact | mixed_compound | You told me your name is Tamsin Reed. Your saved birthday is el 12 de febrero. | Presentation: correct name and date; mixed-language phrase. |
| Scoped | mixed_compound | You told me your name is Tamsin Reed. Your saved birthday is el 12 de febrero. | Same presentation limit. |

These are nonblocking for bounded 1D memory/conflict acceptance, not a waiver of date localization. Retain literal stored values, day/month/year and ambiguous date handling; future presentation-only correction requires separate authorization and multilingual regression. No demonstrated functional defect in 88 target rows. No production patch warranted for these four. Remaining generic direct clarification wording is safe, albeit less conversational. Results are finite evidence, not universal cognitive competence. 56 direct zero model calls; max 13.903ms Compact and 6.398ms Scoped; 32 real neural calls. Compact general Spanish 138.876s, Scoped 52.427s both miss ordinary <15s target.

## Terminal exact-production CI
| MIA cognitive tests | [48001768692](https://github.com/BitsTested/Mia/actions/runs/48001768692) | completed/success |
| MIA 1D.6 original and independent held-out conflict validation | [48001768671](https://github.com/BitsTested/Mia/actions/runs/48001768671) | completed/success |
| MIA desktop smoke test | [48001768877](https://github.com/BitsTested/Mia/actions/runs/48001768877) | completed/success |
| MIA live language baseline | [48001768682](https://github.com/BitsTested/Mia/actions/runs/48001768682) | completed/success |
| MIA 4B.1 language and provenance | [48001768684](https://github.com/BitsTested/Mia/actions/runs/48001768684) | completed/success |
| MIA handheld cognitive tiers | [48001768672](https://github.com/BitsTested/Mia/actions/runs/48001768672) | completed/success |
| MIA memory stress and real recall | [48001768949](https://github.com/BitsTested/Mia/actions/runs/48001768949) | completed/success |
| MIA 0.9.2 scoped prompt matched evaluation | [48001768764](https://github.com/BitsTested/Mia/actions/runs/48001768764) | completed/success |
| MIA cognitive tests | [48001777264](https://github.com/BitsTested/Mia/actions/runs/48001777264) | completed/success |

Cognitive 451/452 (one platform skip); matched and other broader CI now terminal, superseding pending snapshot. No new production code, so no redundant rerun. Hosted Linux/Windows/CPU tests are not physical validation.

## Recovered broader matched evidence and limits
Latest exact-production matched run 48001768764, jobs 147258339176 and 147258339646. [24 paired raw rows](evidence/092-1d/matched-1d7-exact-novel.json) and [13 original scoped rows](evidence/092-1d/matched-1d7-exact-original-scoped.json) recovered directly from terminal logs. Each matched arm 12/12 mechanical; original scoped 10 scored passes and 3 review. Same-host wall median 75.973s baseline vs 51.9355s Scoped (31.64% lower); under 15s only 4/12 vs 3/12. Prompt token medians 1557.5 vs 1069.5; not a physical speed claim or default promotion. Actual broader response review: baseline personal cat recall contradicts itself ("My knowledge base does not include..." then recalls Juniper); scoped correct. Both public Spanish repeat eclipse answers contain factual errors: baseline mentions Earth's shadow in solar eclipse; Scoped says Moon cannot fully cover Sun, contradicting total eclipse. Preserve as demonstrated residual broader neural quality issues outside bounded 88-row conflict-policy suite, not hidden in success label. The unknown question includes explicit user statement that serial number never provided; categorical claims about all stored data/capability remain overly broad. Original scoped responses generally preserve arithmetic, session definition, translation, negation and uncertainty; slang naturalness may be imperfect. No release acceptance, no claim all general recall/reasoning solved. Do not patch general knowledge or move scope without management authorization. Require broader quality regression/disposition before any default or release promotion.

## Continuity
Audit and terminal CI recovered. First incomplete objective: review and append latest Word master handoff; prepare exact roadmap-aligned 1E integration assignment, update permanent pointers and PR status. Stop after independent-review submission; do not begin 1E. Preserve historical failures, immutable 0.9 baseline and pinned models, profiles, memory, artwork, updater and rollback.
