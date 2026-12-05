# Approved side-walking integration — MIA 0.8.2

Owner approved the exact reconciled 24-frame candidate on December 4, 2026. Source: `assets/sprites/character/gym-side-approved.png`. SHA-256: `2c5c8965270f5f1920b2a90d4e91fc0667e4e2c07baff2b8d8fef30c2fab422a`. Git blob: `7ab1151cbc76100f5564f0524806e0b6243d7da7`.

The sheet is 1344 × 352 RGBA, two rows of twelve 112 × 176 frames (left then right). Frames use binary alpha, clean margins, 137–141 px figure height and exclusive bottom row 170. The approved arm-training height is the scale reference; the standing squat and legacy idle/front/rear artwork retain their previous size. Exact anatomical equivalence across all poses is not established by height alone.

Live renderer verifies the file before use, crops one cell before scaling, and selects this pack for both side directions. Missing/corrupt data disables those clips. The old registered atlas, approved arm atlas, squat/cycle atlas, and all other binary assets are unchanged. Activity awareness accepts the new source. Native regression compares each cell at 1×, 2×, 1/3 and 1/4 scale. Offline review exports the new side clips, without falsely applying the old generated gait's support labels. Owner visual approval is recorded; software regression and physical Ally acceptance remain separate release gates.

No stable release is created by this change. The branch includes the previous avatar/calendar awareness candidate and is based on the last committed GPU/voice integration. Codex's separate cloud workspace is not modified.
