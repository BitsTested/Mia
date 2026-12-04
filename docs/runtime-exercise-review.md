# MIA runtime exercise artwork

The default gym outfit has six eight-frame exercise loops at 112 × 176. The revisions use the original illustrated gym pixels for MIA’s face, hair, outfit, limbs, and shoes. The 84-frame illustrated source and the reconciled walking and jogging atlas are preserved byte for byte. [Exercise atlas](https://github.com/BitsTested/Mia/commit/de6f051d694402a5da64f13114e7191db2a668a4) · [Runtime review PR](https://github.com/BitsTested/Mia/pull/3)

The latest pass follows the owner’s bicycle and triceps screenshots. The bicycle crop shows the two separate hands over the handlebars and the rebuilt leg-to-pedal joins. The two triceps crops show the bar overhead and behind the hair at the bottom of the extension. [Enlarged before and after](visual-evidence/runtime-exercises/contact-closeups.png)

## Exercise previews and individual frames

The PNG frames come from the same Tk frame renderer as the desktop avatar. The GIFs play those poses at the desktop frame interval. The before-and-after sheets compare against the earlier previews at `2a0ffb7`, with the original illustrated source comparison retained for jogging. The screenshots show both desktop views in a native 1280 × 720 test window with synthetic conversation data.

| Exercise | Individual PNGs | Contact sheet | Animated preview | Before and after | Native screenshot |
| --- | --- | --- | --- | --- | --- |
| Overhead triceps extension | [8 frames](visual-evidence/runtime-exercises/triceps/frames/) | [Contact sheet](visual-evidence/runtime-exercises/triceps/contact.png) | [GIF](visual-evidence/runtime-exercises/triceps/loop.gif) | [Comparison](visual-evidence/runtime-exercises/triceps/before-after.png) | [Desktop](visual-evidence/runtime-exercises/triceps/runtime.png) |
| Biceps curls | [8 frames](visual-evidence/runtime-exercises/curls/frames/) | [Contact sheet](visual-evidence/runtime-exercises/curls/contact.png) | [GIF](visual-evidence/runtime-exercises/curls/loop.gif) | [Comparison](visual-evidence/runtime-exercises/curls/before-after.png) | [Desktop](visual-evidence/runtime-exercises/curls/runtime.png) |
| Lateral raises | [8 frames](visual-evidence/runtime-exercises/lateral_raises/frames/) | [Contact sheet](visual-evidence/runtime-exercises/lateral_raises/contact.png) | [GIF](visual-evidence/runtime-exercises/lateral_raises/loop.gif) | [Comparison](visual-evidence/runtime-exercises/lateral_raises/before-after.png) | [Desktop](visual-evidence/runtime-exercises/lateral_raises/runtime.png) |
| Barbell squats | [8 frames](visual-evidence/runtime-exercises/squats/frames/) | [Contact sheet](visual-evidence/runtime-exercises/squats/contact.png) | [GIF](visual-evidence/runtime-exercises/squats/loop.gif) | [Comparison](visual-evidence/runtime-exercises/squats/before-after.png) | [Desktop](visual-evidence/runtime-exercises/squats/runtime.png) |
| Stationary cycling | [8 frames](visual-evidence/runtime-exercises/stationary_cycling/frames/) | [Contact sheet](visual-evidence/runtime-exercises/stationary_cycling/contact.png) | [GIF](visual-evidence/runtime-exercises/stationary_cycling/loop.gif) | [Comparison](visual-evidence/runtime-exercises/stationary_cycling/before-after.png) | [Desktop](visual-evidence/runtime-exercises/stationary_cycling/runtime.png) |
| Bicycle pedaling | [8 frames](visual-evidence/runtime-exercises/cycling/frames/) | [Contact sheet](visual-evidence/runtime-exercises/cycling/contact.png) | [GIF](visual-evidence/runtime-exercises/cycling/loop.gif) | [Comparison](visual-evidence/runtime-exercises/cycling/before-after.png) | [Desktop](visual-evidence/runtime-exercises/cycling/runtime.png) |
| Previously reconciled jog | [8 frames](visual-evidence/runtime-exercises/jogging/frames/) | [Contact sheet](visual-evidence/runtime-exercises/jogging/contact.png) | [GIF](visual-evidence/runtime-exercises/jogging/loop.gif) | [Original source comparison](visual-evidence/runtime-exercises/jogging/before-after.png) | [Desktop](visual-evidence/runtime-exercises/jogging/runtime.png) |

## Pose repairs and contamination findings

| Exercise | Motion and contact | Sprite cleanup |
| --- | --- | --- |
| Triceps | The illustrated fists close over the same short bar. Both plate ends stay visible as the forearms fold behind the upper arms and the bar passes behind the hair. | The earlier preview obscured the far arm and weight. The repaired layer order keeps both arms readable and keeps the bar clear of the face. |
| Curls | The fixed upper arms, rounded elbow contours, illustrated palms, and dumbbells keep their joins as the forearms rotate. | The source had no confirmed neighboring fragments. The grip pixels sit in front of the handles throughout the curl. |
| Lateral raises | Both hands and weight plates read separately at shoulder height. The projected reach on the far side remains shorter. | The source had no confirmed neighboring fragments. The widest pose keeps both plates completely inside the cell. |
| Squats | The face, wrists, and loaded bar descend together as a rigid group. Both shoes stay planted through all eight poses. | The approved cleanup removes 168 neighboring pixels from source cells 53–56. The bent-knee donor now contributes only below its plates to avoid a second bar edge during descent. |
| Stationary cycling | Both hands wrap around fixed grips. Each shoe pivots from its contact point on the moving pedal. | The approved cleanup removes 52 neighboring pixels from source cells 62–63. The revised thigh and shin use paint sampled from the near leg and an isolated contour that excludes the source drive train. |
| Bicycle pedaling | The same seated rider uses separate near and far crank planes. The calf can hide part of the far pedal in the passing pose while the shoe stays registered to it. | The earlier seams carried dark equipment pixels into the thigh and knee. The repaired leg layers exclude that hardware and keep the grip tubes behind the fingers. |
| Jogging | The reviewed eight-beat loop continues to alternate support feet and show flight. | The approved source had no confirmed neighboring fragments in the jog cells. The previously reconciled runtime pixels are identical to the side-walk revision. |

All 48 exercise cells have one eight-connected silhouette, binary transparency, full equipment inside the cell, and at least two transparent pixels along every edge. Each category has eight distinct poses. The frame review covered grip and pedal contact, elbow and knee outlines, overlapping limbs, and the loop transition. The art builder produced byte-identical atlases with Pillow 11.1 and 13.0.

## Asset and integration

The exercise atlas is `assets/sprites/character/gym-exercises.png` with SHA-256 `e99a454d5a28dacd8359d12abc7a58feebac551924c3942c2bd2d78a87d4d62f`. Both desktop views use it for gym exercise frames after hash verification. The jogging frames come from `gym-runtime.png`. Automatic exercise playback remains in review pending Ally acceptance. Other outfits keep their own artwork, and the paired master-art pack remains available for approved wardrobe exports. [Runtime atlas](../assets/sprites/character/gym-exercises.png) · [Replacement handoff](runtime-sprite-reconciliation.md#replacement-handoff)

The [canonical reference index](../assets/reference/README.md), the [owner’s illustrated reference discussion](https://github.com/BitsTested/Mia/commit/33561853345604c3509b5fcb31aa3a36b1b74e62#commitcomment-213130240), and the [visual specifications](visual-reconciliation.md) guided the work. The source atlas remains pinned to its approved hash. The clothed runtime work is available for integration review in PR #3.

## Verification and reproduction

The local Python 3.12 run passed 167 Python, 25 artwork, and 11 JavaScript checks. The full audit covered 2,514 source cells, the 84-cell motion atlas, and the 48-cell exercise atlas. The contact regressions require both cycling grips and shoes, visible triceps plates throughout the arc, and a registered barbell and planted soles in the squat. All three failed on the earlier preview and pass on the revised atlas. The native test drives the real avatar and full-body view through each exercise with synthetic conversation and voice fixtures. Installation validation and Ally art acceptance remain release gates. [Desktop workflow for the revised atlas](https://github.com/BitsTested/Mia/actions/runs/47244005751)

```sh
python tools/build_runtime_exercises.py /tmp/gym-exercises.png
python -m unittest discover -s tools -p test_runtime_art.py
python evaluate_animation_cells.py animation-audit
git show 2a0ffb7:assets/sprites/character/gym-exercises.png > /tmp/previous-gym-exercises.png
python tools/review_runtime_exercises.py exercise-review --previous-exercise-atlas /tmp/previous-gym-exercises.png
MIA_TEST_SCREENSHOTS=screenshots python evaluate_desktop.py
```
