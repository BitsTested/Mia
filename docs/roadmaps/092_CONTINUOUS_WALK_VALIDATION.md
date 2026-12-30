# MIA 0.9.2 | Continuous walking validation

Exact application and QA source `cc3eb058c386ffd9bc90d7c87349bf03920f8191` on `integration/mia-092-application`, recovered clean from `a49d7aea7cb5847aeeb670a670c9c52e149e3b1e`. This increment is animation-only.

## Implementation and visual review

The previous front returned to two neutral standing exposures per full cycle before trading support sides. The new timeline drops both and carries the end of each stride into the next heel contact through two distinct transfers. The front still alternates the large arm swings. The rear keeps its strongest alternating poses. Its compressed return moves through staggered support positions before the new seam. The side timelines add exposures around overlap, push-off and extension. A small right wrist adjustment carries its change through the second contact. Two right in-betweens with a torn lower leg were caught in the first native contact sheet and discarded. The final contact pair uses separately adjusted approach and contact poses with restrained ankle and knee displacement. A left-side test that substituted a different passing silhouette produced a larger visible stride jump and was dropped. A right-arm upper-body transplant left a sharp waistband edge and was dropped. The final right arm keeps a small local wrist adjustment. [Discarded and corrected right frames](evidence/092-1ec/continuous-walk/right-contact-repair.png)

Art reconstruction samples one approved or prior additive pose at a time. The computed correspondence moves geometries. It preserves the sampled head pixels and does not overlay an adjacent limb image. The right-foot crossing uses explicit landmark-guided geometry in place of generic correspondence. The compiled atlas is reproducible byte for byte in the pinned authoring environment. OpenCV, NumPy and SciPy are authoring or QA tools. No new library loads during application playback.

The optional clip retains the existing cached sprite renderer, drawing at the existing avatar sizes and at 112 × 176 for full-size review. All four directions target 1.200 s at normal speed and 2.400 s in the test-only half-speed harness. Normal start and fallback continue through the existing application controls. The 40 original walking cells and all 44 exercise cells were independently compared as native Tk renders after returning to standard art. No approved asset files were overwritten.

| Direction | Visual disposition |
|---|---|
| Forward | Both knees now carry through the stride exchange with no static standing exposure. The opposite front shoe still arrives more abruptly at frames 9→10 and 19→20. Upper-arm movement is more readable in normal playback than at half speed. |
| Rear | Strongest overall. The seam continues the same swing, with the front of the sole still switching angle fairly quickly just before that point. Passing and arm opposition remain readable. |
| Left | The rear shoe follows a longer passing arc and overall movement is less uneven. Frames 6→7 still change the occlusion and shoulder position abruptly. The planted shoe skims through part of the transition. |
| Right | Corrected the broken calf and foot contours in the initial candidate. Last-to-first contact is visually closer. Frames 18→19 still push through extension quickly. The visible arm's backswing remains shallow compared with the rear reference. |

The exact case includes native start, stop and starts in all four successive directions, with no queued animation timer left in idle. Ten complete intervals were recorded at each speed for each direction. The two comparison videos contain ten uninterrupted loops per direction, with baseline and revision fixed in adjacent rows across the same timing grid. Frame sheets were examined individually. Video inspection sampled all ten cycles at both speeds and examined both the stride exchange and the wrap at closer intervals. The in-app GIFs consist of native display captures with the scheduled phase timings. Physical playback remains unobserved. [All visual artifacts](092_CONTINUOUS_WALK_HANDOFF.md#art-delivered)

## Measurements

Frame displacement counts measure visible raster change at a fixed luminance threshold. They locate discontinuities. They do not validate anatomy or the exact contact force. Shoe-colored connected regions describe visible shoe centers and lowest points, with occluded or merged regions treated as such. Separate image bands report upper-body movement and shoe displacement. The observations account for the practical limits of inferring an anatomical joint position from visible pixels in a fixed-position sprite.

| Direction | Exposures | Wrap changed pixels, prior → refined | Largest adjacent change, prior → refined | Refined native median, 1× / ½× |
|---|---:|---:|---:|---:|
| Forward | 20 | 2,852 → 1,070 | 2,852 → 2,575 | 1,199.2 / 2,403.8 ms |
| Rear | 18 | 2,752 → 808 | 2,826 → 2,628 | 1,201.8 / 2,400.3 ms |
| Left | 20 | 2,522 → 2,477 | 4,277 → 3,295 | 1,198.8 / 2,398.1 ms |
| Right | 20 | 2,142 → 505 | 3,947 → 3,705 | 1,196.4 / 2,398.6 ms |

The selected starts are contact phases in the revised timeline. The wrap comparison therefore describes each version's displayed wrap. The cycle-wide maxima compare across every adjacent pair, including the wrap. The left wrap changed little, while its larger discontinuity at the change of support fell from 4,277 to 3,295 pixels. The right maximum remains at frames 18→19 despite the cleaner wrap. The forward's two largest remaining changes are frames 9→10 and 19→20 at the stride transfers. The torso-band center range carries over in front, rear and left and changes by less than one pixel on the right. The lowest visible point ranges over 168–173 px in left, compared with 169–170 px before, consistent with the remaining observed variation in left contact.

Across 40 observed loops per speed, normal ranged from 1,182.6 to 1,219.7 ms and half speed from 2,380.8 to 2,420.2 ms. Native hosted CPU time over approximately 12 seconds at 1× was 230–289 ms per direction, including the Tk test loop. The cache held at most 80 entries during the run, below the existing 110-entry cap. The optional atlas's RGBA pixel capacity grew from 2.41 to 4.21 MiB. These figures are measurements or decoded-image sizes on a hosted system, with no physical Ally performance or process RAM claim. [Native timing](evidence/092-1ec/continuous-walk/native-audit.json) · [Per-frame measurements](evidence/092-1ec/continuous-walk/pose-measurements.json)


## Regression and packaging

- Exact hosted Linux Python ran 567 tests, with 566 passing and one historical platform skip. Browser core passed 11/11, the 33 deterministic refresh cases passed in CI and the ten focused tests passed locally. Exact native Linux smoke passed, including full desktop, review, cancellation, verified exercise clips, memories and controlled rollback. [Cognitive workflow](https://github.com/BitsTested/Mia/actions/runs/49319322306) · [Native Linux smoke log](evidence/092-1ec/continuous-walk/linux-desktop.log)
- The independently generated canonical application archive was 20,516,560 bytes. ZIP CRC passed and it contains the corrected atlas with the evidence outside the application bundle. SHA-256 `e2e8aa8917b011e9e9806e7c6ed0bf30c55612d7eeea8da0d4ecbc9aec71ff93`, projected Git tree `98beece24f4b9b7022e6025c41304c1c7b6c7e58`.
- Exact Windows passed 567/567, native desktop, canonical packaging and the controlled legacy-updater transition. The Windows archive matched the independent Linux SHA-256. Official dependency acquisition was out of scope for this art-only change and the job was skipped. [Windows workflow](https://github.com/BitsTested/Mia/actions/runs/49319329079) · [Windows CI artifact](https://github.com/BitsTested/Mia/actions/runs/49319329079/artifacts/16772815257) · [Exact CI receipts](evidence/092-1ec/continuous-walk/ci-receipts.json)

The intermediate local full suite reached a disk-space check in the installer regression when the isolated art authoring environment occupied the remaining temporary storage. The final full suite passed after removal of that task-owned environment. The lower leg visual defect in the intermediate art was corrected separately in the exact candidate. No physical acceptance or release was performed.
