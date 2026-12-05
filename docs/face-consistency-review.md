# MIA face consistency — review only
Owner request: match shoulder raises, biceps curls and triceps to the original standing/exercise character. The original curl face from the verified registered exercise atlas is the donor. The inner facial polygon was registered per frame against the existing arm artwork; pixels outside it and all alpha values remain exactly unchanged. This is a face-only candidate, not a body/palette reconciliation or a production replacement. The original standing, speaking, walking, cycling and squat assets remain unchanged. Rear/profile angles must not be replaced with a front-facing face.

- 24 candidate cells, 8 each for curls, triceps and lateral raises, 112x176.
- 6,369 changed RGB pixels; zero alpha differences; no new silhouettes or movement timing.
- Alignment by local color-distance search, with one-pixel boundary blend. Triceps has higher alignment error than curls/raises; review overhead occlusion and facial seams carefully.
- Representative preview: first two cells master standing and original curl; then before/after pairs, with triceps pair wrapping to row two.
- Full sheet: alternating before/after rows for curls, triceps and lateral raises.
- This is a visually inspected candidate, not an owner-approved or installed update. QA checks structural preservation, not subjective likeness. No claims of full cross-animation consistency yet; existing issue #11 remains open for side-walk/cycling palette, scale, ready icon and remaining face views.
- Reproduce validation: `python tools/qa_face_consistency.py` (Pillow). Generates all-active-animations-review.png; current registered front is the published 0.8.2 front, not the separately staged original restoration. 
