# MIA runtime exercise artwork

The default gym outfit has six eight-frame exercise loops at 112 × 176. This anatomy pass revises 40 frames across both cycling clips, overhead triceps, curls, and lateral raises. MIA’s face, hair, outfit palette, and shoe artwork come from the approved gym illustrations. The 84-frame illustrated source and the reconciled walking and jogging atlas retain their original hashes. [Exercise atlas](https://github.com/BitsTested/Mia/commit/53310b3a1627ebdd0235409d9d056a5a2a18aa67) · [Runtime review PR](https://github.com/BitsTested/Mia/pull/3)

The owner’s screenshots identified a rectangular thigh on the bike and indistinct shoulders and elbows during weight work. The new illustrations use rounded joint contours, with the gym shorts tapering with the thigh and a distinct elbow joint between the upper arm and forearm. The enlarged comparison shows the bike at two points in the stroke, the top and bottom of the triceps extension, and the lateral raise at rest. [Enlarged before and after](visual-evidence/runtime-exercises/contact-closeups.png)

## Exercise previews and individual frames

The PNG frames come from the same Tk frame renderer as the desktop avatar. The GIFs play those poses at the desktop frame interval. The revised clips compare against the previous previews at `0b64783`. The squat and jogging folders retain their earlier reviews. The screenshots show both desktop views in a native 1280 × 720 test window with synthetic conversation data.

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
| Triceps | Both upper arms stay overhead while the forearms follow the same backward arc. The bone lengths and distance between the fists remain fixed in the pose before projection. | Both plates stay visible. Hair occludes the rear part of the bar during the lowering phase and the face remains clear. |
| Curls | The shoulders and elbows stay registered as the forearms turn. The painted elbow crease and the narrowing at the wrist follow the bend. | The source had no confirmed neighboring fragments. The illustrated palms cover the handles throughout the curl. |
| Lateral raises | The resting pose comes from the approved illustration. The elbows keep a slight bend as the shoulders lift the weights. | The source had no confirmed neighboring fragments. The widest pose keeps both plates completely inside the cell. |
| Squats | The face, wrists, and loaded bar descend together as a rigid group. Both shoes stay planted through all eight poses. | The approved cleanup removes 168 neighboring pixels from source cells 53–56. The bent-knee donor now contributes only below its plates to avoid a second bar edge during descent. |
| Stationary cycling | The raised seat and bars fit the same rider as the road bike. Her hips stay seated as both knees flex and extend, with each shoe pitching around its pedal. | The approved cleanup removes 52 neighboring pixels from source cells 62–63. The earlier bar stub was removed from the trainer crop. |
| Bicycle pedaling | The femur and shin lengths stay fixed. Across the pedal stroke the projected knee angles span about 65–158° on the near side and 60–140° on the far side. The crouch opens out at the bottom of the stroke. | The painted thigh, knee, and calf exclude hardware pixels. The far pedal can pass behind the near leg while its contact remains registered to its shoe. |
| Jogging | The reviewed eight-beat loop continues to alternate support feet and show flight. | The approved source had no confirmed neighboring fragments in the jog cells. The previously reconciled runtime pixels are identical to the side-walk revision. |

All 48 exercise cells have one eight-connected silhouette, binary transparency, full equipment inside the cell, and at least two transparent pixels along every edge. Each category has eight distinct poses. The frame review covered grip and pedal contact, elbow and knee outlines, overlapping limbs, and the loop transition. The art builder produced byte-identical atlases with Pillow 11.1 and 13.0.

## Asset and integration

The exercise atlas is `assets/sprites/character/gym-exercises.png` with SHA-256 `0c5fdaea4efa4b4d1130b7b78144cc44109fb5a8b61e8e871f96eb73c6641122`. Both desktop views use it for gym exercise frames after hash verification. The jogging frames come from `gym-runtime.png`. Automatic exercise playback remains in review pending Ally acceptance. The paired master-art pack is available for approved wardrobe exports. [Runtime atlas](../assets/sprites/character/gym-exercises.png) · [Replacement handoff](runtime-sprite-reconciliation.md#replacement-handoff)

The [canonical reference index](../assets/reference/README.md), the [owner’s illustrated reference discussion](https://github.com/BitsTested/Mia/commit/33561853345604c3509b5fcb31aa3a36b1b74e62#commitcomment-213130240), and the [visual specifications](visual-reconciliation.md) guided the work. The source atlas remains pinned to its approved hash. The clothed runtime work is available for integration review in PR #3.

## Verification and reproduction

The local run passed 167 Python, 28 artwork, and 11 JavaScript checks. The audit covered 2,514 source cells, the 84-cell motion atlas, and the 48-cell exercise atlas. New checks cover knee travel, fixed limb lengths, the distance between the triceps grips, and the hand-painted resting shoulders in the lateral raise. The resting-pose comparison reproduces the drift in the previous atlas. The native test exercises both desktop views with synthetic conversation and voice fixtures. Installation validation and Ally art acceptance remain release gates. [Desktop workflow for this atlas](https://github.com/BitsTested/Mia/actions/runs/47247780994)

```sh
python tools/build_runtime_exercises.py /tmp/gym-exercises.png
python -m unittest discover -s tools -p test_runtime_art.py
python evaluate_animation_cells.py animation-audit
git show 0b64783:assets/sprites/character/gym-exercises.png > /tmp/previous-gym-exercises.png
python tools/review_runtime_exercises.py exercise-review --previous-exercise-atlas /tmp/previous-gym-exercises.png
MIA_TEST_SCREENSHOTS=screenshots python evaluate_desktop.py
```
