# Visual reconciliation candidate (development only)

This branch separates the intentionally small GBA avatar from the detailed full-body display. The [runtime sprite reconciliation](runtime-sprite-reconciliation.md) records the illustrated motion repairs, the artwork backlog, and the replacement package contract. The [exercise artwork review](runtime-exercise-review.md) covers the new gym exercise frames and the retained jogging loop.

## Native art input contract

- Create original, clothed fictional MIA artwork at 448 x 704 RGBA PNG per frame (4x the legacy logical cell). Use one canonical head, body, proportions and baseline across outfits. Keep the full figure and props inside the transparent frame.
- Place a complete clip in `assets/sprites/detail/<outfit>/<clip>/00.png` and subsequent zero-padded numbered frames. Outfit IDs and counts come from mia_character.py; idle and each talk mouth clip need four frames, walks six, exercises eight. Every frame must be genuinely authored at the new resolution; upscaling a legacy sprite is not a replacement.
- A missing, wrong-size or undecodable frame rejects that whole candidate clip at initialization/first use. The small avatar still uses the existing atlas. A detailed frame never changes the outfit ID. Covered dressing may use a complete native-detail sequence; private shower retains dedicated privacy artwork.
- Keep lip-sync, conversation locking, profiles and memory unchanged. Automatic exercise eligibility is intentionally restricted by the quality gate below. No third-party runtime dependency is introduced.
- These optional local files are not a release distribution format. The source updater has a 1,000-file cap; use a validated separately packaged atlas or asset bundle before distributing a full wardrobe. Do not put personal photos or third-party artwork into public GitHub without appropriate permission.

## Required QA

Review real native frames, not only file headers. Check silhouette, limb lengths and joint placement, stable head and feet, consistent outfits across the two views, genuine motion, frame clipping and stray pixels, mouth poses, and 1280 x 720 layout on the Ally. Run the complete regression suite and Windows Python 3.12 native desktop acceptance before merging or release. No hardware acceptance or complete replacement artwork is claimed.

## Owner visual rejection — full reconciliation scope

The owner's December 3 hardware photograph shows an unconvincing cycling sprite with crude equipment geometry and inconsistent body rendering. Earlier photographs in this thread also show inconsistent wardrobe and talking character quality. Treat this as a visual acceptance failure, not an atlas decoding failure.

- All seven automatic exercise clips are quarantined: jogging, squats, stationary cycling, cycling, curls, triceps and lateral raises. Source assets are preserved for review. The verified gym atlas retains its directional walks; other outfits keep their own idle poses instead of automatically showing unreconciled walking artwork. If the upgraded gym atlas is unavailable, use the corresponding idle pose.
- This quarantine does not certify the remaining idle, walking, speaking or dressing artwork. The 15 existing outfits remain selectable. Clothing changes retain covered intermediate layers and the private shower sequence.
- Replace every rejected clip with original, consistently proportioned artwork, not geometric approximations or enlarged legacy cells. Review all four mouth shapes, directional walking, garment handling, exercise equipment contact, and every wardrobe category at native display scale. Do not re-enable automatic clips based on structural tests alone.
- Record the exact reviewed asset hashes and owner hardware acceptance before re-enabling an activity. A rejected or missing asset must not be silently substituted with a different outfit.
- The earlier dressing changes improve timing and the artwork builder. The generated preview is not a shipped replacement asset. Existing low-resolution idle, speaking and dressing frames are still fallbacks until replacement artwork is approved and committed.

## Canonical fictional athletic character — 2D and future 3D

The director's requested art direction is a muscular adult feminine physique, closer to a trained physique athlete than a generic slender trainer. Preserve MIA's established original illustrated character identity and purple-and-black visual palette.

- Use a consistent shoulder girdle, developed deltoids and arms, athletic back, tapered waist, strong hips and gluteal musculature, developed quadriceps, hamstrings and calves. Maintain believable joint placement, limb lengths, posture and movement.
- Use one canonical anatomical turnaround with front, side, rear and both three-quarter views. Keep a fitted study of the same body. Derive outfits, speech poses and exercise sprites from that reference. Clothing must fit the underlying silhouette without changing body proportions.
- For future Blender development, use an original character mesh with consistent topology, a shared skeleton, skin weights, garment layers and facial expression/viseme shape keys. Check deformation at shoulders, elbows, hips, knees and ankles during walking, exercise and ordinary dressing movements.
- Treat GBA pixel art as a separate stylized translation of the same design, not a different body. Do not enlarge old low-resolution frames as a substitute for authoring new artwork.
- Keep the existing concept art as the visual identity reference. Use original or appropriately licensed non-explicit reference assets only; do not add third-party intimate photographs to the public repository or reproduce a real person's intimate anatomy.
- This is a design requirement, not evidence that a new mesh, sprite pack or animation has been delivered. Require visual approval of the actual new assets before releasing them.

## Private shower renderer revision

The desktop private stage no longer displays the legacy independently drawn shower figure. Both views instead composite the existing verified gym GBA atlas head over the bathroom background, then draw an opaque stall and animated droplets. No body is copied into the private scene. If the verified atlas is unavailable, only the room and opaque stall are shown. The original atlas cells remain intact for historical structural audit.

Native Tk regression checks cover all eight frames, screen opacity, outfit independence, and the missing-atlas fallback. This is a runtime scene replacement, not a new full-body model or a replacement for the still-pending covered dressing and towel-drying art. Hardware acceptance remains required.

## Director's controlling visual acceptance decision — December 3, 2026

Reject the downgraded procedural sprite work, retain the stronger illustrated MIA character, and finish and clean the animation frames from that base. The geometric body builder and its generated wardrobe previews are rejected as production artwork; keep them only for historical comparison and testing. Do not promote their candidate atlases.

The director supplied photographic physique inspiration in two comments on commit 33561853345604c3509b5fcb31aa3a36b1b74e62 (12 attachment entries). The intended direction is a muscular adult female athlete with believable joint articulation, natural contours, strong shoulders and legs, and consistent proportions. Preserve MIA's original fictional identity from assets/reference/mia.jpg and the existing illustrated gym atlas. The attachment entries are not verified or licensed production assets; use appropriately licensed non-explicit references for the general athletic design rather than reproducing intimate likeness.

Prioritize repairing the existing illustrated cells before authoring missing frames. Do not invent a new body for each outfit or replace good art with geometry. Review full-frame contact sheets, enlarged crops, and actual desktop screenshots. Record exact asset hashes, neighboring-cell contamination, clipping, and remaining missing clips. Structural tests are necessary but not a substitute for visual approval.

The higher-detail Codex turnaround/pose artwork shown in the director's screenshots has not been located as a usable source file in the repository tree. Do not claim that it has been integrated or that the remaining illustrated wardrobe frames have been completed. Preserve the existing assets and do not publish a release without the required acceptance gates.

## Canonical reference hierarchy and pipeline gate — owner update

The director has designated two additional visual reference sheets: a five-angle athletic turnaround and an illustrated age-35 MIA baseline board. See [the canonical reference index](../assets/reference/README.md) for their exact supplied filenames, intended repository locations, visual roles and upload status. These supplement the original concept and the 84 approved cleaned illustrated frames. The two new sheets are now verified as attachment entries in [commit comment 213130240](https://github.com/BitsTested/Mia/commit/33561853345604c3509b5fcb31aa3a36b1b74e62#commitcomment-213130240). They are not checked-in image binaries. The owner will continue adding references to the original JPEG commit's comments. AGENTS.md requires checking that discussion and the reference index before each visual task.

MIA's canonical age is 35. Preserve her muscular athletic build, dark wavy hair, expressive face and consistent physical identity. Establish one anatomical base and a reusable pose library before deriving clothes and animation frames. No mass production of new clips before the director approves the canonical model. The illustrated board's numerical measurements and roadmap are provisional concept information, not implementation or release commitments. All existing art and runtime assets remain unchanged by this documentation update.

## Master artwork approval checkpoint

[The reference package](../assets/reference/mia-baseline/README.md) records the recovered artwork and review assets, updated standing anatomy, exact source provenance, tests, and current approval gate. Runtime integration begins after the director approves the reference model.

## Animation masters

Create and approve the unclothed anatomy reference for each medium before authoring production animation or fitted clothing. Keep both editable masters in the MIA baseline reference library, with full-resolution exports and the source revision.

- Draw the 2D body as a Gen 3-inspired character with her own face, hair, palette, and proportions. Use the [approved frame index](../assets/reference/mia-baseline/pose-qa/approved-84-index.json) to align the redraws to the original gestures, walking directions, ground contacts, and mouth shapes. Store the body, garments, and props on separate layers with a common frame origin. Export the sprite grid from those layers.
- Use the [editable polygonal body](../assets/reference/mia-baseline/pose-qa/mia-pose-qa.blend) for 3D pose and garment fitting. Keep the body mesh, rig, shading, hair, and garment meshes editable in the reference library. Establish the final 3D head and hair before approving complete polygonal animation.
- Match musculature, proportions, joint placement, skin undertone, and landmarks across both masters. Review anatomical shading at full resolution from the front, side, rear, both three-quarter angles, and relevant seated or reclined poses. Check which contours are visible under the actual light and camera. Review the reduced sprite for silhouette continuity and stable pixel shading.
- Record the approved body source version, clip frames, view, origin, scale, and garment layer for each runtime export. Use the approved 2D source through the whole 2D shower scene. Keep the 3D source and its exports in the polygonal path.
