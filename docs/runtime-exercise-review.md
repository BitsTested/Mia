# MIA runtime exercise artwork

The default gym outfit has 48 new 112 × 176 frames in six eight-beat exercise loops. The new atlas uses MIA’s original illustrated gym pixels for her face, hair, outfit, limbs, and shoes. It preserves the 84-frame illustrated source and the reconciled walking and jogging atlas. [Exercise repair commit](https://github.com/BitsTested/Mia/commit/5241819) · [Runtime review PR](https://github.com/BitsTested/Mia/pull/3)

## Exercise previews and individual frames

The PNG frames come from the same Tk frame renderer as the desktop avatar. The GIFs play those poses at the desktop frame interval. The before-and-after sheets compare the actual earlier runtime source for each clip. The screenshots show both desktop views in a native 1280 × 720 test window with synthetic conversation data.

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
| Triceps | The elbows stay above the shoulders while both wrists carry a single short bar overhead and behind the head. The hair masks the bar as it passes behind it. | The earlier gym cells had internal bounds and a connected silhouette. The bar crossed the face as part of that drawing. The revised arm and hardware layers organize the occlusion at the correct depth. |
| Curls | The upper arms stay down and the illustrated dumbbells follow the wrists as the forearms flex around the elbows. | The graded source had no confirmed neighboring fragments in these cells. The new arm and grip crops keep their outlines together through the full range. |
| Lateral raises | The hands rise to shoulder height with a soft elbow bend and shorter projected reach on the far side. | The original source cells had no confirmed neighboring fragments. An early revised reach touched the right edge. The far-side arm was registered to keep the entire plate inside the cell. |
| Squats | Eight descent and ascent poses carry the bar with both grips. The visible sole pixels stay fixed while the hips lower and knees flex. | The approved cleanup removes 168 neighboring pixels from source cells 53–56 before those illustrations are sampled. |
| Stationary cycling | The training-bike chassis, saddle, and hand contact stay registered. The feet follow opposite pedals through a full revolution. | The approved cleanup removes 52 neighboring pixels from source cells 62–63. The review pack uses a clean machine crop and independently isolates the animated rider legs. |
| Bicycle pedaling | The same illustrated seated MIA rides a two-wheel frame with a saddle, fork, and turning wheels. Both feet track the crank. | The earlier procedural bike sometimes displayed a separate shadow under its wheels. The rebuilt wheel and frame layers connect at the axles and stay inside the canvas. |
| Jogging | The reviewed eight-beat loop continues to alternate support feet and show flight. | The approved source had no confirmed neighboring fragments in the jog cells. The previously reconciled runtime pixels are identical to the side-walk revision. |

All 48 new exercise cells have one eight-connected silhouette, binary transparency, full equipment inside the cell, at least two transparent pixels along every edge, and eight distinct poses per category. The review included the final alpha contours and the enlarged contact and equipment views. The art builder produced identical atlas pixels with Pillow 11.1 and 13.0.

## Asset and integration

The exercise atlas is `assets/sprites/character/gym-exercises.png` with SHA-256 `fd9adccf8035c9311e379348416c976d8198d15228d54dc34e57f31a7f89b96e`. Both desktop views use it for gym exercise frames after hash verification. The jogging frames come from `gym-runtime.png`. The normal activity picker follows the owner’s existing review gate for exercises. Other outfits keep their own artwork, and the paired master-art pack remains available for approved wardrobe exports. [Runtime atlas](../assets/sprites/character/gym-exercises.png) · [Replacement handoff](runtime-sprite-reconciliation.md#replacement-handoff)

The [canonical reference index](../assets/reference/README.md), the [owner’s illustrated reference discussion](https://github.com/BitsTested/Mia/commit/33561853345604c3509b5fcb31aa3a36b1b74e62#commitcomment-213130240), and the [visual specifications](visual-reconciliation.md) guided the work. The source atlas remains pinned to its approved hash. The clothed runtime work is available for integration review in PR #3.

## Verification and reproduction

The development candidate passed 167 Python checks, 23 art-tool checks, 11 JavaScript core checks, and the Linux Python 3.12 native desktop smoke test. The full audit checked 2,514 source cells, the 84-cell motion atlas, and the 48-cell exercise atlas. The native test drives the real avatar and full-body view through each displayed exercise pose. Installation validation and Ally art acceptance remain release gates. [GitHub desktop regression](https://github.com/BitsTested/Mia/actions/runs/47239360142)

```sh
python tools/build_runtime_exercises.py /tmp/gym-exercises.png
python -m unittest discover -s tools -p test_runtime_art.py
python evaluate_animation_cells.py animation-audit
python tools/review_runtime_exercises.py exercise-review
MIA_TEST_SCREENSHOTS=screenshots python evaluate_desktop.py
```
