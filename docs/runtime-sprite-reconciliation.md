# MIA runtime sprite reconciliation

This is a `0.8.0-dev` review from `mia/visual-reconciliation` at `e1c16dcc898bb96895ac91d3e4eb4ebe7720a9b6`. The illustrated source and the master-character branch have separate histories. Use the draft PR for the runtime review and for the approved master handoff. [GitHub PR #3](https://github.com/BitsTested/Mia/pull/3)

## Runtime review

| Evidence | What it shows |
| --- | --- |
| [Four walking loops](visual-evidence/runtime-sprites/walk-loops.gif) | Original and repaired Tk frames in all four directions at 140 ms per beat |
| [Jogging loop](visual-evidence/runtime-sprites/jog-loop.gif) | Original and repaired Tk frames at 100 ms per beat for review |
| [Motion contact sheet](visual-evidence/runtime-sprites/motion-contact-sheet.png) | All 32 runtime motion cells at 112 × 176 |
| [Side-step comparison](visual-evidence/runtime-sprites/walk-profile-comparison.png) | The reported right-facing frame before and after repair, rendered at 3× |
| [Alpha cleanup comparison](visual-evidence/runtime-sprites/atlas-bleed.png) | Enlarged crops from the illustrated source and cleanup |
| [1280 × 720 desktop walk](visual-evidence/runtime-sprites/desktop-walk-1280x720.png) | The small avatar and full-body view during a synthetic thinking turn |
| [1280 × 720 desktop speech](visual-evidence/runtime-sprites/desktop-speaking-1280x720.png) | A speaking pose during a synthetic viseme event |

The four walks have six distinct beats each, including the opposite support and passing phases. The eight-beat jog alternates support feet and raises both feet during flight. Review caught the advancing shoe overlapping the supporting leg in the last profile frame. Both profile poses now keep the illustrated thigh join and separate the advancing shoe from the standing leg. The source upper-body gestures carry through the motion review.

Both desktop views use the hash-verified runtime atlas for the default gym outfit. The optional atlas falls back to the cleaned source if its file is missing or its hash differs. The seven exercise clips remain quarantined for automatic use. The review GIF exercises the same Tk frame renderer directly.

The [exercise artwork review](runtime-exercise-review.md) provides the separate illustrated gym exercise atlas and the individual frames, contact sheets, GIFs and native screenshots for each category.

The source atlas has SHA-256 `586811aa458606113941c3fdd10dc1d22069e2835a0c21c8b776e0e62637857c`. The revised runtime atlas has SHA-256 `2b2a315224191ee0c37edba699abed95f6a1232b7a6003347466bdadf8aa8342`. The rebuild applies the ten confirmed neighbor-fragment removals, totaling 346 pixels across cells 33, 37, 39, 43, 53–56, 62 and 63, before constructing the motion loops. The 52 cells outside walking and jogging match the cleaned illustrated source pixel for pixel. The follow-up changes cells 37 and 43 from the earlier runtime candidate. [Original sprite repair](https://github.com/BitsTested/Mia/commit/a61c3fe09178917004ec1ee43fc945c6d14a6d29)

### Reference checked

The original JPEG discussion contained three comments and 14 attachment entries at the preflight. The original concept and both current illustrated attachments were opened for visual review. The age-35 board and the five-angle silhouette sheet matched the stored originals byte for byte. The former guided illustration, rendering and expression. The latter guided the silhouette and view consistency. The authoring branch's 2D guide and native atlas are review sources for the later handoff. [Canonical index](../assets/reference/README.md) · [Original reference discussion](https://github.com/BitsTested/Mia/commit/33561853345604c3509b5fcb31aa3a36b1b74e62#commitcomment-213130240) · [Master guide commit](https://github.com/BitsTested/Mia/commit/2e8f4e9)

## Runtime artwork inventory

The fifteen legacy outfit sheets each contain 162 logical cells. They are structurally complete and have artwork outstanding for a consistent canonical wardrobe. The backlog spans idle, four talk mouth sets, four walks, seven exercises, dressing transitions, towel drying and bathroom entry, controls and exit. The procedural private-stage cells are historical. The active private stage uses the separate opaque enclosure and illustrated head. Each legacy sheet reaches the right edge on the final exit frame, where the source moves the figure across the cell.

| File under `assets/sprites` | Runtime role and open artwork |
| --- | --- |
| `character/gym.png` | Default outfit fallback and source for earlier procedural comparison. Needs the complete canonical gym wardrobe export. |
| `character/gym-jacket.png` | Purple sports jacket. Needs canonical jacket fit, animation and speech. |
| `character/gym-teal.png` | Teal training set. Needs canonical training fit, animation and speech. |
| `character/business.png` | Charcoal suit. Needs canonical suit fit, animation and speech. |
| `character/business-navy.png` | Navy blazer. Needs canonical blazer fit, animation and speech. |
| `character/business-skirt.png` | Blouse and skirt. Needs canonical skirt movement, animation and speech. |
| `character/casual.png` | T-shirt and jeans. Needs canonical casual fit, animation and speech. |
| `character/casual-hoodie.png` | Hoodie and joggers. Needs canonical fabric shapes, animation and speech. |
| `character/casual-dress.png` | Day dress. Needs canonical dress movement, animation and speech. |
| `character/sleep.png` | Lavender pajamas. Needs canonical pajama fit, animation and speech. |
| `character/sleep-robe.png` | Quilted robe. Needs canonical robe movement, animation and speech. |
| `character/sleep-set.png` | Cotton sleep set. Needs canonical garment fit, animation and speech. |
| `character/layer-bike.png` | Tank and bike shorts. Needs canonical fit and handling for covered transitions. |
| `character/layer-thermal.png` | Thermal base set. Needs canonical fit and handling for covered transitions. |
| `character/layer-cotton.png` | Cotton base set. Needs canonical fit and handling for covered transitions. |
| `character/gym-gba.png` | Approved 84-cell illustrated source. Preserves the source idle, speech, movement and illustrated exercise poses. |
| `character/gym-runtime.png` | Derived 84-cell atlas with repaired walks and jogging. The earlier illustrated exercise cells serve as fallbacks. |
| `character/gym-exercises.png` | Separate 48-cell review atlas for overhead triceps, curls, raises, squats, and both cycling clips. |
| `character/bathroom.png` | Active privacy scene background. The canonical scene requires reviewed room, actor and effects layers with the existing opaque privacy gate. |
| `mia-portrait.png.b64` | Retired four-mouth crop from the earlier trainer display. Current speech art needs complete full-body native detail clips. |
| `mia-walk.png.b64` | Retired 96 × 192 walking sheet still read by the app icon builder. The desktop character uses the illustrated and legacy outfit sheets listed above. |

The web prototype shows the original `assets/reference/mia.jpg` as a static reference illustration. Shipped native detail clips and approved paired packs are absent at this revision. The desktop still displays an enlarged logical fallback where there is no native detail. The inventory covers the tracked runtime asset paths and excludes the art studies under the reference library from the replacement backlog. [Web view](../index.html) · [Desktop routing](../mia_sprite.py) · [Clip and outfit catalog](../mia_character.py)

## Replacement handoff

Use PR #3 to link the owner’s visual approval and the full Git commit for the master source. Include a contact sheet showing the clothed 2D frames at both render sizes, with the angle, origin, ground contacts, garment layers and prop registration. This allows the runtime review to use the exact assets the owner saw. The privacy compositor has its own acceptance path for the room, head or actor, opaque enclosure and effects.

Put complete clips under `SOURCE/<outfit>/<clip>/1x/00.png` and `SOURCE/<outfit>/<clip>/4x/00.png`. Use static RGBA PNGs at 112 × 176 and 448 × 704, with one registered origin and at least one logical pixel of transparent margin on every side. Use the catalog's frame counts and zero-based names. Preserve the approved stance baseline and leave clearance during airborne frames. Export native detail from the art source.

```sh
python tools/pack_runtime_art.py SOURCE review-output --source-revision FULL_MASTER_COMMIT_SHA
```

With Pillow, this stages one archive per outfit and a `candidate.json` registry with the master revision and both strip hashes for every clip. Staging fails on missing frames, incorrect sizing, a clipped alpha border, private-stage input, and a detail strip that is an exact enlargement of the logical strip. Runtime loads bounded clip strips directly from the outfit archive. No image library is required in the installed app.

After visual approval, place the reviewed archives in `assets/sprites/replacements/` and save the reviewed registry as `approved.json`. Include the exact registry and approval record in GitHub review. Both renders switch per clip after both hashes and both Tk decodes pass. The small avatar uses the logical cells. The full-body view uses detail where the interaction allows it, including covered outfit changes with a complete detail sequence. A missing or damaged pair falls back for the whole clip in both views. The ordinary loose-detail path is `assets/sprites/detail/`, with compatibility for earlier local installations. Full wardrobe packages belong in separate distribution assets within the existing updater limits. [Packaging commit](https://github.com/BitsTested/Mia/commit/f2f76f6a034d1c81cf3c6277322ba1a288e548a0)

## Regression record

- Linux Python 3.12.14 passed 166 unit checks, 21 art tooling checks and 11 JavaScript core checks. The artwork suite verified the rebuild pixel for pixel, silhouette isolation, shoe separation in both profile reach poses, alternating jog support, hash activation, and incomplete-pack rejection.
- The structural audit checked 2,514 nonempty source cells across 16 atlases and separately checked the 84-cell runtime derivation. All derived cells have internal bounds and one eight-connected silhouette. The inventory records the 15 inherited exit-frame edge contacts.
- The Linux native Tk run verified all four walk timelines, both renderer scales, all visemes, private-stage opacity, wardrobe transitions, conversation locking, profile switches, rollback relaunch, and the 125% and 150% layouts. Pair validation used synthetic sprite strips. Desktop speech and model I/O used fixtures.
- The installed-updater check is blocked by the pre-existing 40 MiB source-download cap. The unmodified branch base already produces a 59,236,918-byte ZIP. The Windows Python 3.12 native desktop step passed on the sprite commit before the updater check stopped the job. Owner Ally acceptance and approval of the replacement model are pending. [Windows and Linux Actions](https://github.com/BitsTested/Mia/actions/runs/47232202263) · [Initial failure log](https://github.com/BitsTested/Mia/actions/runs/47231320336)

The structural audit and motion previews can be reproduced with Pillow and a local display.

```sh
python evaluate_animation_cells.py animation-audit
python -m unittest discover -s tools -p test_runtime_art.py
python tools/review_runtime_sprites.py review-output
MIA_TEST_SCREENSHOTS=screenshots python evaluate_desktop.py
```
