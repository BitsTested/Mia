# MIA 0.9.4 recovery validation

Application source `33ea4eb2d29c41e8aa0301355ebcd993e02dc0ad` on `integration/mia-092-application`. The [physical 0.9.3 failure and exact released baseline](094_RECOVERY_ROADMAP.md) remain the reference. The hosted engineering listener used Ollama 0.15.6, the original pinned Qwen, AMD EPYC 9V74, a two-CPU cgroup quota and no hardware GPU device. Its runtime selected `libggml-cpu-icelake.so`, with zero GPU allocation. These conditions differ from the Ally.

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

The eight matched neural turns had a median of **121.676 s** on 0.9.3 and **26.462 s** after recovery. P95 and maximum both fell from **169.172 s** to **51.063 s**, using nearest-rank P95. All eight generated complete replies. Semantic failures remain in the table. The separate 11-turn baseline had a 130.950 s median and 215.354 s maximum. Its deterministic no-history row was excluded from both summaries. [Full targeted replies, runner metrics and timings](evidence/094/typed-094-targeted.json)

The held-out Spanish vessel question on `5bfa476` completed in **71.478 s**. The answer correctly models the rigid vessel and explains that the flexible vessel's behavior depends on volume. It avoids the earlier categorical pressure ordering. It adds equal gas amount as a condition that the question did not supply and incompletely discusses external pressure and wall resistance. This is a partial semantic pass and a distinct complex-reasoning observation. [Generated answer and timings](evidence/094/physics-final.json)

The native follow-on test exposed a transition from a greeting to a new public question that fell back to the long prompt and timed out at 180.093 s. The correction in `5bfa476` preserves a complete bounded history and uses the smaller route after an opening check-in. With actual Ollama and native Tk, the cold Spanish greeting displayed first text at 24.438 s and completed at 28.289 s. The warm follow-up evaluated 267 input tokens in 28.444 s, decoded 131 tokens in 23.605 s, and finished text in 52.583 s. It explained the variable force on a leaf and added a misleading comparison suggesting that paper does not bend. Claude prepared PCM and mouth cues in 3.217 s. Coordinated visible text and playback readiness arrived at 55.801 s and 55.800 s. Actual audible output was unobserved. Evidence-dependent or incomplete context still uses the comprehensive route. [Native transition before the correction](evidence/094/native-latency-before-continuity.json) · [Final native conversation and playback-ready timing](evidence/094/native-latency-final.json)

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

## CPU, Vulkan and shared memory

The pinned runtime exposes experimental Vulkan, Flash Attention and KV cache type controls. MIA continues to apply acceleration only through the verified owned runtime and uses exact model, power and RAM gates for trial requests. The comparison adds explicit 4-thread, 8-thread and automatic CPU options, contexts of 2048, 4096 and 8192, and a smaller batch. The old comparison reported a requested wider batch without sending it to Ollama. The recovery sends the actual selected batch and blocks unqualified GPU arms. The normal setting remains the four-thread 8192-context CPU control. [Ollama v0.15.6 runtime configuration](https://github.com/ollama/ollama/blob/v0.15.6/envconfig/config.go) · [Physical procedure and admission conditions](094_PHYSICAL_PROTOCOL.md)

The allocation examination sent the same two synthetic two-token prompts to each profile and decoded one token per request. The cold request began with no resident model. The warm request used the resulting resident model. Runner logs confirmed the thread counts, Flash Attention operation and zero of 37 layers offloaded for every arm.

| Hosted CPU arm | Runner threads | Cold | Warm | Allocated bytes |
| --- | ---: | ---: | ---: | ---: |
| 8192 context, batch 512, Flash Attention | 4 | 14.850 s | 14.171 s | 4,105,380,864 |
| 8192 context, batch 512, Flash Attention | 8 | 19.218 s | 31.612 s | 4,105,380,864 |
| 8192 context, batch 512, Flash Attention, automatic threads | 2 | 2.013 s | 0.544 s | 4,105,380,864 |
| 4096 context, batch 512, Flash Attention | 4 | 8.471 s | 13.240 s | 3,497,206,784 |
| 2048 context, batch 512, Flash Attention | 4 | 8.289 s | 13.680 s | 3,193,119,744 |
| 8192 context, batch 256, Flash Attention | 4 | 9.436 s | 13.706 s | 4,061,864,960 |
| 8192 context, batch 512, Flash Attention disabled | 4 | 38.278 s | 43.716 s | 4,582,482,944 |

Automatic thread selection matched the host's two-CPU quota. The thread and Flash Attention timings characterize these probes on that host. The 4096 and 2048 contexts reduced allocation by 580 MiB and 870 MiB. Their longer conversations and memory-heavy turns still need quality validation before either setting can replace the 8192 control. [Allocation and runner measurements](evidence/094/cpu-allocation.json) · [Flash Attention disabled](evidence/094/cpu-allocation-no-flash.json)

An earlier four-thread test returned the two requested synthetic markers in 57.394 s and 62.297 s. The eight-thread arm of that longer probe was stopped under hosted CPU contention. The allocation table uses the same one-token work for every arm. [Four-thread literal probe](evidence/094/cpu4-literal-hosted.json)

In a separate four-thread 8192 test, a cold one-token control took 17.303 s, with 10.317 s reported as model load. A no-prompt load took 2.544 s, held 4,105,380,864 bytes across the five-second observation, and left the matched request at 7.341 s with 0.152 s reported as load. Both prompted requests spent roughly seven seconds evaluating their two tokens. The second launch could reuse the host's disk cache, and both figures are for the synthetic control. The result shows the load shifted ahead of the request while the model remained resident. The existing optional preload and memory-aware retention controls remain in effect. [Preload and release observations](evidence/094/cpu-preload-hosted.json)

Ollama reported an enabled Flash Attention runner for the default hosted f16 configuration and 1.1 GiB of KV cache. An isolated CPU trial with explicit Flash Attention and `q8_0` reported a 612 MiB KV cache, zero GPU bytes and 3,539,149,824 bytes of CPU allocation. That was 540 MiB below the 8192 f16 allocation. Its two actual conversational probes took 154.700 s cold and 111.192 s warm. The measured configuration is unsuitable for promotion on this evidence. A host-memory shortage separately caused the original f16 allocation to fail when the host had 3.6 GiB available. MIA surfaced the memory-specific failure before generating a response. Removing disposable engineering copies recovered host headroom. [q8 trial replies and measurements](evidence/094/cpu-profiles-q8.json) · [Runner attribution](evidence/094/runner-attribution.json) · [Low-memory recovery evidence](evidence/094/native-latency-low-memory.json)

## Recovery, data, installation and regressions

- The exact final source ran 591 tests with 590 passing and one historical skip on Linux. Browser cognitive core passed 11/11. The Windows and Linux native windows passed walking, all five exercise loops, keyboard and simulated display transitions, coordinated speech, update confirmation, restore, and 125% and 150% layout. The companion Windows workflow also verified the older compatibility bridge, controlled clean install and update, and a real shortcut launch into 0.9.4. [Cognitive workflow](https://github.com/BitsTested/Mia/actions/runs/49695231474) · [Windows and Linux desktop workflow](https://github.com/BitsTested/Mia/actions/runs/49695231398)
- The original Windows cancellation transport failed to release a socket blocked before headers. The replacement uses cancellable polling under an absolute deadline. The following Windows Python examination passed 587/587, including socket cancellation and a clean subsequent request. Its separate timed synthetic native setup hung in infrastructure initialization. The dedicated desktop workflow passed on Linux and Windows. [Windows cancellation and fixture failure](https://github.com/BitsTested/Mia/actions/runs/49690509395) · [Native desktop workflow](https://github.com/BitsTested/Mia/actions/runs/49690509454)
- Restarted local profiles retained full names and the complete saved birthday. Unfamiliar earlier-today recall and explicit US holiday-date queries now resolve without inference. The eight queries across the two restarted profiles took 0.347–1.810 ms on this host. The date lookup distinguishes July 4 from the July 3 observed closure in 2026 and handles New Year across year boundaries. Original birthday spelling is retained, including English month names within a Spanish reply when that is how it was saved. [0.9.3 probe](evidence/094/identity-093.json) · [0.9.4 probe](evidence/094/identity-094.json)
- The stock 0.9.3 application completed Check updates, verified and prepared a controlled package, reopened as 0.9.4, preserved two profiles, synthetic memory, preferences, model fixture and sprites, and restored the previous exact source. The corrected builder generated the versioned bridge and preflight executed real imports with bytecode suppressed. The exact application source passed **591/591** in Windows CI along with the native desktop, 0.9.3 update and rollback examinations. The same controlled update and rollback passed on Linux. The fixtures supplied release metadata and dependency substitutes where appropriate. The verified 24,721,587-byte ZIP has 254 Git-verified paths and is below both existing archive limits. [Final Windows workflow](https://github.com/BitsTested/Mia/actions/runs/49695231385) · [Windows artifact](https://github.com/BitsTested/Mia/actions/runs/49695231385/artifacts/16953250659) · [Final Linux delivery evidence](evidence/094/controlled-upgrade-linux.json) · [Package receipt](evidence/094/package-receipt.json)
- The legacy migration workflow attempted to fetch the full research branch archive and refused its existing size limit. The authoritative application-only projection stays below that limit. The synthetic live ASR workflow reproduced failures on short or noisy Spanish and exploratory code-switched speech. The broader speech accuracy and authentic accent gates remain open. [Legacy archive workflow](https://github.com/BitsTested/Mia/actions/runs/49688491833) · [Synthetic ASR workflow](https://github.com/BitsTested/Mia/actions/runs/49689461037)
- GitHub logged a successful Windows evidence upload. The hosted workspace received HTTP 403 retrieving the resulting artifact ZIP. The terminal excerpt and GitHub checksum and size are preserved with the branch. [Windows terminal excerpt](evidence/094/windows-33ea-terminal-excerpt.txt) · [Artifact receipt](evidence/094/windows-33ea-artifact.json)
- The extended legacy live language and scoped-context comparisons were still running when the recovery evidence was archived. [Live language workflow](https://github.com/BitsTested/Mia/actions/runs/49695231420) · [Scoped comparison](https://github.com/BitsTested/Mia/actions/runs/49695231643)

Physical acceptance must cover the user's actual 15 W timings, actual Radeon placement and shared-memory behavior, first audible response, the approved walking cadence on the Ally, and the shipped update and rollback. Independent management review should read the actual generated replies as well as the mechanical evidence. [Physical protocol](094_PHYSICAL_PROTOCOL.md)
