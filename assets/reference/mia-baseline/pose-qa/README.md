# MIA motion and pose review

[Pixel-art motion GIF](pixel-motion-preview.gif) · [Five-angle lossless animation](pixel-motion-all-views.png) · [Shower-motion GIF](shower-motion-preview.gif) · [Frame manifest](pose-manifest.json)

## Pixel-art reference

The unclothed standing open stance, seated pose, and face-up resting pose each have twelve rendered motion frames from five fixed angles. The reclined cameras orbit relative to the body, so the rear view is a structural underside view. The studio, bench, and mat appear only in the previews. Each group uses the same original fictional body, illustrated portrait, warm skin grade, and shaded surface.

The GIF shows the three poses from the front. The lossless APNG shows all five angles together and retains the original timing and colors. The transparent detail atlases under [atlases](atlases/) use 448 × 704 pixels per cell, sampled directly from the body render and registered portrait. The shared pixel treatment reduces render grain and uses a restrained inner outline and consistent palette across the face and body. The same poses have 112 × 176 logical cells and 224 × 352 playback cells. The manifest gives the frame rectangles and playback durations for each view.

The separate shower study has twenty frames at 90 ms per frame. The figure, tile, valve and water share one 112 × 176 pixel grid enlarged 2× for playback. MIA reaches toward the valve, raises both hands to wash her hair, returns to the valve, and lowers her arms again. Two frames reuse the actor position at the valve. The water state differentiates the complete frames. The full bathroom sequence still needs entry, private changing, and towel-drying transitions.

The shower color pass uses the approved gym atlas colors for bounded warm skin clusters, brown hair, and plum ink. The tile and fixture artwork share the native pixel grid and muted palette. The same actor treatment applies to the logical and detail atlas exports. The alpha and pose data, fixture contact, and frame delays are preserved.

## Polygonal reference

[Five-angle contact sheet](3d-pose-contact-sheet.png) · [Individual renders](views/) · [Editable Blender scene](mia-pose-qa.blend)

The original 13,380-vertex body and 163-bone rig drive the stills and motion. The Blender scene exposes standing, seated, and supine at frames 1, 31, and 61. A reversible contour key adds localized vulvar and anal definition to the existing closed surface. A packed texture keeps the local shading and relief attached to the body through posing. The same bare-skin material drives the polygonal renders and pixel bakes. The frame angle and natural occlusion determine which landmarks are visible. The polygonal sheet shows the mesh and its existing head. The illustrated portrait is in the 2D path. Polygonal hair and the final 3D likeness are still pending.

## Approved 84-frame source

The [approved frame index](approved-84-index.json) registers each existing illustrated cell by clip, subframe, source rectangle, silhouette bounds, and compatible repeat. It also records the mouth-only change boxes across the four speaking shapes. The approved atlas contains 56 unique full cells and 41 distinct crops below the face band. Use those relationships to keep body layers aligned with the approved movements and their wardrobe overlays.

The checked-in atlas is a flattened indexed PNG. Its hidden skin and garment layers are unavailable. The 84 unclothed redraws are pending. The current standing, seated, supine, and shower studies use their own frame sets.

## Verification

All 200 detail cells and 200 logical cells passed transparency, clipping, and disconnected-pixel checks. The 15 polygonal stills are unclipped. The three pose checks and 56 motion-phase checks found zero regional underarm or pelvic intersections. Reopening the Blender scene verified the exact source topology, skin weights, 163 bones, prior keys, and earlier packed relief. Matched renders verified localized surface shading changes where the geometry is visible.

A controlled comparison with the new contour and shading enabled and disabled used identical cameras, lighting and palettes. At 448 × 704, the projected landmark region changed by at least four levels in one RGB channel in 75 pixels for standing front, seven for standing rear, 74 for seated three-quarter front, and 17 for the reclined open pose from three-quarter rear. At the 112 × 176 scale, those same changes affected four, zero, one, and one pixels. Use the full-resolution source to review subtle anatomy and the logical cells to review motion.

Linux Python 3.12 passed 164 runtime tests and 12 art-pipeline tests. JavaScript passed 11 checks. Native Tk passed the synthetic voice and model smoke suite, updater rollback, and layouts at 125% and 150% scaling. The runtime atlas audit covered 2,514 cells across 16 atlases. The review assets await visual approval before runtime integration. Windows hardware acceptance is pending.

## Reproduce

Run from the repository root with Blender 4.3 and Python with Pillow and NumPy.

```bash
blender -b assets/reference/mia-baseline/recovered/figure-study/editable-athletic-study.blend \
  --python-exit-code 1 --python tools/render_pose_qa.py -- build/pose-render
python tools/build_pose_qa.py build/pose-render build/pose-art
python -m unittest discover -s tools -p 'test_*pose_qa.py'
python tools/index_approved_gba.py build/pose-art/approved-84-index.json
```

The renderer writes the high-detail source frames, camera registrations, and editable pose scene. Pass `--audit-only` after the output directory to run the joint and framing checks without rendering. The baker registers the portrait, crops and aligns the frames, and assembles the transparent atlases and review animations.
