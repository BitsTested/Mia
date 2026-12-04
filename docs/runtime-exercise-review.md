# MIA runtime exercise artwork

The default gym outfit has six eight-frame exercise loops at 112 × 176. The anatomy pass revises 40 frames across both cycling clips, overhead triceps, curls, and lateral raises. The latest road-bike pass updates its eight frames. MIA’s face, hair, outfit palette, and shoe artwork come from the approved gym illustrations. The 84-frame illustrated source and the reconciled walking and jogging atlas retain their original hashes. [Exercise atlas](https://github.com/BitsTested/Mia/commit/e6fdc1fafb8bb77a200154e397ffed3921bfff62) · [Runtime review PR](https://github.com/BitsTested/Mia/pull/3)

The owner’s screenshots identified a rectangular thigh on the bike and indistinct shoulders and elbows during weight work. The anatomy revision uses rounded joint contours, with the gym shorts tapering with the thigh and a distinct elbow joint between the upper arm and forearm. The enlarged anatomy comparison records that revision for the rider and weight poses. [Anatomy before and after](visual-evidence/runtime-exercises/contact-closeups.png)

The road bike now has equal wheels on a common baseline, an aligned fork, and a chain between the rear hub and the open chainring. The front pedal moves down on the forward stroke and both wheels turn clockwise in the right-facing view. The top tube and drivetrain lie between MIA’s legs. The near leg hides the frame where they overlap, and the frame hides part of the far leg. Small shadows below the calf and along the far leg follow the illustration’s light. [Road-bike overlap before and after](visual-evidence/runtime-exercises/cycling/overlap-before-after.png)

## Exercise previews and individual frames

The PNG frames come from the same Tk frame renderer as the desktop avatar. The GIFs play those poses at the desktop frame interval. The road-bike comparison uses the previous bike at `703765c`. The other anatomy comparisons use `0b64783`. The squat and jogging folders retain their earlier reviews. The screenshots show both desktop views in a native 1280 × 720 test window with synthetic conversation data.

| Exercise | Individual PNGs | Contact sheet | Animated preview | Before and after | Native screenshot |
| --- | --- | --- | --- | --- | --- |
| Overhead triceps extension | [8 frames](visual-evidence/runtime-exercises/triceps/frames/) | [Contact sheet](visual-evidence/runtime-exercises/triceps/contact.png) | [GIF](visual-evidence/runtime-exercises/triceps/loop.gif) | [Comparison](visual-evidence/runtime-exercises/triceps/before-after.png) | [Desktop](visual-evidence/runtime-exercises/triceps/runtime.png) |
| Biceps curls | [8 frames](visual-evidence/runtime-exercises/curls/frames/) | [Contact sheet](visual-evidence/runtime-exercises/curls/contact.png) | [GIF](visual-evidence/runtime-exercises/curls/loop.gif) | [Comparison](visual-evidence/runtime-exercises/curls/before-after.png) | [Desktop](visual-evidence/runtime-exercises/curls/runtime.png) |
| Lateral raises | [8 frames](visual-evidence/runtime-exercises/lateral_raises/frames/) | [Contact sheet](visual-evidence/runtime-exercises/lateral_raises/contact.png) | [GIF](visual-evidence/runtime-exercises/lateral_raises/loop.gif) | [Comparison](visual-evidence/runtime-exercises/lateral_raises/before-after.png) | [Desktop](visual-evidence/runtime-exercises/lateral_raises/runtime.png) |
| Barbell squats | [8 frames](visual-evidence/runtime-exercises/squats/frames/) | [Contact sheet](visual-evidence/runtime-exercises/squats/contact.png) | [GIF](visual-evidence/runtime-exercises/squats/loop.gif) | [Comparison](visual-evidence/runtime-exercises/squats/before-after.png) | [Desktop](visual-evidence/runtime-exercises/squats/runtime.png) |
| Stationary cycling | [8 frames](visual-evidence/runtime-exercises/stationary_cycling/frames/) | [Contact sheet](visual-evidence/runtime-exercises/stationary_cycling/contact.png) | [GIF](visual-evidence/runtime-exercises/stationary_cycling/loop.gif) | [Comparison](visual-evidence/runtime-exercises/stationary_cycling/before-after.png) | [Desktop](visual-evidence/runtime-exercises/stationary_cycling/runtime.png) |
| Bicycle pedaling | [8 frames](visual-evidence/runtime-exercises/cycling/frames/) | [Contact sheet](visual-evidence/runtime-exercises/cycling/contact.png) | [GIF](visual-evidence/runtime-exercises/cycling/loop.gif) | [Comparison](visual-evidence/runtime-exercises/cycling/overlap-before-after.png) | [Front pedal](visual-evidence/runtime-exercises/cycling/runtime.png) · [Extended leg](visual-evidence/runtime-exercises/cycling/runtime-extension.png) |
| Previously reconciled jog | [8 frames](visual-evidence/runtime-exercises/jogging/frames/) | [Contact sheet](visual-evidence/runtime-exercises/jogging/contact.png) | [GIF](visual-evidence/runtime-exercises/jogging/loop.gif) | [Original source comparison](visual-evidence/runtime-exercises/jogging/before-after.png) | [Desktop](visual-evidence/runtime-exercises/jogging/runtime.png) |

## Pose repairs and contamination findings

| Exercise | Motion and contact | Sprite cleanup |
| --- | --- | --- |
| Triceps | Both upper arms stay overhead while the forearms follow the same backward arc. The bone lengths and distance between the fists remain fixed in the pose before projection. | Both plates stay visible. Hair occludes the rear part of the bar during the lowering phase and the face remains clear. |
| Curls | The shoulders and elbows stay registered as the forearms turn. The painted elbow crease and the narrowing at the wrist follow the bend. | The source had no confirmed neighboring fragments. The illustrated palms cover the handles throughout the curl. |
| Lateral raises | The resting pose comes from the approved illustration. The elbows keep a slight bend as the shoulders lift the weights. | The source had no confirmed neighboring fragments. The widest pose keeps both plates completely inside the cell. |
| Squats | The face, wrists, and loaded bar descend together as a rigid group. Both shoes stay planted through all eight poses. | The approved cleanup removes 168 neighboring pixels from source cells 53–56. The bent-knee donor now contributes only below its plates to avoid a second bar edge during descent. |
| Stationary cycling | The raised seat and bars fit the same rider as the road bike. Her hips stay seated as both knees flex and extend, with each shoe pitching around its pedal. | The approved cleanup removes 52 neighboring pixels from source cells 62–63. The earlier bar stub was removed from the trainer crop. |
| Bicycle pedaling | Fixed femur and shin lengths give a projected knee range of about 65–158° on the near side and 60–140° on the far side. The right-facing wheel and pedal rotation are registered together. | The frame is layered between the legs. Contact shadows add depth without adding opaque pixels to the edge of a limb. Both shoes remain registered to their pedals. |
| Jogging | The reviewed eight-beat loop continues to alternate support feet and show flight. | The approved source had no confirmed neighboring fragments in the jog cells. The previously reconciled runtime pixels are identical to the side-walk revision. |

All 48 exercise cells have one eight-connected silhouette, binary transparency, full equipment inside the cell, and at least two transparent pixels along every edge. Each category has eight distinct poses. The frame review covered grip and pedal contact, elbow and knee outlines, overlapping limbs, and the loop transition. The art builder produced byte-identical atlases with Pillow 11.1 and 13.0.

## Asset and integration

The exercise atlas is `assets/sprites/character/gym-exercises.png` with SHA-256 `05c727218e73a33ac6f245dd13093ec05b9be9fc34eb912973b42a0c5973494b`. Both desktop views use it for gym exercise frames after hash verification. The jogging frames come from `gym-runtime.png`. Automatic exercise playback remains in review pending Ally acceptance. The paired master-art pack is available for approved wardrobe exports. [Runtime atlas](../assets/sprites/character/gym-exercises.png) · [Replacement handoff](runtime-sprite-reconciliation.md#replacement-handoff)

The [canonical reference index](../assets/reference/README.md), the [owner’s illustrated reference discussion](https://github.com/BitsTested/Mia/commit/33561853345604c3509b5fcb31aa3a36b1b74e62#commitcomment-213130240), and the [visual specifications](visual-reconciliation.md) guided the work. The source atlas remains pinned to its approved hash. The clothed runtime work is available for integration review in PR #3.

## Verification and reproduction

The local run passed 167 Python, 30 artwork, and 11 JavaScript checks. The audit covered 2,514 source cells, the 84-cell motion atlas, and the 48-cell exercise atlas. The road checks caught the repeating spokes and missing occlusion in the earlier previews. They verify power-stroke direction, tire alignment, valve rotation, frame overlap, and the shadow under the near calf. The native test exercises both desktop views with synthetic conversation and voice fixtures. Installation validation and Ally art acceptance remain release gates. [Desktop workflow for this atlas](https://github.com/BitsTested/Mia/actions/runs/47249974577)

```sh
python tools/build_runtime_exercises.py /tmp/gym-exercises.png
python -m unittest discover -s tools -p test_runtime_art.py
python evaluate_animation_cells.py animation-audit
git show 703765c:assets/sprites/character/gym-exercises.png > /tmp/previous-gym-exercises.png
python tools/review_runtime_exercises.py exercise-review --previous-exercise-atlas /tmp/previous-gym-exercises.png
MIA_TEST_SCREENSHOTS=screenshots python evaluate_desktop.py
```
