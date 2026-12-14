# MIA 0.9.2 | Targeted walking correction handoff

Branch `integration/mia-092-application`. Exact animation and QA source `e8ddab85e0ec7d70585f75f17b67ce8c795e2a3a`. Baseline evidence `e31e7ca004da9a6d62fa883939f3d0b23678eb29` and its application source `cc3eb058c386ffd9bc90d7c87349bf03920f8191`. The evidence checkpoint is the documentation commit containing this handoff. [Engineering PR #23](https://github.com/BitsTested/Mia/pull/23)

The Director approved the rear walk and asked for a targeted front and side correction. The corrected atlas changes only those three clips in the existing opt-in **Toggle reconstructed walking preview**. The authoring pass stabilizes head placement, guides the knees and shoes into contact, and corrects the right hand's swing through the second stride. All four clips remain 1.200 s per cycle. Every rear frame and duration matches the approved clip, and its fresh rendered GIF is byte-for-byte identical.

| Direction | Hosted visual disposition | Loop | Frame sequence and seam | Native application |
|---|---|---|---|---|
| Front | Improved. The standing impression is reduced, with a quick heel and arm transfer still visible at half speed. Hold for art review. | [Updated GIF](evidence/092-1ec/targeted-walk/down-cycle.gif) | [Frames](evidence/092-1ec/targeted-walk/down-contact.png) · [Seam](evidence/092-1ec/targeted-walk/down-seam-comparison.png) | [Capture](evidence/092-1ec/targeted-walk/down-in-app.gif) · [Screenshot](evidence/092-1ec/targeted-walk/down-application.png) |
| Rear | Director pass. Preserved exactly. | [Approved GIF](evidence/092-1ec/continuous-walk/up-cycle.gif) | [Frames](evidence/092-1ec/continuous-walk/up-contact.png) · [Seam](evidence/092-1ec/targeted-walk/up-seam-comparison.png) | [Capture](evidence/092-1ec/targeted-walk/up-in-app.gif) · [Screenshot](evidence/092-1ec/targeted-walk/up-application.png) |
| Left | Improved. The rear shoe still extends too quickly just before it lands. Fail against the rear standard. | [Updated GIF](evidence/092-1ec/targeted-walk/left-cycle.gif) | [Frames](evidence/092-1ec/targeted-walk/left-contact.png) · [Seam](evidence/092-1ec/targeted-walk/left-seam-comparison.png) | [Capture](evidence/092-1ec/targeted-walk/left-in-app.gif) · [Screenshot](evidence/092-1ec/targeted-walk/left-application.png) |
| Right | Improved. One wrist transition and the last part of the second extension still move too quickly. Fail against the rear standard. | [Updated GIF](evidence/092-1ec/targeted-walk/right-cycle.gif) | [Frames](evidence/092-1ec/targeted-walk/right-contact.png) · [Seam](evidence/092-1ec/targeted-walk/right-seam-comparison.png) | [Capture](evidence/092-1ec/targeted-walk/right-in-app.gif) · [Screenshot](evidence/092-1ec/targeted-walk/right-application.png) |

[Front stride details](evidence/092-1ec/targeted-walk/down-stride-detail.png) · [Left stride details](evidence/092-1ec/targeted-walk/left-stride-detail.png) · [Right stride details](evidence/092-1ec/targeted-walk/right-stride-detail.png)

[Ten consecutive loops at normal speed](evidence/092-1ec/targeted-walk/comparison-normal.mp4) · [Ten at half speed](evidence/092-1ec/targeted-walk/comparison-half.mp4) · [Visual and regression report](092_TARGETED_WALK_VALIDATION.md)

## Regression results

Linux passed 567 Python tests with one historical platform skip, 11 browser checks and 33 deterministic cases. Windows passed 568/568, the native desktop checks, canonical packaging and the controlled legacy-updater transition. Both platforms built the same archive checksum. Hosted native playback passed 80 measured cycles in total. [Cognitive CI](https://github.com/BitsTested/Mia/actions/runs/49347480950) · [Windows CI](https://github.com/BitsTested/Mia/actions/runs/49347487751)

## First incomplete objective

Start with displayed left frames 6–8. Keep the forward planted sole fixed through the passing pose and draw the rear shoe, ankle and knee through one continuous swing before heel contact. Use left frames 16–18 for the opposing stride. Review right frames 12–13 and 18–20 with separate wrist and shoe landmarks, then check front frames 14–15 and 19–20 for an even weight transfer and opposing arm recovery. Start from the exact candidate above using its editable guide tables and rear reference. A prototype that moved segmented limbs together opened gaps at the thigh and was discarded. A fixed neckline replacement was also discarded after showing collar discontinuities. The remaining work needs separately drawn contact and recovery poses.

Use the hosted captures for independent visual review. Ally playback is unmeasured. No merge, release, or installation occurred.
