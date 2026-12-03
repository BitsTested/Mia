# MIA pose and pixel-art review

[Five-view pose contact sheet](3d-pose-contact-sheet.png) · [Pixel motion preview](pixel-motion-preview.gif) · [Editable Blender pose rig](mia-pose-qa.blend) · [Pose and frame manifest](pose-manifest.json)

The pose reference uses the fictional age-35 MIA, her existing rig, and the established portrait. The three original studies cover a standing open stance, a supported seating posture, and a face-up resting posture. Each uses the five existing turnaround angles. The supine images show a body-relative orbit, so the rear view is a structural underside view. Individual transparent studies are in [views](views/).

The Blender file exposes standing, seated, and supine at frames 1, 31, and 61. **Warm body tan** grades the same skin material across all three poses. The fitted outfit material switches in only for the 2D movement exports. Each study uses the existing vulvar surface and editable relief. A small reversible contour key defines the underarm folds and posterior landmark on the same closed mesh. The approved head remains a calibrated portrait layer in the rendered images. The editable rig has its existing head mesh.

## Cross-platform reference

The Blender rig is the source for both variants. The short pixel-art loops use sampled joint motion, the same portrait and tan, one shared color palette, and one pixel scale. The frames are transparent 112 × 176 PNGs with the timing and order recorded in the manifest. The preview includes the studio floor, bench, and mat as presentation backgrounds. The transparent pose and motion frames are reference assets for visual review.

## Verification

The pose renderer checks frame clearance, existing bone lengths, and nonadjacent triangle intersections in the evaluated underarm and pelvic cage at the three inspection poses. All three returned zero overlapping triangle pairs in those regions. This is a static regional deformation check. All 15 reference PNGs have connected, unclipped silhouettes. Each pixel loop has six frames with four distinct poses. The reopened Blender scene matched the baseline mesh, skin weights, all 163 bones, earlier shape keys, and packed labial relief.

Linux Python 3.12 passed 164 runtime unit tests, 11 JavaScript checks, and the native Tk smoke suite with synthetic voice and model fixtures at 125% and 150% scaling. The existing atlas audit covered 2,514 nonempty cells across 16 atlases. Windows and handheld acceptance follow the visual approval process.

## Reproduce

From the repository root, run the Blender script on [the approved athletic study](../recovered/figure-study/editable-athletic-study.blend).

```bash
blender -b assets/reference/mia-baseline/recovered/figure-study/editable-athletic-study.blend \
  --python-exit-code 1 --python tools/render_pose_qa.py -- build/pose-render
python tools/build_pose_qa.py build/pose-render build/pose-art
```

The first command produces the editable scene, source renders, and camera registrations. The second uses Pillow and NumPy to compose the existing head, produce the contact sheet, and bake the pixel-art cells. Run `python -m unittest discover -s tools -p test_build_pose_qa.py` to check common sprite scale and motion alignment.
