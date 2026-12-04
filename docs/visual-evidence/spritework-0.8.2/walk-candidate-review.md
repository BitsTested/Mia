# Directional walking artwork candidate — 0.8.2

Owner instruction: exercise-frame body is the master reference; complete four directions with at least twelve frames each, no bleed. Left/right require correction. Preserve approved squat and road-bicycle art.

This branch contains a **review-only** alternative, not production art. Existing front and rear twelve-frame sequences are copied pixel-for-pixel. Each side uses six separately illustrated key poses from the pinned gym-runtime atlas, re-registered to the common floor, and six new nearest-neighbor block-motion interpolated poses. All 24 side frames differ from the previously registered side gait; no claim of a fully hand-redrawn or approved gait. Initial visual inspection finds some remaining shoe/knee/overlap distortion in interpolated side poses. Do not promote this candidate before review.

- [48-frame PNG](walk-art-candidate.png) — rows down, up, left, right, 12 cells each, 112×176 pixels.
- GIFs: [front](walk-candidate-down.gif), [rear](walk-candidate-up.gif), [left](walk-candidate-left.gif), [right](walk-candidate-right.gif).
- [Model consistency sheet](model-consistency-review.png) — left to right: current idle, neutral curl reference, approved squat standing reference, exercise-derived idle draft, front, rear, left, right.
- [Idle draft](idle-exercise-body-draft.png) uses the neutral exercise body's illustrated pixels; equipment removed with clean clothing from a raised curl pose and empty-hand crops from the front walk. The curl clip itself remains quarantined. The draft is one neutral pose, not four idle phases or a complete viseme set. The wrist seams and scale differences need owner review.

Initial pixel audit: 48 cells, each one connected nonempty silhouette, two transparent pixels of edge clearance, binary alpha and common sole row 170 (exclusive bottom 171). Each sequence has twelve distinct frames. Front and rear unchanged; side art updated. These checks cannot certify anatomy or gait. The four GIFs are 2× previews at approximately 100 ms/frame, not exact production timing. Run `python tools/review_walk_candidate.py` to independently decode the committed candidate and previews.

No production asset, approval hash, exercise quarantine, speech, cognitive code or GPU settings have been changed in this art pass. Existing runtime isolation changes on this branch are separately regression-tested. Remaining: visual refinement of side poses, settle scale against exercise standing reference, complete idle/viseme reconciliation, owner approval, integrate only the accepted assets and re-run desktop/physical gates.
