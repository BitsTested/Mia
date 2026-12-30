# MIA 0.9.2 | Walking revision after the Director's screenshots

Branch `integration/mia-092-application`. Exact preview source `007d00455f5ba1b4a51df50a06fea55c0922ebc4`. The previous correction at `e8ddab85e0ec7d70585f75f17b67ce8c795e2a3a` remains the comparison baseline. Source and captures are for review on the integration branch. The candidate uses the existing opt-in **Toggle reconstructed walking preview**. [Engineering PR #23](https://github.com/BitsTested/Mia/pull/23)

The Director reported that the side walks bent loosely through the stride and the front chest changed shape. The front now carries the approved bodice and neckline as a single unit through all 20 phases. The feet still alternate. Both sides were reconstructed around separate stance and swing phases, constrained knees, a shared sole baseline, and opposing arm swings. Both use their own original directional art as the source and restore each side's prior on-screen registration. The approved rear frames, timing, native GIF bytes and standard artwork are preserved.

| Direction | Disposition | Loop and evidence |
|---|---|---|
| Front | The reported chest mismatch is corrected in the rendered candidate. Each frame uses the same approved chest patch after vertical registration. The gait as a whole is open for review. | [GIF](evidence/092-1ec/grounded-walk/down-cycle.gif) · [Bodice close-up](evidence/092-1ec/grounded-walk/front-bodice-comparison.png) · [Seam](evidence/092-1ec/grounded-walk/down-seam-comparison.png) · [Native capture](evidence/092-1ec/grounded-walk/down-in-app.gif) |
| Left | Each phase visibly carries weight on a shoe. At half speed the compression around the passing position and the arm recovery remain slightly stiff. Candidate for Director review. | [GIF](evidence/092-1ec/grounded-walk/left-cycle.gif) · [Frames](evidence/092-1ec/grounded-walk/left-contact.png) · [Seam](evidence/092-1ec/grounded-walk/left-seam-comparison.png) · [Native capture](evidence/092-1ec/grounded-walk/left-in-app.gif) |
| Right | Each phase retains support and the prior knee snap is reduced. The wrist and final-to-first shoe angle still warrant review at half speed. The measured seam change rose with this revision. | [GIF](evidence/092-1ec/grounded-walk/right-cycle.gif) · [Frames](evidence/092-1ec/grounded-walk/right-contact.png) · [Seam](evidence/092-1ec/grounded-walk/right-seam-comparison.png) · [Native capture](evidence/092-1ec/grounded-walk/right-in-app.gif) |
| Rear | Director pass. Exact approved benchmark. | [GIF](evidence/092-1ec/continuous-walk/up-cycle.gif) · [Seam](evidence/092-1ec/grounded-walk/up-seam-comparison.png) · [Native capture](evidence/092-1ec/grounded-walk/up-in-app.gif) |

[Ten-loop comparison at normal speed](evidence/092-1ec/grounded-walk/comparison-normal.mp4) · [Ten-loop comparison at half speed](evidence/092-1ec/grounded-walk/comparison-half.mp4) · [Frame and regression findings](092_GROUNDED_WALK_VALIDATION.md)

## Verification

Hosted native playback completed ten cycles in all directions at both speeds, including start, stop, direction switching and standard-art fallback. Windows passed 569/569. Linux passed 568 with one historical skip, browser core passed 11/11, and 33 deterministic refresh cases passed. Windows and Linux built the same canonical archive. [Validation and exact CI](092_GROUNDED_WALK_VALIDATION.md#regression-and-packaging)

## First incomplete objective

Review the new side gait independently, concentrating on the right wrap and the stiffness of the wrist and passing phases. Start with the right final-to-first heel and wrist alignment next to the interior contacts. Confirm that any corrections preserve one planted shoe and the current static upper-torso registration. Front acceptance should review the full loop and use the close-up to verify the exact bodice correction. Physical Ally playback remains open. The optional candidate is held at the integration review gate.
