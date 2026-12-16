# MIA fitted head review

The [integrated head review](../integrated-head-review/README.md) carries this likeness onto the continuous body mesh and adds the new waves and gaze control.

[Open the full-size comparison](concept-and-blender.jpg)

![MIA concept and fitted Blender head shown from the front, three-quarter, and profile](concept-and-blender.jpg)

[Front render](front.png) · [Three-quarter render](three-quarter.png) · [Profile render](profile.png) · [Editable Blender file](mia-fitted-head.blend)

The [original MIA face design](../concept-face-direction/face-design.png) supplies the brow, eye, nose, mouth, and jaw landmarks. All three Blender renders use the same fitted facial surface. Its texture uses the concept portraits registered to the mesh, so the expression and gaze are fixed in this review model. The sculpted hair and neck use the existing character as their base.

The scene opens on **Mia · Concept turnaround**. **Mia · face fitted to three concept views** is the editable head surface. **Mia · seating for fitted head** is the reversible shape key on the existing body. MIA’s face still needs expression controls and a closer match to the loose waves in the concept before animation review.

The facial triangle layout comes from the [MediaPipe canonical face model](https://github.com/google-ai-edge/mediapipe/blob/master/mediapipe/modules/face_geometry/data/canonical_face_model.obj). The fitted vertex positions and packed textures use MIA’s original design. [MediaPipe license](MediaPipe-Apache-2.0.txt)
