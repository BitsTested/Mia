# MIA 0.9.2 | Compact bilingual continuity validation

Implementation `755ec70682facfe4b6ba1f53205c72d7e5f5ec33`. Prior integration build `8a6887a7ece09bc1a1fb0454c2f44d0418b16534`. Both arms activate the available Compact everyday replies option. The comparison is against the previous version of that option. The standard startup configuration was preserved.

## Examination

Four new ordinary conversations, two English and two Spanish. Openings and follow-ups are submitted to the real desktop-session response path. The two explanatory conversations add a third turn. Each arm uses an isolated synthetic profile and a fresh chat per conversation. Full reply time is measured from submission to the returned, committed typed answer. It excludes spoken playback. Both arms use the same warmed Ollama 0.15.6 listener, pinned Qwen3 4B instruct Q4_K_M, 8192 context and two CPU threads with GPU layers set to zero. The hosted CPU quota is two cores and no Radeon device was available. [Fixed questions](../../qa/playtest_continuity/questions.json)

An answer passes review if it directly addresses the current question, supports its main causal or practical claim, and supplies missing conditions where the conclusion depends on them. A partial answer provides useful content with a material omission or unsupported inference. Repetition is reviewed by whether an answer unnecessarily restates its own conclusion or the earlier turn. These are human-readable judgments on the actual texts.

## Automated checks

The exact cognitive workflow passed 565 Python tests with one historical skip, all 11 browser checks and the deterministic cognitive refresh battery. The focused tests verify native conversation roles, chronological ordering on a third turn, and preservation of fallback when private or unexpected evidence, longer history or an operator statement is present. [Exact cognitive workflow](https://github.com/BitsTested/Mia/actions/runs/49215317152) · [CI receipt](evidence/092-1ec/public-continuity/cognitive-ci-receipt.json)

Native Linux desktop smoke passed at the exact source, including typed and reviewed speech interactions, retention of the draft during playback, cancellation, and 125% and 150% layouts. The desktop test uses synthetic voice and model fixtures. The live timed examination above exercises the real model. [Native Linux receipt](evidence/092-1ec/public-continuity/native-linux-receipt.json)

## Full reply times

| Conversation | Turn | Previous | Current | Prior route | Current route |
| --- | ---: | ---: | ---: | --- | --- |
| EN cooking | 1 | 18.786 s | 13.390 s | Short opening | Short opening |
| EN cooking | 2 | 27.652 s | 9.504 s | Short follow-up | Short follow-up |
| EN cooking | 3 | 173.846 s | 13.003 s | Full context | Short follow-up |
| ES transpiration | 1 | 20.192 s | 14.609 s | Short opening | Short opening |
| ES transpiration | 2 | 26.668 s | 21.007 s | Short follow-up | Short follow-up |
| ES transpiration | 3 | 176.747 s | 16.989 s | Full context | Short follow-up |
| EN packed lunch | 1 | 14.778 s | 10.343 s | Short opening | Short opening |
| EN packed lunch | 2 | 29.368 s | 13.334 s | Short follow-up | Short follow-up |
| ES brighter room | 1 | 12.695 s | 14.435 s | Short opening | Short opening |
| ES brighter room | 2 | 25.341 s | 11.910 s | Short follow-up | Short follow-up |

The previous mode finished 8 of 10 turns under 60 seconds, with a 26.005 s median and 176.747 s worst case. The revised mode finished 10 of 10 under 60 seconds, with a 13.362 s median and a 21.007 s worst case. Every recorded turn made one actual model call and finished normally. The engine reported the pinned model resident on CPU for all turns, with approximately 4.11 GB allocated and zero GPU bytes. In the two later follow-ups, the request moved from the full prompt to the short route. Measured prompt evaluation counts changed from 1,968 to 291 and 2,029 to 450 respectively. One Spanish opening took 1.740 s longer. [Prior raw timings](evidence/092-1ec/public-continuity/prior.json) · [Current raw timings](evidence/092-1ec/public-continuity/candidate.json)

The answers contain 750 words in total, down from 820 on the same prompts. Six of the ten became shorter. The packed-lunch follow-up dropped from 141 to 85 words. This is a measure of concision. Several replies still repeat a premise or their conclusion. The Spanish temperature-and-wind follow-up grew from 85 to 117 words. [All verbatim answers](evidence/092-1ec/public-continuity/full-replies.md)

## Answer review

| Conversation and turn | Prior | Current | What the answers support |
| --- | --- | --- | --- |
| Cooking 1 | Pass | Pass | Correct basic explanation of why smaller pieces cook faster. |
| Cooking 2 | Partial | Partial | Both predict slower cooking without a stated cooking method. The current answer is shorter but repeats the unsupported airflow explanation. |
| Cooking 3 | Fail | Partial | The prior answer still invokes airflow in the clarified boiling case. The current answer starts from comparable boiling conditions, then gives conflicting conclusions about remaining crowding effects. |
| Transpiration 1 | Pass | Pass | Both explain the evaporation of water from leaves. |
| Transpiration 2 | Partial | Partial | The prior states an unconditional direction before conceding competing effects. The current uses conditional language but mixes up temperature difference and vapor-pressure gradient and repeats the conclusion. |
| Transpiration 3 | Fail | Pass | The prior discusses conscious versus automatic regulation and misses the effect. The current directly explains that closing stomata reduces water loss, with some recap. |
| Packed lunch 1 | Partial | Partial | Both give practical moisture-management suggestions. The current sealing advice does not address all moisture already inside. |
| Packed lunch 2 | Partial | Partial | The current gives a shorter workable separator, but neither answer specifies appropriate temperature control for perishable contents. Claims about sealing are too broad. |
| Brighter room 1 | Pass | Pass | Both offer usable ways to make use of available light. The current answer is longer. |
| Brighter room 2 | Partial | Pass | The prior suggests lamps despite the constraint. The current uses curtains and reflectors and qualifies the effect by available daylight. |

The new option is experimental. This examination verifies faster warmed typed replies on a hosted two-core CPU quota for these conversations. It leaves reliability across longer sessions, full-context and spoken turns, and all physical Ally timings unproven. The remaining semantic work is to give a consistent conditional conclusion when variables compete and avoid repeating the answer in closing.
