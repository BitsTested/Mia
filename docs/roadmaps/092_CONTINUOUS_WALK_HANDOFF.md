# MIA 0.9.2 | Four-direction walking handoff

## Review disposition

The additive gait update is ready for independent art and engineering review. The forward standing resets are removed. The rear remains the strongest loop. Some contact and arm transitions are still visible at half speed, especially in the side views. Natural, imperceptible looping in every direction remains an open acceptance item.

- Branch `integration/mia-092-application`
- Reviewed baseline `a49d7aea7cb5847aeeb670a670c9c52e149e3b1e`
- Initial candidate `397987e5c5feffd94ffba23fd0e1f034a779530e`
- Exact corrected application and QA source `cc3eb058c386ffd9bc90d7c87349bf03920f8191`
- Checked route is the existing opt-in **Toggle reconstructed walking preview**. The standard walk and original exercise system remain available. No model, speech, memory, installer or interface logic was changed. Engineering review only.
- Evidence and roadmap checkpoint is the documentation commit containing this handoff. [Engineering PR #23](https://github.com/BitsTested/Mia/pull/23)

## Art delivered

| Direction | GIF | Every frame | Final-to-first comparison | Native application |
|---|---|---|---|---|
| Forward | [GIF](evidence/092-1ec/continuous-walk/down-cycle.gif) | [Contact sheet](evidence/092-1ec/continuous-walk/down-contact.png) | [Seam](evidence/092-1ec/continuous-walk/down-seam-comparison.png) | [Native sequence](evidence/092-1ec/continuous-walk/down-in-app.gif) · [Screenshot](evidence/092-1ec/continuous-walk/down-application.png) |
| Rear | [GIF](evidence/092-1ec/continuous-walk/up-cycle.gif) | [Contact sheet](evidence/092-1ec/continuous-walk/up-contact.png) | [Seam](evidence/092-1ec/continuous-walk/up-seam-comparison.png) | [Native sequence](evidence/092-1ec/continuous-walk/up-in-app.gif) · [Screenshot](evidence/092-1ec/continuous-walk/up-application.png) |
| Left | [GIF](evidence/092-1ec/continuous-walk/left-cycle.gif) | [Contact sheet](evidence/092-1ec/continuous-walk/left-contact.png) | [Seam](evidence/092-1ec/continuous-walk/left-seam-comparison.png) | [Native sequence](evidence/092-1ec/continuous-walk/left-in-app.gif) · [Screenshot](evidence/092-1ec/continuous-walk/left-application.png) |
| Right | [GIF](evidence/092-1ec/continuous-walk/right-cycle.gif) | [Contact sheet](evidence/092-1ec/continuous-walk/right-contact.png) | [Seam](evidence/092-1ec/continuous-walk/right-seam-comparison.png) | [Native sequence](evidence/092-1ec/continuous-walk/right-in-app.gif) · [Screenshot](evidence/092-1ec/continuous-walk/right-application.png) |

[Ten-cycle normal-speed comparison](evidence/092-1ec/continuous-walk/comparison-normal.mp4) · [Ten-cycle half-speed comparison](evidence/092-1ec/continuous-walk/comparison-half.mp4) · [Prior 70-frame evidence](evidence/092-1ec/motion-review/) · [Validation and raw timings](092_CONTINUOUS_WALK_VALIDATION.md)

## Exact automated results

Linux passed 566 checks with one historical platform skip, 11 browser checks and 33 deterministic refresh cases. The native Linux smoke passed. Windows passed 567/567, native desktop, canonical packaging and the controlled legacy-updater transition. The independently generated Linux archive matched the Windows canonical checksum. The 80 native loop observations were hosted Tk tests. [Cognitive CI](https://github.com/BitsTested/Mia/actions/runs/49319322306) · [Windows CI](https://github.com/BitsTested/Mia/actions/runs/49319329079)

## First incomplete objective

Start with the left passing transition at displayed frames 6–8 and the right swing-to-heel transition at frames 18–20. Treat the planted shoe, passing knee and opposing wrist as distinct landmarks, using the rear gait as the reference. Correct the compressed heel approach and arm recovery with separated hand-drawn or rigged limb poses where possible. Keep the approved torso size, face, outfit and pose underlay. Verify each complete loop at normal and half speed again before considering artistic approval. Physical Ally timing and independent approval remain open.
