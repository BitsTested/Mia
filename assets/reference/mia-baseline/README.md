# MIA age-35 master for approval

[Illustrated turnaround](master-turnaround.png) · [Joint landmarks](joint-landmarks.png) · [Editable OpenRaster](master-turnaround.ora) · [Unclothed figure study](recovered/figure-study/unclothed-turnaround.png)

The fictional MIA's face, dark waves, warm tan palette, and athletic build come from the director's illustrated board. The five fitted views are a single illustration developed from that board, the silhouette reference, and the recovered standing and grooming sheet. Use the front and three-quarter front for the face and shoulder line, the side for torso depth and posture, and both rear views for back, hip, hamstring, and calf volumes.

The master artwork has five separate RGBA layers and a toggleable joint overlay. Each pose retains its source pixels, uses a 360 × 895 canvas and shares ground line y=873. The source figure heights range from 846 to 853 pixels. `landmarks.json` records source crop bounds and estimated 2D joints. The estimates are for visual alignment. The original board's printed body measurements remain provisional.

Keep near-black warm shadows and restrained highlights in the hair. Keep skin warm with a softer shadow side and dimensional muscle planes. The opaque fitting layer is charcoal with muted violet seams. Use the same joint locations and silhouette when fitting garments in a later approved stage.

## Original material recovered

- [Original age-35 board](source/mia-baseline-age35.png) and [owner silhouette sheet](source/owner-silhouette-turnaround.jpg) preserve the bytes from the latest reference comment. The JPEG's checkerboard is part of the image.
- [Original illustrated standing and grooming source](recovered/illustrated-model-and-grooming.png), [alternate poses](recovered/illustrated-standing-and-grooming-study.png), [garment and towel gesture art](recovered/illustrated-garment-and-towel-study.png), and [standing and grooming cutouts](recovered/poses/) preserve the earlier illustrated work.
- [Recovered Blender source](recovered/articulation-study.blend) is the original editable articulation study with 13,380 vertices and 163 bones. The [editable athletic study](recovered/figure-study/editable-athletic-study.blend) has reversible shape keys for athletic proportions and local anatomical contours. The unclothed views use this rig and the recovered fictional illustrated face and hair. The underlying mesh and artwork are separate sources with remaining style differences. [MakeHuman assets and license](recovered/MakeHuman-CC0.md)
- [Earlier reach and grooming contact sheet](recovered/figure-study/recovered-grooming-contact-sheet.png) preserves four reach frames and eight grooming frames from the earlier rig. This is study material. The five new standing views update the anatomy for visual approval.
- [Original 84-frame atlas review](review/84-approved-frames.png) is the cleaned structural audit contact sheet. The tracked source atlas is byte-for-byte identical to the branch base. The exact source for the separately referenced eight-wardrobe-pose sheet was not found in the workspace or latest attachment entries. The existing extraction instructions and assets remain in place.

## Reproduce and verify

Run `python tools/build_master_reference.py` with Pillow 10.1+ to rebuild the five pose PNGs, review plates, ORA and landmarks JSON. `tools/render_recovered_turnaround.py` takes an existing Blender scene and an output directory after `--`. Pass `--save-study OUTPUT.blend` when starting with the original articulation scene to create the reversible athletic shape change. Open that result with Blender and run `--python tools/refine_figure_surface.py -- REFINED.blend` to add the local surface layers. Render the refined scene for the five standing views. `tools/recover_figure_study.py` takes the standing render directory, the recovered [original gesture renders](recovered/rig-renders/), and an output directory.

The standing study uses graded areola pigment with soft edges and slightly uneven contours. The labial contours use a local shape key and a packed relief and pigment texture attached to the rig's rest coordinates. The fine relief is surface shading on the existing mesh. The illustration guide and earlier grooming renders have their own review history.

Blender 4.3.2 verified identical topology, base and athletic shape keys, skin weights and all 163 bones. The five standing PNGs were rendered again with the updated study and the original camera placements.

Linux Python 3.12 passed 164 unit checks, 11 JavaScript checks, and the native Tk smoke suite with a synthetic speech/model fixture. The atlas audit inspected 2,514 nonempty cells across 16 atlases. [Current branch native desktop](review/native-desktop-baseline.png) and [recovered earlier shower prototype](review/recovered-prototype-shower.png) identify different builds. The approval artwork lives under reference assets. Windows hardware verification and live shower integration follow visual approval.

Source review included the original concept and both illustrated attachments. The earlier third-party photographs are outside this asset library. [Original reference discussion](https://github.com/BitsTested/Mia/commit/33561853345604c3509b5fcb31aa3a36b1b74e62#commitcomment-213130240) · [MakeHuman source revision](https://github.com/makehumancommunity/makehuman/tree/a8bc2d54ff0ac92e78ff71431b1023eda42bf482)
