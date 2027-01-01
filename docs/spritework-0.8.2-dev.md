# MIA spritework 0.8.2-dev

The base is the director’s `0.8.1-dev` Ally handoff at `e10293dca7225d0e8d8813b1cf89ff952e374fdf`. The standing body and four mouth shapes come from the 84 illustrated frames. The walking silhouettes use the individually illustrated front, rear, left and right views. The five-angle turnaround guided the review of shoulder, hip and leg silhouettes. The original JPEG discussion still has three comments and 14 reference attachments. [Canonical index](https://github.com/BitsTested/Mia/blob/a1dd2232f5490102ac715830bf4e397e4a91ca39/assets/reference/README.md) · [Director’s reference sheets](https://github.com/BitsTested/Mia/commit/33561853345604c3509b5fcb31aa3a36b1b74e62#commitcomment-213130240)

## Visual and runtime evidence

| Animation | Frames | In-app status | Preview |
| --- | ---: | --- | --- |
| Standing idle | 4 | Live with the original gym outfit | [Idle GIF](visual-evidence/spritework-0.8.2/idle.gif) |
| Speaking | 16 | Live with the existing event-driven mouth selection | [Mouth shapes GIF](visual-evidence/spritework-0.8.2/mouth-shapes.gif) |
| Forward walk | 12 | Live during desktop thinking | [Forward GIF](visual-evidence/spritework-0.8.2/down.gif) |
| Rear-facing walk | 12 | Live during desktop thinking | [Rear GIF](visual-evidence/spritework-0.8.2/up.gif) |
| Left-facing walk | 12 | Live during desktop thinking | [Left GIF](visual-evidence/spritework-0.8.2/left.gif) |
| Right-facing walk | 12 | Live during desktop thinking | [Right GIF](visual-evidence/spritework-0.8.2/right.gif) |
| Biceps curls | 8 | Review in Tk, awaiting approval | [Curls GIF](visual-evidence/spritework-0.8.2/curls.gif) |
| Overhead triceps | 8 | Review in Tk, awaiting approval | [Triceps GIF](visual-evidence/spritework-0.8.2/triceps.gif) |
| Lateral raises | 8 | Review in Tk, awaiting approval | [Raises GIF](visual-evidence/spritework-0.8.2/lateral_raises.gif) |
| Barbell squat | 8 | Owner-approved and live during desktop thinking | [Squat GIF](visual-evidence/spritework-0.8.2/squats.gif) |
| Jogging | 8 | Review in Tk, awaiting approval | [Jog GIF](visual-evidence/spritework-0.8.2/jogging.gif) |
| Stationary cycling | 8 | Review in Tk, awaiting approval | [Trainer GIF](visual-evidence/spritework-0.8.2/stationary_cycling.gif) |
| Road bicycle | 8 | Owner-approved and live during desktop thinking | [Bicycle GIF](visual-evidence/spritework-0.8.2/cycling.gif) |

[Before and after](visual-evidence/spritework-0.8.2/before-after.png) · [Standing and speaking contact sheet](visual-evidence/spritework-0.8.2/standing-and-speaking.png) · [Walking contact sheet](visual-evidence/spritework-0.8.2/walking.png) · [Workout contact sheet](visual-evidence/spritework-0.8.2/workout-review.png)

[1280 × 720 idle](visual-evidence/spritework-0.8.2/desktop-idle.png) · [1280 × 720 speaking](visual-evidence/spritework-0.8.2/desktop-speaking.png) · [1280 × 720 forward walk](visual-evidence/spritework-0.8.2/desktop-forward.png) · [1280 × 720 rear walk](visual-evidence/spritework-0.8.2/desktop-rear.png) · [1280 × 720 left walk](visual-evidence/spritework-0.8.2/desktop-left.png) · [1280 × 720 right walk](visual-evidence/spritework-0.8.2/desktop-right.png) · [1280 × 720 squat](visual-evidence/spritework-0.8.2/desktop-squat.png) · [1280 × 720 road bicycle](visual-evidence/spritework-0.8.2/desktop-bike.png)

The earlier talking gestures moved the face by up to 12 source pixels. The renderer now uses the same illustrated standing pose for each mouth shape, with a common floor at row 171 and the original blink retained. The same native canvas and pixel sampling serve the status and full-body views. A missing or changed registered atlas uses the verified standing fallback and omits walking.

Each walk uses twelve poses over 1.14 seconds, with six poses for each support leg. An illustrated shoe stays planted while the other foot rises and passes, then the legs exchange roles. Each side view retains its own profile drawing and the same near and far leg shading throughout the cycle. The native timer test observes all twelve poses and the wrap in both desktop views. Both shoes retain visible pixels at full size and at both status-sprite sizes. A short reply interrupts the walk immediately, and the next turn with the same direction starts on the opposite foot.

The director approved all eight squat and road-bicycle frames for 0.8.2-dev. Their RGBA fingerprints match the reviewed commit `e116ff6`. Both activities run through the verified exercise atlas at the reviewed frame interval. The five remaining workouts are available to the Tk art review harness.

Curls, overhead triceps and lateral raises now share hands that follow the forearm angle, with a tapered wrist, finger ridge and opposing thumb at each grip. The left and right plates of each dumbbell stay visible through the raise. The shared triceps shaft passes behind the head as it lowers. The plate donor crop excludes the two columns of stray skin-colored pixels. The review checks grip and plate positions across all 24 changed frames and checks pedal registration across both bike loops. [Grip comparison](visual-evidence/spritework-0.8.2/grip-comparison.png) · [Weightlifting close-ups](visual-evidence/spritework-0.8.2/weights-contacts.png) · [Bike close-ups](visual-evidence/spritework-0.8.2/bike-contacts.png)

## Asset inventory

| Path under `assets/sprites` | Status |
| --- | --- |
| `character/gym-gba.png` | Approved original 84-cell source. Hash unchanged. Cleaned standing fallback in the event of a missing derived atlas. |
| `character/gym-runtime.png` | Historical 0.8.1 derivation. Verified standing fallback and art source. The old walk and jog remain archived. |
| `character/gym-registered.png` | New atlas with 68 live idle, speech and walking cells and 8 jog review cells. The 32 earlier illustrated exercise cells are retained as historical art within the atlas. |
| `character/gym-registered-exercises.png` | 48 workout cells. Squats and road cycling are approved for live playback. Three updated weight clips and stationary cycling are available in offline review. |
| `character/gym-exercises.png` | Earlier workout review atlas. Quarantined. |
| `character/gym.png` | Procedural fallback art and legacy routines retained for offline audit. |
| `character/gym-jacket.png`, `character/gym-teal.png` | Rejected alternate training outfits. Disabled. |
| `character/business.png`, `character/business-navy.png`, `character/business-skirt.png` | Rejected business outfits. Disabled. |
| `character/casual.png`, `character/casual-hoodie.png`, `character/casual-dress.png` | Rejected casual outfits. Disabled. |
| `character/sleep.png`, `character/sleep-robe.png`, `character/sleep-set.png` | Rejected sleep outfits. Disabled. |
| `character/layer-bike.png`, `character/layer-cotton.png`, `character/layer-thermal.png` | Rejected layered outfits. Disabled. |
| `character/bathroom.png` and `enter`, `remove_outer`, `remove_lower`, `shower_controls`, `private`, `dry`, `put_on_lower`, `shirt`, `adjust`, `exit` in the legacy sheets | Archived room, wardrobe and shower art. The previous outfit preference stays saved while display resolves to gym. |
| `mia-walk.png.b64`, `mia-portrait.png.b64` | Historical sprites. The walk file is retained by the icon builder. |

The reviewed 124 live and workout cells each have clean binary alpha, one connected silhouette and at least two transparent pixels at every edge. The 0.8.1 source derivation already removed the ten confirmed edge fragments, including the lower-corner neighbor pixels in the profile steps and stationary cycling. The new walkthrough checked those margins and foot and equipment overlaps in the labeled sheets. The archive audit retains edge flags from legacy exit frames. Future wardrobe reviews should approve a particular outfit and clip together, with its own registered silhouettes and contacts. [Earlier cleanup and artwork inventory](https://github.com/BitsTested/Mia/blob/a1dd2232f5490102ac715830bf4e397e4a91ca39/docs/runtime-sprite-reconciliation.md)

## Reproduce

`tools/reconcile_gym_art.py` builds both derived atlases from pinned PNGs. The stationary-cycling source strip in `tools/art/` is the eight-frame output from the earlier [cycling builder](https://github.com/BitsTested/Mia/blob/a1dd2232f5490102ac715830bf4e397e4a91ca39/tools/mia_exercise_cycling.py). In its stationary branch the revised composition draws the far crank and shaded far leg, followed by the shaded chassis, then the near crank, near leg and rider. This keeps the center frame between the legs. The atlas packer verifies the strip hash.

```sh
python tools/reconcile_gym_art.py rebuilt-art
python tools/review_gym_art.py sprite-review
python evaluate_animation_cells.py animation-audit
MIA_TEST_SCREENSHOTS=screenshots python evaluate_desktop.py
```

The desktop screenshots use a native Tk window at 1280 × 720 with synthetic conversation and audio cues. The director’s physical Ally visual acceptance is pending.
