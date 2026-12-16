# MIA 0.9.4 recovery validation

Application source `5bfa476e87ef37b2978d2bffb97d7ec6ffdaadce` on `integration/mia-092-application`. The [physical 0.9.3 failure and exact released baseline](094_RECOVERY_ROADMAP.md) remain the reference. The hosted engineering listener used Ollama 0.15.6, the original pinned Qwen, AMD EPYC 9V74, a two-CPU cgroup quota and no hardware GPU device. Its runtime selected `libggml-cpu-icelake.so`, with zero GPU allocation. These conditions differ from the Ally.

## Prompt composition and hosted neural replies

The exact 0.9.3 source sent 1,744 tokens for the first greeting in the matched hosted test. Its 169.172-second reply included 160.926 s of prompt evaluation, 8.040 s of decoding and 0.106 s of model load on the already preloaded listener. Independent tokenization of the captured synthetic request gave the following component counts. The physical successful microphone check reported 1,858 tokens in a different profile, device and history configuration.

| 0.9.3 greeting component | Tokens |
| --- | ---: |
| System instructions | 912 |
| Environmental and self-model data | 650 |
| Identity and profile | 54 |
| Personality reference | 50 |
| Retrieval values and containers | 19 |
| History containers | 13 |
| Current input | 12 |
| Chat template and remaining formatting | 34 |
| Total | 1,744 |

The captured prior Lean, Scoped and reusable-prefix greetings were 1,221, 1,251 and 1,299 tokens. The experimental Standalone mode kept the original greeting request and only reduced an eligible public question. The new route admits narrowly bounded social exchanges, message-delivery checks, independent questions and public follow-ups with a complete retained window. The original path still carries available private evidence, standing rules and dependent context. Prefix reuse is reported separately from observed runner cache slots. [Prior prompt audit](evidence/094/prompt-audit-093.json) · [Recovery prompt audit](evidence/094/prompt-audit-094.json)

The first candidate exposed an invented coffee and walking plan in the greeting, an incorrect live-hearing claim, two truncated replies, an additional rejected hard case and a follow-up timeout. The response guard first prevented the incorrect hearing reply from being delivered. The next version grounds delivery checks in the actual typed or reviewed input channel. The first corrected pair returned an English greeting in **25.793 s** and “I received your message. Thanks for checking in.” in **6.187 s**. The 0.9.3 comparison took **169.172 s** and **94.819 s**. [Actual prior answers](evidence/094/typed-093.json) · [First candidate answers and failures](evidence/094/typed-094-interim-84a9e70.json)

The second iteration answered the two-step pump calculation with 30 L and updated to 26 L after an explicit rate correction. It completed both Spanish bathroom-condensation turns that the first candidate rejected or timed out on. It still assumed incoming air was drier, and the comparative sealed-vessel answer overclaimed the pressure ordering. Ordinary advice also invented a wake-up time and a different person's needs in the follow-up. The recovery code supplies bounded phase-change and boundary-condition evidence to eligible explanations and explicitly carries the earlier goal into a situational follow-up. [Second iteration answers](evidence/094/typed-094-interim-2ec98f9.json)

| Matched hosted typed turn | 0.9.3 | Targeted recovery `f995958` | Recovery evaluation |
| --- | ---: | ---: | --- |
| English greeting | 169.172 s | 25.793 s | English, no invented routine in this reply |
| English message receipt | 94.819 s | 6.187 s | Acknowledges receipt without claiming to hear |
| English evaporation | 118.257 s | 47.500 s | Correct boundary-layer mechanism, repetitive ending |
| English follow-up on humid air | 108.980 s | 31.473 s | Explains reduced evaporation, overstates the role of airflow near saturation |
| Spanish mirror condensation | 137.163 s | 27.131 s | Correct dew-point explanation |
| Spanish ventilation follow-up | 130.950 s | 25.158 s | Acknowledges conditions matter, still assumes colder and drier incoming air |
| Code-switched planning | 101.031 s | 21.041 s | Direct but invents a benefit from changing the alarm |
| Spanish planning follow-up | 125.095 s | 51.063 s | Keeps the alarm topic, the recommended timing is incoherent |

The eight matched neural turns had a median of **121.676 s** on 0.9.3 and **26.462 s** after recovery. P95 and maximum were **169.172 s** and **51.063 s**, respectively, using nearest-rank P95. All eight generated complete replies. Semantic failures remain in the table. The separate 11-turn baseline had a 130.950 s median and 215.354 s maximum. Its deterministic no-history row was excluded from both summaries. [Full targeted replies, runner metrics and timings](evidence/094/typed-094-targeted.json)

The native follow-on test exposed a transition from a greeting to a new public question that fell back to the long prompt and timed out at 180.093 s. The application source now preserves a complete bounded history and selects the smaller route after opening check-ins. Evidence-dependent and incomplete history still retain their existing fallback. [Native transition before correction](evidence/094/native-latency-before-continuity.json)

## Speech and cache experiment

The same Spanish audio was decoded by the pinned Whisper Base CPU model. The comparison replayed the identical confirmed question and controlled two uncertainty flags to force an otherwise optional repair in the 0.9.3 policy. The favorable timing came from preserving the conversational prefix and avoiding a second call. This experiment directly observed the hypothesized cache displacement on the hosted listener. It does not establish causation for either individual 0.9.3 physical timeout.

| Arm | Complete text | ASR | Repair | Cache retained / remaining for reply | WAV and visemes ready |
| --- | ---: | ---: | ---: | ---: | ---: |
| Typed | 17.412 s | — | — | 227 / 1 | 19.992 s |
| Reviewed audio, review only | 19.240 s | 1.409 s | 0 s | 227 / 1 | 21.757 s |
| Reviewed audio, selective | 20.139 s | 1.350 s | 0 s | 227 / 1 | 22.565 s |
| Reviewed audio, 0.9.3 repair policy | 69.753 s | 1.584 s | 21.435 s | 4 / 224 | 72.384 s |

The actual answer was identical in all four arms. It named the correct evaporation mechanism but assumed that outdoor air was hotter and drier. The sample qualifies the pipeline comparison as a timing and cache result and leaves the factual answer unaccepted. Claude's Spanish sample uses the existing voice and regional layer. Actual acoustic playback and Venezuelan accent acceptance require listening evidence. Dora's configuration is preserved. [Full audio-pipeline data](evidence/094/speech-cache-hosted.json) · [Playable synthetic Claude sample](evidence/094/claude-spanish-hosted.mp3)

## Walking

The published 0.9.3 app shipped the approved atlas behind a preview toggle. The 0.9.4 default verifies and uses those exact assets, including the existing avatar dimensions, and retains the legacy toggle. The approved four cycles have 20, 20, 20 and 18 phases with the same 1.2 s cadence. The thinking animation starts after 120 ms so instant local replies can remain in the idle pose. Its deadline logic resumes after a stall without skipping poses or issuing a rapid burst.

The hosted Tk examination observed two complete native cycles per direction for both atlas selections under idle, transcription, inference and speech phase markers. It observed every phase and wrap. Approved walking recorded 624 intervals, with six over the expected hold by more than 20 ms. The maximum hold was 99.654 ms. Per-condition P95 ran from 64.426 to 89.598 ms, reflecting each direction's approved per-pose timing. The legacy maximum was 139.762 ms over 320 intervals. These are real Tk timings with synthetic phase markers and hosted system load. Physical fluidity and sustained device playback remain open. [Full timing evidence](evidence/094/walking-timing-hosted.json) · [Front](evidence/094/approved-down.png) · [Left](evidence/094/approved-left.png) · [Right](evidence/094/approved-right.png) · [Rear](evidence/094/approved-up.png)

## Recovery, data, installation and regressions

- The initial prompt increment ran 580 local tests with one historical skip. The final local full suite ran 590 tests with 589 passing and one historical skip. Browser cognitive core passed 11/11. The native Linux window passed walking, all five exercise loops, keyboard and simulated display transitions, coordinated speech, update confirmation, restore, and 125% and 150% layout.
- The original Windows cancellation transport failed to release a socket blocked before headers. The replacement uses cancellable polling under an absolute deadline. The following Windows Python examination passed 587/587, including socket cancellation and a clean subsequent request. Its separate timed synthetic native setup hung in infrastructure initialization. The dedicated desktop workflow passed on Linux and Windows. [Windows cancellation and fixture failure](https://github.com/BitsTested/Mia/actions/runs/49690509395) · [Native desktop workflow](https://github.com/BitsTested/Mia/actions/runs/49690509454)
- Restarted local profiles retained full names and the complete saved birthday. Unfamiliar earlier-today recall and explicit US holiday-date queries now resolve without inference. The date lookup distinguishes July 4 from the July 3 observed closure in 2026 and handles New Year across year boundaries. Original birthday spelling is retained, including English month names within a Spanish reply when that is how it was saved. [0.9.3 probe](evidence/094/identity-093.json) · [0.9.4 probe](evidence/094/identity-094.json)
- The stock 0.9.3 application completed Check updates, verified and prepared a controlled package, reopened as 0.9.4, preserved two profiles, synthetic memory, preferences, model fixture and sprites, and restored the previous exact source. The corrected builder generated the versioned bridge and preflight executed real imports with bytecode suppressed. The controlled Windows examination on source `62ef858` passed Python 587/587, native desktop, the exact 0.9.3 update and rollback. The final application-source fixture passed on Linux. The fixtures supplied release metadata and dependency substitutes where appropriate. [Windows examination and artifact](https://github.com/BitsTested/Mia/actions/runs/49691248029) · [Final Linux delivery evidence](evidence/094/controlled-upgrade-linux.json) · [Package receipt](evidence/094/package-receipt.json)
- The legacy migration workflow attempted to fetch the full research branch archive and refused its existing size limit. The authoritative application-only projection stays below that limit. The synthetic live ASR workflow reproduced failures on short or noisy Spanish and exploratory code-switched speech. The broader speech accuracy and authentic accent gates remain open. [Legacy archive workflow](https://github.com/BitsTested/Mia/actions/runs/49688491833) · [Synthetic ASR workflow](https://github.com/BitsTested/Mia/actions/runs/49689461037)

Physical acceptance must cover the user's actual 15 W timings, actual Radeon placement and shared-memory behavior, first audible response, the approved walking cadence on the Ally, and the shipped update and rollback. Independent management review should read the actual generated replies as well as the mechanical evidence. [Physical protocol](094_PHYSICAL_PROTOCOL.md)
