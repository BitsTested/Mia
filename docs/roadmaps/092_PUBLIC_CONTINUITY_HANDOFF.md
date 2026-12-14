# MIA 0.9.2 | Compact bilingual continuity

Integration branch `integration/mia-092-application`. Recovered the clean prior head `8a6887a7ece09bc1a1fb0454c2f44d0418b16534` and verified its terminal Windows and cognitive runs. The prior 1E-F.7 recovery, playback controls, dated private recall, and four walking GIFs are complete and unchanged. [Previous playtest handoff](092_PLAYTEST_REFINEMENT_HANDOFF.md)

## Application checkpoint

`755ec70682facfe4b6ba1f53205c72d7e5f5ec33` updates the experimental Compact everyday replies route. It sends the existing public transcript in its conversation roles and applies the same brief, conditional guidance throughout a conversation. A third turn in an eligible public conversation can retain both earlier exchanges in the compact prompt. The rule still defers to the existing route for private and system evidence, unfamiliar question forms, earlier retrieved material, and longer history. Grounding, cancel and output validation stay in use. No change to the standard startup mode or the separate MIA-to-GPT experiment.

## Active recovery point

Targeted prompt and fallback regression passed. Run [49215317152](https://github.com/BitsTested/Mia/actions/runs/49215317152) is validating the exact application. First incomplete objective is to compare and manually grade all ten fresh full replies per arm, check the exact regression result, and archive the trace.

The warm hosted benchmark uses managed Ollama 0.15.6, the pinned Qwen weights, 8192 context, CPU 2 threads, zero GPU layers, and no speaker playback. Both arms select each build's Compact everyday mode. The report needs to identify the two long-history turns that fall back to the full default prompt in the old compact mode. The physical Ally under-60-second gate remains open.

The active files are `/tmp/mia-playtest-continuity/prior.json` and `/tmp/mia-playtest-continuity/candidate.json`. Rows are saved atomically. Continue a running arm, preserve all measured rows, and avoid repeating completed conversations. The exact questions are in `qa/playtest_continuity/questions.json`. Reproduction uses `qa/1ef7/compare.py SOURCE candidate REPORT SOURCE_SHA --cases qa/playtest_continuity/questions.json` against the isolated port 11597 and correct source checkout. No merge, release, or installation.
