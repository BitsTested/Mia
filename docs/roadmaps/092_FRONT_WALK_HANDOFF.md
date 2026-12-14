# MIA 0.9.2 | Front walk footfall and torso handoff

Branch `integration/mia-092-application`. Exact preview art and QA commit `90e01ffb2a31b99410a6914f80b6417a571b3f66`. Compared with `007d00455f5ba1b4a51df50a06fea55c0922ebc4` and its captured evidence. The revised art is available through the existing opt-in **Toggle reconstructed walking preview**. [Engineering PR #23](https://github.com/BitsTested/Mia/pull/23)

## Disposition

The approved front chest and neckline remain centered. Their pixels are identical to the approved atlas after compensating for vertical body movement, across all 20 frames. There is no lateral chest shift. The chest and hips share a one-native-pixel fall in loading and rise in passing. The shoulders and forearms counter the moving legs with a restrained vertical projection of rotation. Motion at the shoulders stays outside the approved chest region.

The transition below the shorts fits the complete silhouette across the hips and tapers the body's bob above the shoes. The second step uses the opposite geometry of the existing additive first-step legs. The source upper body and costume remain in their original front orientation. The atlas uses one continuous join beneath the costume. Enlarged inspection revealed a few dark pixels from transparent edges in the first trial. Premultiplied sampling and selecting the actual contour's color removed those specks. The first trial is superseded by the exact source above.

The other directions keep their exact RGBA frame cells, cue map, durations and rendered GIF bytes. The normal clip preserves 112 × 176 cells, twenty front frames and a 1.200 s cycle. The new front remains a review candidate. The final foot angle changes quickly at the wrap in the half-speed view. Ally playback and artistic acceptance remain open.

[Updated front GIF](evidence/092-1ec/front-walk/down-cycle.gif) · [Native capture](evidence/092-1ec/front-walk/down-in-app.gif) · [Bodice and thigh close-ups](evidence/092-1ec/front-walk/bodice-and-thigh-detail.png) · [Every front frame](evidence/092-1ec/front-walk/down-contact.png) · [Last-to-first comparison](evidence/092-1ec/front-walk/front-seam-comparison.png)

[Ten loops at normal speed](evidence/092-1ec/front-walk/front-comparison.mp4) · [Ten loops at half speed](evidence/092-1ec/front-walk/front-comparison-half.mp4)

## Verification

The authoring check compared the approved chest pixels after vertical registration, compared the entire shoe band against its selected stride pose, and checked for disconnected silhouette fragments in all 20 frames. The compiled asset rebuilt byte for byte. The other GIFs matched the prior captures byte for byte. The native-size contact sheet and the comparison footage were reviewed, including the phase exchange in the middle and late-cycle wraps. Peak adjacent changed pixels fell from 1,703 to 1,525. The final-to-first change rose from 401 to 962. These figures describe raster changes and leave visual acceptance with the Director. [Per-frame measurements](evidence/092-1ec/front-walk/front-pose-measurements.json)

The focused suite passed 13/13. Hosted Linux completed 570 tests with 569 passes and one historical skip, plus 11 browser checks. Exact cognitive CI matched those results and passed 33 deterministic cases. The hosted native desktop smoke passed, including review, cancellation and controlled rollback. [Cognitive CI](https://github.com/BitsTested/Mia/actions/runs/49381078995) · [Desktop smoke](evidence/092-1ec/front-walk/linux-desktop.log)

Hosted Tk playback completed 80 measured cycles, with ten per direction at each speed. Starts, stops, direction changes and fallback to the 40 original walking and 44 exercise frames all passed. The front median was 1,200.133 ms at normal speed and 2,402.178 ms at half speed. [Native timing and capture audit](evidence/092-1ec/front-walk/native-audit.json)

The independent canonical archive is 22,986,346 bytes within the current 41,943,040-byte download limit. ZIP CRC and canonical Git blob verification passed. [Package receipt](evidence/092-1ec/front-walk/package-receipt.json)

Windows Python 3.12 passed 570/570. Native desktop, the canonical archive and the controlled legacy-updater transition passed. Independently built Windows and Linux archives matched in byte count and SHA-256. The official dependency download job was skipped for this animation-only increment. [Windows CI](https://github.com/BitsTested/Mia/actions/runs/49381233372) · [Package and updater artifact](https://github.com/BitsTested/Mia/actions/runs/49381233372/artifacts/16803154951) · [Exact CI receipts](evidence/092-1ec/front-walk/ci-receipts.json)

## First incomplete objective

Review the front wrap at normal speed for the heel-to-toe exchange and confirm the restrained shoulder motion reads as a whole-body stride. Contact sheet frames 19, 20, 1, and 2 isolate the transition. Use source and evidence from this handoff. Separately tracked side art and physical Ally playback remain open.
