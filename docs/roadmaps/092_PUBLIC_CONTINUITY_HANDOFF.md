# MIA 0.9.2 | Compact bilingual continuity

Integration branch `integration/mia-092-application`. Recovered the clean prior head `8a6887a7ece09bc1a1fb0454c2f44d0418b16534` and verified its terminal Windows and cognitive runs. The prior 1E-F.7 recovery, playback controls, dated private recall, and four walking GIFs are complete and unchanged. [Previous playtest handoff](092_PLAYTEST_REFINEMENT_HANDOFF.md)

## Application checkpoint

`755ec70682facfe4b6ba1f53205c72d7e5f5ec33` updates the experimental Compact everyday replies route. It sends the existing public transcript in its conversation roles and applies the same brief, conditional guidance throughout a conversation. A third turn in an eligible public conversation can retain both earlier exchanges in the compact prompt. The rule still defers to the existing route for private and system evidence, unfamiliar question forms, earlier retrieved material, and longer history. Grounding, cancel and output validation stay in use. No change to the standard startup mode or the separate MIA-to-GPT experiment.

## Playtest features already completed

The extra header Voice button is removed. The composer Mic and its Stop behavior carry forward. Settings still saves 1×, 1.5×, and 2× playback and replay per profile, with 1× as default, pitch-preserving audio, and matching mouth cues. Dated recall reads explicitly stored private entries. Prior regression verified restart, separate synthetic profiles, unfamiliar phrasing, missing dates, ordinary explicit recall, and U.S. holiday lookup. Personal calendar access remains out of scope.

All four 112 × 176 looping GIFs come from the 56-frame walking candidate. The 40 approved source walking and 44 exercise frames remain pixel-verified. The seam review found no doubled feet in the inspected frames and some abrupt foot contacts. [Forward](evidence/092-1ec/playtest-refinement/down-cycle.gif) · [Back](evidence/092-1ec/playtest-refinement/up-cycle.gif) · [Left](evidence/092-1ec/playtest-refinement/left-cycle.gif) · [Right](evidence/092-1ec/playtest-refinement/right-cycle.gif)

## Actual hosted results

Four fresh English and Spanish conversations yielded ten paired openings and follow-ups. The median full typed reply was 26.005 s on the previous compact mode and 13.362 s on the current one. The two third turns came down from 173.846 and 176.747 s to 13.003 and 16.989 s. The current arm finished 10 of 10 under 60 s, with a 21.007 s worst case. Every reply used one pinned model call. Answers became shorter overall, from 820 to 750 words. The revised Spanish stomata answer explains the actual effect of closing them. The cooking and wind examples still show inconsistent conditions and some repetition. The setting remains experimental. [Full timings and grade](092_PUBLIC_CONTINUITY_VALIDATION.md) · [All verbatim replies](evidence/092-1ec/public-continuity/full-replies.md)

Exact cognitive CI passed 565 Python tests with one historical skip, all 11 browser checks, and the deterministic refresh battery. The current native Linux desktop smoke also passed. The prior exact Windows app workflow passed 566 Python tests, native desktop, canonical package and controlled legacy installation. These tests relate to different checkpoints. [New cognitive CI](https://github.com/BitsTested/Mia/actions/runs/49215317152) · [Prior Windows CI](https://github.com/BitsTested/Mia/actions/runs/49209690316)

## Remaining gates and next assignment

The physical Ally gate remains open. The data use a warmed hosted CPU and typed replies. Physical 15 W performance, actual Radeon/Vulkan binding, spoken end-to-end timings, audible playback, genuine Venezuelan voice assessment, animation art approval, and physical updater operation remain unverified. No merge, release, or installation was performed.

Resume at `755ec70682facfe4b6ba1f53205c72d7e5f5ec33` with the full paired replies already archived. Correct unsupported assumptions and contradictory endings in conditional public follow-ups. Use fresh English and Spanish inputs and maintain the short context benefit. Keep the standard startup configuration until independent review and a separately authorized physical timed assessment.
