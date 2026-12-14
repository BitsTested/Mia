# MIA 0.9.2 | Walking limb correction

Branch `integration/mia-092-application`. Exact application and authoring commit `9cf28de67459c5568bff12b215a8d3ecc509f974`. Changes are in the existing opt-in **Toggle reconstructed walking preview**. The approved original artwork and the rear clip remain intact.

| Feedback | Correction | Review media |
|---|---|---|
| Left wrist swung mostly behind the torso. | The near wrist now reaches clearly in front of the leotard and rises about six native pixels between the rear and forward endpoints. The forward reach is larger than the backswing. The hand is traced from approved art and the opposite arm moves behind the body where covered. | [Enlarged loop](evidence/092-1ec/limb-walk/left-zoom.gif) · [Matched reach phases](evidence/092-1ec/limb-walk/left-arm-reach.png) · [Native capture](evidence/092-1ec/limb-walk/left-in-app.gif) |
| Right arm carried a moving strip of torso color. | The near arm uses a traced skin-and-cuff layer and a separately isolated approved hand. The near-shoulder copy was removed from the far layer. The right profile hides the far forearm behind the torso, revealing just the small cuff and hand at the hip where appropriate. | [Enlarged loop](evidence/092-1ec/limb-walk/right-zoom.gif) · [Seam](evidence/092-1ec/limb-walk/right-seam-comparison.png) · [Native capture](evidence/092-1ec/limb-walk/right-in-app.gif) |
| Front knees and feet bent and drifted sideways. | The painted knees and boots track closer to fixed frontal lanes. This is a local horizontal adjustment below the wrists. It keeps the existing foot lifts and torso artwork. Lateral shoe travel fell from 5.1 pixels to 1.8 and 0.9 in the two lanes. | [Enlarged loop](evidence/092-1ec/limb-walk/down-zoom.gif) · [Seam](evidence/092-1ec/limb-walk/down-seam-comparison.png) · [Native capture](evidence/092-1ec/limb-walk/down-in-app.gif) |

The enlarged GIFs use nearest-neighbor display magnification of the native captures. The app still uses its 112 × 176 cells and 1.200-second cycle. The approved [rear GIF](evidence/092-1ec/continuous-walk/up-cycle.gif) was rendered and matched byte for byte.

## Verification

I reviewed the actual before-and-after videos at native phase timing and half speed, with close sampling through the forward reach, weight transfer and loop seam. The newest left reach is visibly forward. The right silhouette follows the wrist as the arm passes the torso. The front footfalls track straighter, with some knee crossover still visible during passing. Final visual approval and physical Ally playback remain open. [Normal speed comparison](evidence/092-1ec/limb-walk/comparison-normal.mp4) · [Half speed comparison](evidence/092-1ec/limb-walk/comparison-half.mp4) · [Frame measurements](evidence/092-1ec/limb-walk/pose-measurements.json)

The atlas rebuilt byte for byte. Authoring checks covered the front upper-body pixels, left wrist position and rise, and disconnected silhouette fragments. The focused suite passed 14/14. Hosted Linux passed 570 tests with one historical skip, 11 browser checks and native desktop smoke. [Cognitive CI](https://github.com/BitsTested/Mia/actions/runs/49412344357) · [Windows verification](https://github.com/BitsTested/Mia/actions/runs/49412349151)

Hosted Tk playback completed all 80 measured loops, ten for each direction at each speed. Native starts, stops, direction changes, and fallback to original walking and exercise art passed. [Native audit](evidence/092-1ec/limb-walk/native-audit.json) · [Desktop log](evidence/092-1ec/limb-walk/linux-desktop.log) · [Package receipt](evidence/092-1ec/limb-walk/package-receipt.json)

Exact Windows Python 3.12 passed 571/571. Native desktop, packaging and the controlled legacy-updater transition passed. The Windows and Linux archives matched byte for byte by SHA-256. Exact cognitive CI also passed 33 deterministic cases. [Windows artifact](https://github.com/BitsTested/Mia/actions/runs/49412349151/artifacts/16819905228) · [CI receipts](evidence/092-1ec/limb-walk/ci-receipts.json)

The first open item is Director review of these three specific movements in the enlarged loops. Earlier videos remain historical comparisons. All work is on the integration branch.
