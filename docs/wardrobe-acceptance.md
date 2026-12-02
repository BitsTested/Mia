# Shared avatar and wardrobe acceptance specification

Owner hardware feedback (v0.7.0-dev): changing outfits changes the small avatar only, appears as recolored walking frames, has very few clothing choices, and never changes the speaking portrait. This is a failed visual feature, not a completed wardrobe.

## Shared state
Both renderers must read a single active outfit identifier from the active profile. Persist a completed outfit locally across new chat and restart; do not persist half-completed dressing. A profile switch cancels any animation and restores that profile's outfit. Do not change outfit while merely thinking or speaking.

## Initial wardrobe target
At least three independently drawn outfit choices in each category:
- Gym: black training shirt/leggings; purple sports jacket/leggings; teal training shirt/joggers.
- Business: charcoal suit; navy blazer/trousers; blouse and tailored skirt.
- Casual: T-shirt and jeans; hoodie and joggers; casual day dress.

These are proposed art direction defaults, not existing assets. Each outfit has a unique identifier shared by both renderers. A category shuffle selects among complete outfits in the category, excludes the current outfit when alternatives exist, and commits to that selection for the entire animation. A general shuffle can select across categories. No arbitrary recoloring of facial features, hair, skin or footwear. Direct outfit selection remains possible.

## Required actual artwork
For every enabled outfit: four-direction overworld walk/idle frames, full-body high-resolution idle and talking mouth frames, and consistent activity frames. No clipped head-only portrait. Dedicated dressing actions must depict reaching for clothes, putting on the garment, adjusting it and completing the outfit; walking loops are not dressing animations. Use covered intermediate attire and a private shower sequence, then towel/fresh clothing. High-resolution and small sprite must depict the same stages. Do not enable an outfit unless its required artwork is present.

## State and regression
Idle -> thinking (one selected activity) -> speaking (full body; actual audio) -> optional clothing-change sequence -> idle. New prompts, updates and profile switching remain locked during speech/dressing. A canceled sequence restores previous outfit. Voice playback failures do not falsely report completed dressing. Replay must not change outfit or regenerate dialogue. Maintain existing memory, voice and update regression gates.

A catalog and plan are not evidence of delivered animation. Require actual native desktop screenshots and frame-sequence checks of all enabled outfits, complete head-to-toe framing at Ally resolution, synchronized outfit IDs between views, repeated shuffle selection, no accidental appearance changes, cancellation, restart and profile isolation. Do not label this feature complete until artwork and renderer integration pass these checks.
