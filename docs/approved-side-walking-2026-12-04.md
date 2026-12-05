# Owner-approved side-walking artwork — 0.8.2

Approved December 4, 2026. Exact source: `tools/art/side-walk-owner-approved.png`, SHA-256 `2c5c8965270f5f1920b2a90d4e91fc0667e4e2c07baff2b8d8fef30c2fab422a`. Left row first, right row second, 12 frames each, 112×176 cells, heights 137–141 px; common sole row 169. No resizing, redrawing or recoloring was applied after approval.

This integration replaces only registered slots 44–67. All 88 other atlas cells, including padding, are pixel-identical; the exercise atlases are untouched. New registered SHA-256: `f727aa10040e83b91eb212318cd253c04a49c77add37d3a4c93e3db387973277`. The offline builder now consumes the exact approved source; review verifies the pinned source, geometry, connectivity, distinct frames and preserved non-side cells. The old procedural contact checks remain for front and rear, not falsely asserted for the new painted side frames. Directional cells are isolated before render scaling.

Based on avatar-awareness branch `6a2892d00198605ffafe5b7c68090a7a0b2fcf16`, which incorporates the prior GPU/voice work. Does not touch Codex's uncommitted workspace. Physical Ally playback, overall idle/exercise/front/rear scale consistency and live inference quality remain separate acceptance checks. No stable release.
