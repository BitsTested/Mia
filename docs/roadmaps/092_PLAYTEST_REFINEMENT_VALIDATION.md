# MIA 0.9.2 | Playtest refinement validation

Application `7f6f169b9085e32f19a11c3ba8c45a046a3cb3a5`. Prior integrated application `25f4d1aa6f90bab0f5f9cd888e3b0b8c05486f37`. The interim checkpoint `18d9ed0` exposed thirteen setting-compatibility test failures. The final implementation treats absent rate information as 1× and tests the new key in the persisted profile schema. [First cognitive attempt](https://github.com/BitsTested/Mia/actions/runs/49209552839) · [Final cognitive examination](https://github.com/BitsTested/Mia/actions/runs/49209687604)

## Playback, dated recall and walking

| Check | Observed |
| --- | --- |
| Full local Python suite | 565 passed, one historical skip |
| Exact Windows Python 3.12.10 | 566 passed, including installer fault and rollback fixtures |
| Exact native Windows desktop and legacy installation | Passed. The canonical package tree and archive digest match the local records |
| Browser cognitive core | 11 passed |
| Hosted native Linux | Desktop, transcript confirmation, editing during inference and playback, actual Stop button, no duplicated written text, updater fixture and 125%/150% layout passed |
| Focused playback | Per-profile restart and 1× default; accelerated reply and replay; exact PCM frame counts; test tone pitch within 6 Hz of 223 Hz at both rates; waveform-derived cues; stops before audio and during playback |
| Actual local audio buffers | Three archived pinned Dora/Claude outputs processed at all three rates, with valid PCM lengths and all cues in their respective WAV durations. No audible Ally test |
| Date recall | Two synthetic profiles after restart. English and Spanish unfamiliar phrasing, date with no history, no cross-profile entry, explicit text recall, July 4 U.S. holiday and no personal calendar access |
| Native animation | Four 112 × 176 loops, 14 frames each, 1.200 s scheduled; wall loops 1.227–1.236 s. All 40 approved walking frames and 44 exercise frames match the original Tk-rendered PNG bytes |
| GIF validation | Constant palette and background, exact frame delays, infinite looping, decoded pixels compared to every rendered indexed frame. Native seam inspection found several residual abrupt leg/foot changes. No doubled foot or background change was observed in the inspected seam stills |
| Canonical controlled package | 19,554,478 bytes, 237 kept files; checksum, mode and verified tree; clean extraction, wrong-tree rejection, current version and rollback. No public delivery |

[Native timing and seam data](evidence/092-1ec/playtest-refinement/native-audit.json) · [WAV timing and cue evidence](evidence/092-1ec/playtest-refinement/speech-rate-measured.json) · [Forward seam](evidence/092-1ec/playtest-refinement/down-seam.png) · [Back seam](evidence/092-1ec/playtest-refinement/up-seam.png) · [Left seam](evidence/092-1ec/playtest-refinement/left-seam.png) · [Right seam](evidence/092-1ec/playtest-refinement/right-seam.png)

Package tree `33c2cd19e64ca74683fcd565743ff3dfeb0b7c82`, application archive SHA-256 `e01cdab39909b32a9dd4181d45d5120ae8e0284a77b881a40b05506e8fe863dc`. Canonical installer and existing dependency handling are preserved. Local compressed synthesis uses Python and the existing voice waveform. Faster Windows playback uses the installed offline System.Speech voice and collects its PCM in memory. The native Windows direct 1× route is preserved.

Date recall reads the local day when a currently retained memory was saved or updated. It does not reconstruct deleted or superseded testimony or legacy timestamps that were never recorded. Conversation is still RAM-only unless the operator explicitly saves something. Relative days are resolved against the system local clock. The app queries the active private profile rather than personal calendar services.

## Bilingual hosted comparison

The prior integrated build used standard compact mode. The candidate used the session-opt-in Compact everyday replies mode. Both use the same pinned ready Qwen model, Ollama 0.15.6, the hosted x86-64 CPU, two inference threads, one runner, 8192 context, zero GPU layers, and synthetic profiles. Full times are from submission to committed desktop-session answer, with playback off. This is a fresh matched question set with actual second turns carried in each new conversation. Prefill and decoding counts are retained alongside each answer. Other local engineering work may have shared CPU time early in the baseline. Wall times are timings of these runs, without a statistical estimate of production reliability.

| Conversation | Turn | Prior full reply | Compact everyday full reply |
| --- | --- | ---: | ---: |
| English spoons | Opening | 186.270 s | 18.238 s |
| English spoons | Follow-up | 96.792 s | 23.218 s |
| Spanish sunset | Opening | 126.545 s | 16.413 s |
| Spanish sunset | Follow-up | 115.778 s | 29.213 s |
| English tidying | Opening | — | 7.850 s |
| English tidying | Follow-up | — | 17.364 s |
| Spanish travel snack | Opening | — | 9.605 s |
| Spanish travel snack | Follow-up | — | 23.344 s |

The four matched turns changed from **121.162 s median / 186.270 s worst** to **20.728 s median / 29.213 s worst**. All eight candidate turns ended normally in 7.850–29.213 s. The optional mode removes much of the fresh-question prefill, shows less recap on some responses and removes the Spanish follow-up's perception refusal. It still gives overconfident or repetitive reasoning in some follow-ups. The warm Ally gate is unverified and longer context still takes the standard route.

Every answer and detailed model measurement is available in the examination records. [Full generated answers and manual assessments](evidence/092-1ec/playtest-refinement/actual-replies.md) · [Prior runtime metrics](evidence/092-1ec/playtest-refinement/heldout-prior.json) · [Candidate runtime metrics](evidence/092-1ec/playtest-refinement/heldout-candidate.json)

### Follow-up revision rejected

A second isolated prompt asked the model to identify missing conditions and avoid recaps. It reused the exact accepted opening answers and changed the follow-up instruction only. The English spoon turn rose from 23.218 s to **38.378 s** and still overgeneralized the effects of thickness. The Spanish cloud turn rose from 29.213 s to **42.069 s** and repeated an incomplete optical explanation. Neither revision was applied to the application. [Actual follow-up revision replies](evidence/092-1ec/playtest-refinement/focused-followup-trial.json) · [Exact isolated prompt change](evidence/092-1ec/playtest-refinement/rejected-followup.diff)

## Terminal Windows evidence

Workflow [49209690316](https://github.com/BitsTested/Mia/actions/runs/49209690316) succeeded at the exact application commit. The Windows Python suite passed all 566 tests. The native desktop exercise and exact legacy updater transitions passed. Windows reported the same canonical archive SHA-256 and tree as the local clean/update/rollback exercise. The official dependency-download job was omitted because prior accepted evidence covers those unchanged dependencies. The artifact was uploaded. Its direct download was unavailable from this workspace, so this receipt uses the terminal job and logged package output. [Verified Windows receipt](evidence/092-1ec/playtest-refinement/windows-ci-receipt.json)
