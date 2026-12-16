# MIA age-35 master for approval

[Face and hair review, with Blender model and expressions video](naked-mode/face-and-hair-review/README.md)

## Base for nude 3D work

Use the [folded turnaround](naked-mode/anime-bed/folded-turnaround/README.md) for MIA’s nude 3D studies. The [manifest](naked-mode/base-3d.json) identifies the exact Blender file, scene, material and source revision. Preserve the rig and pose the character in a working copy. The 2D atlas and app remain unchanged.

[Illustrated turnaround](master-turnaround.png) · [Joint landmarks](joint-landmarks.png) · [Editable OpenRaster](master-turnaround.ora) · [Unclothed figure study](recovered/figure-study/unclothed-turnaround.png)

The fictional MIA's face, dark waves, warm tan palette, and athletic build come from the director's illustrated board. The five fitted views are a single illustration developed from that board, the silhouette reference, and the recovered standing and grooming sheet. Use the front and three-quarter front for the face and shoulder line, the side for torso depth and posture, and both rear views for back, hip, hamstring, and calf volumes.

The master artwork has five separate RGBA layers and a toggleable joint overlay. Each pose retains its source pixels, uses a 360 × 895 canvas and shares ground line y=873. The source figure heights range from 846 to 853 pixels. `landmarks.json` records source crop bounds and estimated 2D joints. The estimates are for visual alignment. The original board's printed body measurements remain provisional.

Keep near-black warm shadows and restrained highlights in the hair. Keep skin warm with a softer shadow side and dimensional muscle planes. The opaque fitting layer is charcoal with muted violet seams. Use the same joint locations and silhouette when fitting garments in a later approved stage.

The [pixel-art pose review](pose-qa/README.md) uses the unclothed figure reference for the standing, seated, and supine studies at five angles. It includes a shower-motion study, the polygonal reference, and a manifest of the motion timings, atlas cells, and deformation checks.

The [animation master specification](../../../docs/visual-reconciliation.md#animation-masters) defines the body-first workflow for both media. Approve the editable unclothed 2D drawings and the 3D body and rig here before using them for animation. Keep clothing and props on independent layers so each outfit follows the same body and frame registration.

[Neutral anatomy landmark and contour review](naked-mode/neutral-anatomy-review/README.md)

[Continuous head, rebuilt waves and adjustable gaze](naked-mode/integrated-head-review/README.md)

[Fitted head compared with the original face design](naked-mode/fitted-head-review/README.md)

[New face design and Blender likeness candidate](naked-mode/concept-face-direction/README.md)

[Portrait refinement and four-direction gym walk preview](naked-mode/portrait-refinement/README.md)

[Walking-sprite 3D likeness and standing angles](naked-mode/walking-likeness/README.md)

[Refined concept portrait, standing turnaround, and anatomy](naked-mode/concept-refinement/README.md)

[Concept-driven standing figure and 360° views](naked-mode/concept-360/README.md)

## Unclothed reference boards

- [Character anatomy and expressions](anatomy-boards/character/character-anatomy-board.png) brings together the five registered standing views and nine expressions from the owner’s illustrated board. The [editable OpenRaster](anatomy-boards/character/character-anatomy-board.ora) contains independent figure and expression layers.
- [Three-quarter portrait](anatomy-boards/portrait/mia-three-quarter-portrait.png) pairs the full neutral figure with an upper-body crop and skin swatches sampled from the source. The enlarged crop retains the soft detail of its 144 × 214 source.
- [Polygonal anatomy](anatomy-boards/technical/polygonal-reference-board.png) shows five neutral views of the existing mesh, front and rear mesh cages, and its posed armature. The [36-angle shading turntable](anatomy-boards/technical/shading-turntable.png) keeps pose, skin material, and studio lights fixed as the camera moves. The body retains its anatomical surface and pigment controls. The final polygonal head likeness and hair are pending.

The character and portrait boards are layouts of existing registered illustrations and figure renders. The technical plate uses the later pose-study body with its localized contour refinement. Visibility of individual contours varies with angle and body occlusion.

Rebuild the character and portrait boards with `python tools/build_mia_anatomy_board.py` and `python tools/build_mia_portrait_reference.py`. Rebuild the technical plate and turntable by opening `pose-qa/mia-pose-qa.blend` in Blender background mode and passing `--python tools/build_polygonal_reference.py -- OUTPUT --turntable`.

## Body atlas and raised-leg pose

The [2D master reference guide](anatomy-boards/drawn-2d/MIA-2D-master-guide.pdf) collects the native pixel redraws. It includes the profile views, contour and value studies, all 84 motion cells, the 20 shower frames, the raised-leg study, and one wardrobe layering proof. The cross-style pages compare the native drawings with the registered detailed figure and the editable polygonal body. The guide preserves the native image pixels.

The [native atlas](anatomy-boards/drawn-2d/atlas/mia-native-84.png) and [motion preview](anatomy-boards/drawn-2d/atlas/body-motion-review.gif) use the approved 2D sprites as the source for MIA’s face, hair, and poses. The body painters add anatomy and shading directly on the 112 × 176 pixel grid. The [form study](anatomy-boards/drawn-2d/atlas/mia-form-study.png) pairs the three-quarter and rear contours with their value and color passes. The [wardrobe proof](anatomy-boards/drawn-2d/atlas/mia-wardrobe-proof.png) shows the bare base, transparent gym outfit layer, and composite of the same pose.

The [native shower animation](anatomy-boards/drawn-2d/shower/shower-preview.gif) uses separate room, actor, and water layers. The [native raised-leg scene](anatomy-boards/drawn-2d/raised/raised-native.png) uses the reclining pose as a drawing guide and keeps the figure and mattress editable in [OpenRaster](anatomy-boards/drawn-2d/raised/raised-editable.ora).

Rebuild the atlas with `python tools/build_mia_native_review.py`, the shower with `python tools/mia_drawn_shower.py`, and the master PDF with `python tools/build_mia_2d_guide.py`. The PDF builder uses Pillow and ReportLab. Use `python tools/mia_drawn_raised.py assets/reference/mia-baseline/anatomy-boards/drawn-2d/raised` to rebuild the raised-leg drawing.

### Earlier render studies

The [84-frame Gen 3-inspired reference sheet](anatomy-boards/body-atlas/review-84.png) and [motion preview](anatomy-boards/body-atlas/body-motion-review.gif) follow the approved source slot order. The [transparent body atlas](anatomy-boards/body-atlas/body-84.png) uses MIA’s existing rig for 41 pose-and-view renders. It registers the original pixel portraits and mouth variants against the nude figure and uses colors from the approved atlas. [Equipment](anatomy-boards/body-atlas/equipment-84.png) is a separate aligned layer. The [manifest](anatomy-boards/body-atlas/atlas-manifest.json) records the renderer source hash, pose assignments, bounds, and grip and pedal anchors. The body and gear are reconstructed review artwork. The approved runtime atlas and outfit routing are preserved. All 84 body cells have one connected silhouette and at least two pixels of edge clearance.

The [supported raised-leg reference](anatomy-boards/reclined/raised/reclined-reference-board.png) uses the same pose for the original polygonal model and the Gen 3-inspired export. Both knees have approximately four degrees of flexion and both ankles are 0.634 m above the head. [Editable Blender scene](anatomy-boards/reclined/raised/mia-raised-leg.blend) · [448 × 704 pixels](anatomy-boards/reclined/raised/reclined-detail.png) · [112 × 176 pixels](anatomy-boards/reclined/raised/reclined-logical.png). The 3D head remains the base mesh. The registered illustrated portrait provides likeness in the pixel views. Lighting, viewing angle and body occlusion govern which anatomical features are visible.

The [lateral oblique board](anatomy-boards/reclined/raised/oblique/reclined-reference-board.png) shows the same pose under a camera angle that reveals more of the anterior pelvic contour. Most posterior landmarks remain occluded. The oblique 3D and pixel studies both use the base-mesh head.

Rebuild the 84-frame atlas by rendering the [pose-study rig](pose-qa/mia-pose-qa.blend) in Blender background mode with `--python tools/render_gba_body_review.py -- RAW_DIRECTORY`. Then run `python tools/build_gba_body_review.py RAW_DIRECTORY OUTPUT`. Rebuild the raised-leg reference from that same rig with `--python tools/build_mia_reclined_reference.py -- OUTPUT --pose raised --save-scene OUTPUT/mia-raised-leg.blend`. Use `--pose raised --raised-oblique` and the oblique directory for the alternate view.

## Original material recovered

- [Original age-35 board](source/mia-baseline-age35.png) and [owner silhouette sheet](source/owner-silhouette-turnaround.jpg) preserve the bytes from the latest reference comment. The JPEG's checkerboard is part of the image.
- [Original illustrated standing and grooming source](recovered/illustrated-model-and-grooming.png), [alternate poses](recovered/illustrated-standing-and-grooming-study.png), [garment and towel gesture art](recovered/illustrated-garment-and-towel-study.png), and [standing and grooming cutouts](recovered/poses/) preserve the earlier illustrated work.
- [Recovered Blender source](recovered/articulation-study.blend) is the original editable articulation study with 13,380 vertices and 163 bones. The [editable athletic study](recovered/figure-study/editable-athletic-study.blend) has reversible shape keys for athletic proportions and local anatomical contours. The five standing views composite the [new head turnaround](source/mia-head-turnaround.png) over that rig. The head sheet was developed from MIA’s existing illustrated references and uses more naturalistic proportions and lighting. The head sheet is a 2D layer registered to each rendered view, separate from the 3D head mesh. [MakeHuman assets and license](recovered/MakeHuman-CC0.md)
- [Earlier reach and grooming contact sheet](recovered/figure-study/recovered-grooming-contact-sheet.png) preserves four reach frames and eight grooming frames from the earlier rig. This is study material. The five new standing views update the anatomy for visual approval.
- [Original 84-frame atlas review](review/84-approved-frames.png) is the cleaned structural audit contact sheet. The tracked source atlas is byte-for-byte identical to the branch base. The exact source for the separately referenced eight-wardrobe-pose sheet was not found in the workspace or latest attachment entries. The existing extraction instructions and assets remain in place.

## Reproduce and verify

Run `python tools/build_master_reference.py` with Pillow 10.1+ to rebuild the five pose PNGs, review plates, ORA and landmarks JSON. `tools/render_recovered_turnaround.py` takes an existing Blender scene and an output directory after `--`. Pass `--save-study OUTPUT.blend` when starting with the original articulation scene to create the reversible athletic shape change. Open that result with Blender and run `--python tools/refine_figure_surface.py -- REFINED.blend` to add the local surface layers. Render the refined scene for the five standing views. `tools/recover_figure_study.py` takes the standing render directory, the recovered [original gesture renders](recovered/rig-renders/), and an output directory.

The standing study uses graded areola pigment with soft edges and a slightly deeper nipple tone. The Blender material's **Body contour definition** control adjusts the tonal shading of the shoulders, abdomen, back, and thighs. The labial contours use a local shape key and a packed relief and pigment texture attached to the rig's rest coordinates. The fine relief is surface shading on the existing mesh. The illustration guide and earlier grooming renders have their own review history.

Blender 4.3.2 verified identical topology, existing shape keys, skin weights, all 163 bones, and the earlier labial relief. The five standing PNGs use the original camera placements. The portrait compositor aligns the jaw and crown, grades exposed facial skin against the same view’s rendered skin in Oklab, and blends the lower neck separately. The body renders are the reference for both color corrections. The recovered grooming images reproducibly match their earlier exports.

Run `python -m unittest discover -s tools -p test_recover_figure_study.py` to check that an upper-neck shadow does not darken the face or lower neckline, and that the rear hair-only view keeps its original colors. The reviewed standing composites retain their exact alpha channels and body pixels outside the portrait.

Linux Python 3.12 passed 164 unit checks, 11 JavaScript checks, and the native Tk smoke suite with a synthetic speech/model fixture. The atlas audit inspected 2,514 nonempty cells across 16 atlases. [Current branch native desktop](review/native-desktop-baseline.png) and [recovered earlier shower prototype](review/recovered-prototype-shower.png) identify different builds. The approval artwork lives under reference assets. Windows hardware verification and live shower integration follow visual approval.

Source review included the original concept and both illustrated attachments. The earlier third-party photographs are outside this asset library. [Original reference discussion](https://github.com/BitsTested/Mia/commit/33561853345604c3509b5fcb31aa3a36b1b74e62#commitcomment-213130240) · [MakeHuman source revision](https://github.com/makehumancommunity/makehuman/tree/a8bc2d54ff0ac92e78ff71431b1023eda42bf482)
