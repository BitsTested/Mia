# MIA 0.9.2 playtest refinement

Branch `integration/mia-092-application`. Application checkpoint `7f6f169b9085e32f19a11c3ba8c45a046a3cb3a5`. Recovered 1E-F.7 report and evidence at `348b81f`, with application recovery `5c6c310`. Engineering review reference PR #23. The inventory excludes the separate MIA-to-GPT experiment.

## Recovered 1E-F.7 work

- Recovered the staged Ollama 0.15.6 acceleration trial, f16/q8_0 measurements, pinned-voice synthesis, ASR evidence, the verified 56-frame additive walking candidate and completed CI results.
- Kept the explicit Spanish question-form review affordance. Removed two experimental comparison-prompt additions after one invented a temperature threshold and the other assumed lower outdoor humidity. Both full responses and stages are preserved. [1E-F.7 validation](092_1EF7_VALIDATION.md)
- The original CPU route, unified installer, existing voices, approved walking and exercise artwork and model weights remain available.

## Playtest changes

- Removed the extra header Voice button. The composer Mic control and the Stop talking workflow retain their existing behavior. Settings now has per-profile Playback at 1×, 1.5× and 2×, with 1× the default. Neural and accelerated Windows playback compress time at the source sample rate with matched waveform mouth cues. The native 1× Windows viseme bridge stays active. Auditions use their original rate. The audio processor adds no dependency and checks for Stop during preparation and playback.
- Bilingual date queries use the timestamp of the current private saved entry. They survive restart, separate profiles and honor explicitly saved or edited memories. Unrecorded conversation stays ephemeral. Legacy records without timestamps continue to work through explicit recall. Personal-calendar access is outside this work.
- Rendered four native-size, infinitely looping 14-frame previews from the recovered 56-frame candidate. The GIFs use one palette and background throughout. All source artwork and dimensions were verified. Seam views show some abrupt contact/occlusion changes, particularly side leg return and near/front foot settling. Native artist approval remains open. [Forward](evidence/092-1ec/playtest-refinement/down-cycle.gif) · [Back](evidence/092-1ec/playtest-refinement/up-cycle.gif) · [Left](evidence/092-1ec/playtest-refinement/left-cycle.gif) · [Right](evidence/092-1ec/playtest-refinement/right-cycle.gif)
- The optional Compact everyday replies mode now admits additional ordinary question forms and one conservative public follow-up. It keeps the prior exchange as unverified context and instructs the model to add the new information. Private memory, device, grounding, selected files, longer histories and unsupported requests keep the existing route.

## Actual results

The prior integrated application was `25f4d1aa6f90bab0f5f9cd888e3b0b8c05486f37`. Fresh English and Spanish openings and follow-ups ran on hosted CPU, with two threads, the verified pinned Qwen model, Ollama 0.15.6, 8192 context and zero GPU layers. These were full committed typed reply times. Four matched turns went from 96.792–186.270 seconds to 16.413–29.213 seconds. The medians were 121.162 and 20.728 seconds. The expanded candidate sample was eight normal completions, all between 7.850 and 29.213 seconds. The optional mode reduced prefill substantially and avoided a prior-build refusal on the cloud follow-up. The model still assumes unstated conditions and repeats conclusions on some questions. A focused instruction revision took 38.378 and 42.069 seconds on two follow-ups with unresolved accuracy and repetition. It was rejected. [Full actual answers](evidence/092-1ec/playtest-refinement/actual-replies.md) · [Validation and timing](092_PLAYTEST_REFINEMENT_VALIDATION.md)

Local Python passed 565 with one historical skip. Browser core passed 11 checks. Native Linux passed desktop interaction, typed/transcript buffers, playback Stop as a UI fixture, updates and rollback. The exact local application package passed clean extraction, verification, update and rollback. Exact Windows passed all 566 Python tests, the native desktop smoke, the canonical package comparison and controlled legacy-updater transitions. [Exact cognitive CI](https://github.com/BitsTested/Mia/actions/runs/49209687604) · [Exact Windows installation CI](https://github.com/BitsTested/Mia/actions/runs/49209690316)

## Remaining gates and next assignment

Keep Compact everyday replies experimental. The under-60-second Ally gate is open because device latency, typical follow-ups with longer history and spoken end-to-end delivery remain unmeasured. Windows playback fidelity and pitch on the Ally, actual Radeon/Vulkan attribution and 15 W behavior, authentic Venezuelan voice listening, artistic gait approval and physical updater operation are still open. All controlled engineering changes retain the established unified setup.

First incomplete assignment is to review the actual spoon, cloud and hot-travel follow-ups. Confirm whether a general clarification or evidence policy can fix the unsupported assumptions while retaining prompt savings. Measure accuracy, completeness and repetition on fresh bilingual ordinary questions and later turns before approving a default change. The eventual controlled Ally examination requires separate authorization. No merge, release or physical installation was performed.
