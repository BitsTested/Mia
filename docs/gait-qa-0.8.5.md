# 0.8.5 front and rear gait QA — 2026-12-05

Owner direction: reject full-character mirroring. Do not flip MIA's head, hair, lighting, clothing or character identity to generate the opposing step. Preserve the shoulder lateral-raise master as permanent visual standard; repair only the front and rear walks in this art pass.

## Inspected source
- Baseline: 08441afccd627faaa3e6209f36dbea621dd88674, mia/release-0.8.4.
- Immutable master: assets/sprites/character/gym-lateral-anime.png, Git blob 189fdace37afae9c06a857b7a0ce2615a28286b3, SHA-256 pinned in mia_animation_084.py: 2b01895081ab2a11306d653ffa4431bc7bec09e2ca6e017eb0398d3417083655.
- Production atlas: assets/sprites/character/gym-reconciled-084.png, Git blob 350523a37c06a6f88981f005d3d250ce903bea16. Reviewed actual PNG visually, plus slot/timing mapping.
- Front (down): slots 24–33; rear (up): slots 34–43. Both 10 cells, 120 ms/cell, 1.2-second loop. 112×176 cell geometry, shared ground reference.
- Static inspection: front starts with a standing cell, shows a conspicuous one-sided forward arm swing and does not clearly complete the opposing arm stride. Rear starts with a standing cell; some alternating leg positions exist, but opposing arm motion is subtle and the return to stationary stance risks a visible pause. Actual frame timing/seam still requires rendered playback and device review.
- Rejected preview: mia/0.8.5-front-walk-preview mirrored the complete figure, creating a visible head/hair reversal reported by owner. Do not integrate that preview.

## Candidate specification (frame counts subject to art review)
1. Preserve exact approved source art; make new candidate assets only. Keep stationary/idle artwork separate from continuous gait. Use a passing pose, not a frozen feet-together stance, within the moving cycle.
2. Front: extend original illustrated motion with independently drawn limb poses. Every left-leg advance accompanies right-arm forward swing and left-arm backward swing; every right-leg advance reverses those relationships. Maintain facial identity, head angle and asymmetrical hair placement; small natural bob is acceptable, no flips. Preserve contour, colors, costume, shoes and lighting.
3. Rear: retain existing good contact poses, add missing transitions and stronger reciprocal arm swing where required. Keep hair topology and back silhouette coherent; no full-character mirror. Assess whether only 2–4 additional poses suffice before redrawing more.
4. Suggested 12–16 genuinely distinct poses per complete cycle, approximately 1.2 s total initially (12×100 ms or 16×75 ms); avoid duplicating or holding a pose just to inflate the frame count. Final frame should flow naturally into first without a repeated terminal pose. Frame counts are candidates, not approved requirements.
5. QA side-by-side reference and numbered contact sheets, normal-speed looping GIFs and slow-motion review. Mark left/right relative to character, not screen. Check both arm and leg reversals, contact/down/passing/up transitions, stable head/hair, no stray pixels, consistent baseline/scale and seamless wrap. Verify actual playback and movement speed in native runtime before owner approval. All other clips remain unchanged.

Status: static art QA and requirements only. No new artwork, runtime changes or acceptance claimed. Do not publish until owner visual review and regression gates pass.
