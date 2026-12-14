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

## Active validation checkpoint

The previous 1E-F.6 standard baseline is `25f4d1aa6f90bab0f5f9cd888e3b0b8c05486f37`. The new comparison uses actual pinned Qwen under Ollama 0.15.6 on hosted two-thread CPU, no GPU layers, context 8192, separate synthetic chat sessions, and a warm model. Compare full submitted-to-committed typed reply time. Audition, ASR and speaker playback are outside those timings. The earlier recovery's validated synthetic audio pipeline is a separate measurement.

First incomplete objective is to capture both full bilingual paired conversations, score their answers and record whether the under-60-second playtest gate is supported. The running control uses `/tmp/mia-1ef7/heldout-prior.json`; the candidate starts after the two control conversations exit and saves `/tmp/mia-1ef7/heldout-candidate.json`. `qa/1ef7/compare.py` reproduces the examination against the verified isolated Ollama listener. Preserve completed rows. Collect Windows workflow [49209690316](https://github.com/BitsTested/Mia/actions/runs/49209690316) and cognitive workflow [49209687604](https://github.com/BitsTested/Mia/actions/runs/49209687604). Copy final counts, raw verified outputs and package evidence into the validation report, then append the permanent Word master.

The physical Ally gate is open. No merge, release or installation.
