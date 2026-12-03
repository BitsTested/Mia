# MIA canonical visual references

Owner direction, 2026-12-03. This is the reference index for both GPT and Codex. MIA is a fictional 35-year-old adult woman with a muscular athletic physique, dark wavy hair, and a persistent physical identity across 2D and future 3D. Use a body-first pipeline: establish consistent anatomy and skeletal landmarks before creating interchangeable clothing or animations.

## Reference hierarchy

| Priority | Reference | Repository status |
| --- | --- | --- |
| 1 | Five-angle full-body turnaround in black athletic base layer, supplied as 1000123003.jpg in the development conversation. Front, three-quarter front, side, three-quarter rear, rear. Proposed path: mia-turnaround.jpg. | Owner-designated primary silhouette reference; binary not found in the GitHub branch at this checkpoint. |
| 2 | MIA Character Reference (Baseline v1.0), age 35, supplied as 1000123004.png in the development conversation. Includes five views, nine facial expression panels, anatomical detail studies and outfit examples. Proposed path: mia-baseline-age35.png. | Owner-designated primary illustrated style and expression reference; binary not found in the GitHub branch at this checkpoint. |
| 3 | [Original MIA concept](mia.jpg) | Verified repository file; preserve unchanged. |
| 4 | [84-frame illustrated gym atlas](../sprites/character/gym-gba.png) | Existing repository artwork; owner visually approved the cleaned frames as the minimum sprite quality benchmark. Preserve source; runtime cleanup removes confirmed neighboring fragments. |

The first two sheets are complementary: use the turnaround for the physical silhouette and the illustrated board for the character rendering style, expressions and garment examples. They are concept references, not a verified rig, production sprite atlas or exact orthographic measurements. The age of 35 is confirmed by the owner. Measurements printed on the board are provisional unless separately approved; the roadmap shown in the image is conceptual, not an implemented feature or release commitment. A checkerboard in a preview does not by itself prove an alpha channel.

Previously supplied photographic inspiration is not a production asset. Use original or appropriately licensed non-explicit anatomy references for general athletic proportions and avoid reproducing a real person's intimate likeness.

## Pipeline and approval gate

1. Recover the editable higher-detail artwork and original full-resolution exports; preserve the two new reference sheets once their actual bytes are available.
2. Establish one canonical character with consistent face, hair, muscular proportions, palette and joint landmarks. Obtain the owner's visual approval before bulk animation production.
3. Derive a reusable pose library, then all 15 outfits and animation clips from the same character. Garments must conform to the body, not change it.
4. Export isolated, consistently aligned frames with transparency, no detached limbs or adjacent-cell contamination, and no abrupt style changes.
5. Review full-resolution contact sheets and actual runtime screenshots, run the mandatory regressions, and obtain hardware acceptance before release.

Reject the downgraded geometric sprite work. Keep the stronger illustrated MIA model and finish and clean all frames from that base. Do not overwrite the approved illustrated atlas or promote rejected fallback art.

See [visual reconciliation specifications](../../docs/visual-reconciliation.md) for runtime contracts and regression requirements. Do not mark missing image files as present or approved implementation as complete.
