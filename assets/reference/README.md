# MIA canonical visual references

The [detailed folded model](mia-baseline/naked-mode/anime-bed/folded-turnaround/README.md) is the owner-selected 3D base for nude studies. Use the [base manifest](mia-baseline/naked-mode/base-3d.json) to find the original body, material, and scene. This reference stays inactive in the app.

Owner direction, 2026-12-03. This is the reference index for both GPT and Codex. MIA is a fictional 35-year-old adult woman with a muscular athletic physique, dark wavy hair, and a persistent physical identity across 2D and future 3D. Use a body-first pipeline: establish consistent anatomy and skeletal landmarks before creating interchangeable clothing or animations.

## Single ongoing reference intake

The owner will continue adding references to the comments on [the original JPEG commit](https://github.com/BitsTested/Mia/commit/33561853345604c3509b5fcb31aa3a36b1b74e62). Recheck this discussion at the beginning of every artwork task, not just once per branch. As of December 3, 2026, the discussion contains three comments with 14 attachment entries (12 earlier entries plus the two new illustrated sheets); with the original committed JPEG this is 15 reference entries. The two latest attachment identities and dimensions match the owner-supplied sheets; GitHub attachment pixels were not independently retrieved in this metadata check. The sheets themselves were supplied visually in the development conversation. Review appropriate non-explicit references before use. The comments are the reference intake, not a replacement for committing approved source assets.

## Reference hierarchy

| Priority | Reference | Repository status |
| --- | --- | --- |
| 1 | Five-angle full-body turnaround in black athletic base layer, supplied as 1000123003.jpg in the development conversation. Front, three-quarter front, side, three-quarter rear, rear. Proposed path: mia-turnaround.jpg. | Owner-designated primary silhouette reference; attachment entry verified in [comment 213130240](https://github.com/BitsTested/Mia/commit/33561853345604c3509b5fcb31aa3a36b1b74e62#commitcomment-213130240), second image, `grok_1796317859278` (1280 × 720). Not a checked-in binary. |
| 2 | MIA Character Reference (Baseline v1.0), age 35, supplied as 1000123004.png in the development conversation. Includes five views, nine facial expression panels, anatomical detail studies and outfit examples. Proposed path: mia-baseline-age35.png. | Owner-designated primary illustrated style and expression reference; attachment entry verified in [comment 213130240](https://github.com/BitsTested/Mia/commit/33561853345604c3509b5fcb31aa3a36b1b74e62#commitcomment-213130240), first image, `file_000000003b5c81f590138fdaea4ae938` (1536 × 1024). Not a checked-in binary. |
| 3 | [Original MIA concept](mia.jpg) | Verified repository file; preserve unchanged. |
| 4 | [84-frame illustrated gym atlas](../sprites/character/gym-gba.png) | Existing repository artwork; owner visually approved the cleaned frames as the minimum sprite quality benchmark. Preserve source; runtime cleanup removes confirmed neighboring fragments. |

The first two sheets are complementary: use the turnaround for the physical silhouette and the illustrated board for the character rendering style, expressions and garment examples. They are concept references, not a verified rig, production sprite atlas or exact orthographic measurements. The age of 35 is confirmed by the owner. Measurements printed on the board are provisional unless separately approved; the roadmap shown in the image is conceptual, not an implemented feature or release commitment. A checkerboard in a preview does not by itself prove an alpha channel.

Previously supplied photographic inspiration is not a production asset. Use original or appropriately licensed non-explicit anatomy references for general athletic proportions and avoid reproducing a real person's intimate likeness.

For the [portrait contour study](mia-baseline/naked-mode/portrait-refinement/README.md), the fourth, fifth, and eleventh screenshots in [the earlier photo series](https://github.com/BitsTested/Mia/commit/33561853345604c3509b5fcb31aa3a36b1b74e62#commitcomment-213070593) supplied face-only contour cues. The approved age-35 board remains the character likeness reference.

## Shared anatomy standard

Use the same fictional MIA anatomy in native pixel art, detailed illustration, and polygonal models. Match her established shoulder, waist, hip, and thigh proportions, skin undertone, and face. Keep nipple and areola placement and pigment consistent across changes in pose and perspective. Place the external vulvar contours along the anterior pelvis and maintain their relationship to the perineum and posterior landmarks. Let the pose and camera determine which contours are visible.

At game scale, use a few calibrated pixel clusters for form and pigment. Preserve the same placements in full-resolution sketches, value studies, and the editable 3D body. Use educational references for general anatomy and the original fictional artwork for MIA’s individual features. Keep the published visual library focused on the character studies and general reference guidance.

Review matching full-body views across media before fitting an outfit. Evaluate shoulder, ribcage, pelvis, knee and ankle placement first, then compare the character’s silhouette, face, hair, and shading. Save the body and wardrobe as separately editable layers. The [master guide](mia-baseline/anatomy-boards/drawn-2d/MIA-2D-master-guide.pdf) includes the cross-style practice views alongside the native motion drawings.

## Pipeline and approval gate

1. Recover the editable higher-detail artwork and original full-resolution exports; preserve the two new reference sheets once their actual bytes are available.
2. Establish one canonical character with consistent face, hair, muscular proportions, palette and joint landmarks. Obtain the owner's visual approval before bulk animation production.
3. Derive a reusable pose library, then all 15 outfits and animation clips from the same character. Garments must conform to the body, not change it.
4. Export isolated, consistently aligned frames with transparency, no detached limbs or adjacent-cell contamination, and no abrupt style changes.
5. Review full-resolution contact sheets and actual runtime screenshots, run the mandatory regressions, and obtain hardware acceptance before release.

Reject the downgraded geometric sprite work. Keep the stronger illustrated MIA model and finish and clean all frames from that base. Do not overwrite the approved illustrated atlas or promote rejected fallback art.

See [visual reconciliation specifications](../../docs/visual-reconciliation.md) for runtime contracts and regression requirements. Do not mark missing image files as present or approved implementation as complete.

## New illustrated wardrobe source — review candidate

The owner supplied three additional sheets in the December 3 development conversation: `1000123026.png` (1448×1086 RGBA illustrated pose sheet), `1000123025.png` (labeled sprite asset reference board), and `1000123001.png` (84-frame review contact sheet). These are not yet verified as new attachments in the central GitHub reference discussion. The original 15-entry count is unchanged.

The first sheet provides actual illustrated gym, business, casual and towel-covered poses and a four-pose stylized outfit change. Its background has alpha fringe and colored debris. The review-only extractor `tools/extract_reference_poses.py` uses fixed, source-hash-pinned crops, alpha filtering, connected-component selection and a common foot baseline. It produces eight 240×280 RGBA images, a contact sheet, a four-frame GIF and an audit JSON. It does not synthesize missing movements or replace the runtime assets.

Run with Pillow and the exact original `1000123026.png`:
`python tools/extract_reference_poses.py 1000123026.png review-output`

The local extraction preview was executed and all eight frame bounds were internal to the canvas; the GIF contains four frames. These are review candidates, not approved production clothing clips. The source image and generated binaries are not committed by this change. Static business/casual/towel poses are not complete animation loops. Obtain owner approval before integration and preserve the existing approved 84-frame atlas.

## Recovered master approval package

The two latest owner-provided sheets are now stored as original binaries in [the master approval package](mia-baseline/README.md), alongside the five-view fitted master, joint landmarks, editable OpenRaster and Blender sources, and the fictional unclothed figure study. The attachment table above records the original intake status. Read the approval package before producing any new animation frames.
