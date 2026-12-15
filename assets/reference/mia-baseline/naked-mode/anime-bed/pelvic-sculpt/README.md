# Mia’s external pelvic sculpt

This review applies the external anatomy directly to Mia’s rigged Blender body. It adds separate recessed forms for the vaginal opening and anus, with asymmetric labial folds and a continuous perineum. The anime color scene shades the same geometry and suppresses stray ink strokes inside the edited area.

![Folded clay detail](folded-clay-detail.png)

- [Full folded clay pose](folded-clay.png)
- [Standing clay detail](standing-clay-detail.png)
- [Folded anime color detail](folded-color-detail.png)
- [Editable Blender model](mia-pelvic-sculpt.blend)

The source is the preceding [anatomic correction](../anatomic-correction/README.md) at commit `066281f`. The new surface relief uses the rest-space coordinates shared by the standing and folded scenes. The height and color maps are packed into the Blender file. Subdivision level 3 resolves the smaller folds for this review. The vaginal opening and anus are external surface recesses on a continuous mesh.

Blender 4.3.2 verification compared both rigs and the base mesh against the prior file. The sculpt moved 3,035 evaluated vertices in each pose with a peak shift of 6.83 mm. Model and renders are on the review branch for visual approval. Naked mode remains inactive.
