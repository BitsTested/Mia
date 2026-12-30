# MIA 0.9.2 | Grounded walking validation

Application `007d00455f5ba1b4a51df50a06fea55c0922ebc4` on `integration/mia-092-application`. The baseline is the immediately preceding targeted correction at `e8ddab85e0ec7d70585f75f17b67ce8c795e2a3a`.

## What changed

- The previous front joined changing upper chest artwork to the head and shoulders. The replacement takes the complete 0.8.4-approved front upper body, including the original neckline and bodice, and anchors the leg transition underneath the painted shorts. The arm movement is local to the forearms. The authoring check equals the approved chest region byte for byte in all 20 foreground frames after offset registration. [Enlarged comparison](evidence/092-1ec/grounded-walk/front-bodice-comparison.png)
- The prior side silhouettes moved between poses with inconsistent body shape and shoe height. The new authoring tracks each shoe separately through 60% stance and 40% swing, with the legs half a cycle apart and the arms moving in opposition. It constrains the limbs to a traced hip, knee and ankle with a fixed pivot and keeps the torso on a single original directional model. Each rendered side phase has a visible lowest sole on the same native row. The pelvis and both feet are placed consistently through heel strike, plant and toe-off. The second source commit corrects a shift found when comparing head positions. The final median face centers are within approximately half a native pixel of the previous preview placement.
- Every rear reference, decoded cell hash, display interval and rendered GIF byte matches the approved rear. GIF SHA-256 `d6815f434c119824d49c8237dd99ffdfc3258be17515e93c956c8104d53c4d82`. The preview captures still use native 112 × 176 cells. The cycles remain 20/18/20/20 phases and 1.200 s in each direction. The original 40 walking frames and 44 exercise frames remain in their approved atlas.
- A generated motion-reference experiment repeated phases and changed artistic details. Pixel-traced trials that opened a gap in the leg or roughened the garment were also rejected. The integrated preview uses the original artwork and the manually placed anchors. No generated reference pixels are in the atlas. The real remaining artistic limitations are a slightly stiff side passing and arm action and the right heel-angle change at the wrap. [Native frames and captures](092_GROUNDED_WALK_HANDOFF.md)

## Comparable visual measurements

These measurements locate transitions for visual review. A small raster delta can still include an obvious wrist or shoe change.

| Direction | Changed pixels at wrap, prior → current | Peak adjacent change, prior → current | Lowest visible pixel y, prior → current |
|---|---:|---:|---:|
| Front | 1,064 → 401 | 2,456 → 1,703 | 168–171 → 168–171 |
| Rear | 808 → 808 | 2,628 → 2,628 | 169–171 → 169–171 |
| Left | 1,879 → 1,265 | 2,708 → 2,108 | 169–171 → 168 throughout |
| Right | 590 → 1,128 | 2,765 → 2,125 | 169–172 → 168 throughout |

Each comparison video presents ten uninterrupted cycles with matched 1× or ½× timing. Review included all native contact sheets, the phase edges and sampled segments of both comparison videos. The normal-speed side poses read as more grounded than the last preview. The maximum pixel changes fell in both directions, and the right wrap still deserves direct review. [Per-frame measurements](evidence/092-1ec/grounded-walk/pose-measurements.json)

The hosted Tk examination recorded ten periods per direction at each speed, 80 total. Start, stop, direction changes, no pending timer at idle, and fallback to the 40 original walking and 44 exercise cells passed. Normal periods ranged from 1,184.981 to 1,216.920 ms. Half-speed periods ranged from 2,382.709 to 2,418.308 ms. The native cache held at most 80 entries, below the existing limit of 110. The code changes precompute the art and keep the previous runtime presenter. [Native audit](evidence/092-1ec/grounded-walk/native-audit.json)

## Regression and packaging

The focused suite passed 12/12. Exact cognitive CI passed 568 Python tests with one historical platform skip, 11 browser tests and 33 deterministic cases. The first exact local full run reached the existing free-space safeguard because the scratch volume fell below its minimum. The retry used a scratch volume with enough actual disk space and passed the full suite, with 568 checks passing and one historical skip. [Cognitive CI](https://github.com/BitsTested/Mia/actions/runs/49370258558)

Exact Linux native desktop smoke, app rollback and window scaling passed on rerun. The first native smoke run failed its synthetic speech-stop assertion. The exact rerun passed the speech path and the remaining desktop checks. The animation increment has no speech changes. [Native desktop log](evidence/092-1ec/grounded-walk/linux-desktop.log)

The independently built application archive is 22,387,088 bytes against the unchanged 41,943,040-byte download limit. Its canonical Git projection tree is `a3d6e7ab00ba1c0bd5b5a79af2c9ba5188d152f2`. SHA-256 `67ae999f7e24c90fcc0bba819cee2d4ea513fe2788901c92b5874f8b8c7cdc4a`. [Package receipt](evidence/092-1ec/grounded-walk/package-receipt.json)

Exact Windows Python 3.12 passed 569/569. Native desktop smoke, canonical packaging and the controlled legacy-updater transition passed. The Windows archive matched the Linux SHA-256 and size. Official dependency acquisition was skipped for this animation-only change. [Windows CI](https://github.com/BitsTested/Mia/actions/runs/49370263466) · [Package and updater artifact](https://github.com/BitsTested/Mia/actions/runs/49370263466/artifacts/16800955305) · [CI receipts](evidence/092-1ec/grounded-walk/ci-receipts.json)
