# Visual reconciliation candidate (development only)

This branch separates the intentionally small GBA avatar from the detailed full-body display. It does not contain replacement character artwork. Existing frames remain the fallback.

## Native art input contract

- Create original, clothed fictional MIA artwork at 448 x 704 RGBA PNG per frame (4x the legacy logical cell). Use one canonical head, body, proportions and baseline across outfits. Keep the full figure and props inside the transparent frame.
- Place a complete clip in `assets/sprites/detail/<outfit>/<clip>/00.png` and subsequent zero-padded numbered frames. Outfit IDs and counts come from mia_character.py; idle and each talk mouth clip need four frames, walks six, exercises eight. Every frame must be genuinely authored at the new resolution; upscaling a legacy sprite is not a replacement.
- A missing, wrong-size or undecodable frame rejects that whole candidate clip at initialization/first use. The small avatar still uses the existing atlas. A detailed frame never changes the outfit ID. Covered dressing and private shower retain their existing dedicated art.
- Keep automatic exercise eligibility, lip-sync, conversation locking, profiles and memory unchanged. No third-party runtime dependency is introduced.
- These optional local files are not a release distribution format. The source updater has a 1,000-file cap; use a validated separately packaged atlas or asset bundle before distributing a full wardrobe. Do not put personal photos or third-party artwork into public GitHub without appropriate permission.

## Required QA

Review real native frames, not only file headers. Check silhouette, limb lengths and joint placement, stable head and feet, consistent outfits across the two views, genuine motion, frame clipping and stray pixels, mouth poses, and 1280 x 720 layout on the Ally. Run the complete regression suite and Windows Python 3.12 native desktop acceptance before merging or release. No hardware acceptance or complete replacement artwork is claimed.
