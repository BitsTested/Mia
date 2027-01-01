# GBA-style visual upgrade, first pass

The owner rejected the previous procedurally drawn avatar as visually inadequate. The default gym artwork uses cropped, alpha-cleaned, baseline-aligned frames derived from the new character art. Native cell: 112x176. Both renderers use shared outfit and clip routing. Wide views support integer 2x enlargement. Voice events continue to drive four mouth shapes across four gesture poses.

84 packed frames cover idle, speaking, four walking directions, curls, squats, stationary cycling, jogging and lateral raises. Existing cycling, overhead triceps, dressing/shower clips and all other outfits use prior art; these are not upgraded to this quality yet. The native regression checks real rendered frames, transparency, routing, layout, input locking and existing wardrobe behavior.

The original athletic character reference remains the master design. Verify actual animation on the Ally before declaring stable.