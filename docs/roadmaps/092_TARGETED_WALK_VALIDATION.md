# MIA 0.9.2 | Targeted walking validation

Tested application and QA source `e8ddab85e0ec7d70585f75f17b67ce8c795e2a3a` on `integration/mia-092-application`. Previous exact source `cc3eb058c386ffd9bc90d7c87349bf03920f8191`. This is a hosted animation correction and review record.

## Construction and review

The three failing loops retain exactly 20 exposures apiece, with 60 ms per exposure. The approved 18 rear exposures and their original durations are copied exactly. The compiled atlas retains the 112 × 176 cell dimensions and the regular walking and exercise sprites remain intact. The optional atlas still loads through the existing cached presenter. No new synthesis, runtime library or frame blending occurs during playback.

The authoring tool horizontally registers each pose around a directional face reference and preserves the subtle approved vertical motion. It uses a single reference head per direction and follows that artwork's neckline when joining the existing torso. Explicit ankle and knee guides adjust the contact poses. Two left poses use the approved, anatomically intact leg silhouettes, with the contacts adjusted locally. An approved upper-body pose supplies the right arm's opposing swing at the second contact. The earlier segmented-limb trial tore the thigh outline and the initial upper-body seam distorted the neckline. Both were held out. The final frames were inspected as sequences, compared against the previous clips at both speeds, and examined at the stride exchanges and at the wrap. Each video spans ten consecutive cycles. The frame-by-frame comparisons and native captures are available with the handoff. [Visual evidence](092_TARGETED_WALK_HANDOFF.md)

- Front. The head sway and shoe lift are more controlled. The sequence continues through both strides, with no inserted standing exposure. The quick transfer near frames 14–15 and 19–20 remains visible at half speed and the rear still reads more evenly.
- Rear. Director pass. Every referenced RGBA cell, exposure duration and index matches the prior clip. The native capture encoded to exactly the approved GIF bytes, SHA-256 `d6815f434c119824d49c8237dd99ffdfc3258be17515e93c956c8104d53c4d82`.
- Left. The torso shifts less and the wrap reduces the prior jolt. At frames 6–8 and less strongly around 16–18, the rear shoe still extends too quickly into contact and the opposite arm moves unevenly. This direction remains below the rear standard.
- Right. Visible arm opposition is clearer and the largest leg snap is reduced. The wrist still moves quickly from frames 12 to 13, and the second leg extension through frames 18–20 remains fast. This direction remains below the rear standard.

## Native measurements

The pixel metric counts changes through the cyclic sequence on the same background. Shoe-colored pixels and torso bands localize the movement. These measurements point to changes that warrant visual review. For example, the right wrap changed slightly more while staying well below the typical stride transition, and the left shoe-band peak rose at the passing transition. Neither the reduced cycle-wide maximum nor a working GIF loop establishes artistic acceptance. [Frame-by-frame data](evidence/092-1ec/targeted-walk/pose-measurements.json)

| Direction | Last-to-first changed pixels, prior → corrected | Largest change anywhere in the cycle, prior → corrected | Native median at normal / half speed |
|---|---:|---:|---:|
| Front | 1,070 → 1,064 | 2,575 → 2,456 | 1,201.467 / 2,403.414 ms |
| Rear | 808 → 808 | 2,628 → 2,628 | 1,198.448 / 2,400.686 ms |
| Left | 2,477 → 1,879 | 3,295 → 2,708 | 1,199.812 / 2,400.030 ms |
| Right | 505 → 590 | 3,705 → 2,765 | 1,200.434 / 2,397.619 ms |

The real Tk application ran on hosted Linux with a virtual display, using synthetic profiles. It completed ten measured native loops per direction per speed, with observed periods of 1,178.171–1,223.557 ms at normal speed and 2,381.772–2,420.209 ms at half speed. Same-window direction changes, responsive start/stop and return to idle passed; all 40 original walking and 44 approved exercise frames matched after fallback. The native display recorded up to 80 cached frames, within the existing 110-entry limit. Hosted process CPU time over roughly 12 seconds of normal playback was 257–276 ms, including the Tk test loop. Physical Ally rendering and resource use remain unmeasured. [Native timing](evidence/092-1ec/targeted-walk/native-audit.json) · [Desktop smoke](evidence/092-1ec/targeted-walk/linux-desktop.log)

## Regression and packaging

The locally regenerated atlas and JSON matched the tracked files byte for byte. All 11 focused tests passed. The full local suite ran 568 Python tests with 567 passes and one historical platform skip. The browser suite passed 11/11. Native Linux desktop smoke and controlled rollback passed. Exact GitHub cognitive CI passed the same Python and browser checks and all 33 deterministic refresh cases. [Cognitive CI](https://github.com/BitsTested/Mia/actions/runs/49347480950)

The independent canonical application archive passed ZIP CRC and stored the corrected atlas without the QA media. Its SHA-256 is `6ed6078a738e00967a131ccea45d75602dad8606bb83855b77695948970c866a`, projected tree `8f26451eb45b46ab51d21b5825224a98b080ecff`, size 21,608,916 bytes against the existing 41,943,040-byte download limit. [Package receipt](evidence/092-1ec/targeted-walk/package-receipt.json)

Windows Python 3.12 passed 568/568, native desktop, canonical packaging and the controlled legacy-updater transition. The Windows package matched the independently built Linux archive byte for byte by SHA-256. The external official-dependency acquisition job was skipped for the animation-only change. [Windows CI](https://github.com/BitsTested/Mia/actions/runs/49347487751) · [Windows artifact](https://github.com/BitsTested/Mia/actions/runs/49347487751/artifacts/16790205297) · [Exact CI receipts](evidence/092-1ec/targeted-walk/ci-receipts.json)

## Reproduce the exact preview

The authoring replay used Python 3.12.14, NumPy 2.3.5, SciPy 1.17.0 and Pillow 13.0.0. Run with Tk available under a local display or a virtual display. The video comparison also uses FFmpeg. These authoring dependencies remain outside the application.

```bash
python qa/motion_review/targeted_walk.py /tmp/mia-walk-rebuild
cmp /tmp/mia-walk-rebuild/gym-walk-targeted.png assets/sprites/character/gym-walk-targeted.png
cmp /tmp/mia-walk-rebuild/gym-walk-targeted.json assets/sprites/character/gym-walk-targeted.json
python qa/1ef7/render_walk.py /tmp/mia-walk-native --cycles 10 --half --capture-walk
python qa/motion_review/compare_walk.py \
  docs/roadmaps/evidence/092-1ec/continuous-walk /tmp/mia-walk-native /tmp/mia-walk-compare
```
