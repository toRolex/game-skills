---
name: game-art-direction
description: Establish or revise a game's visual identity from player goals, references, and playable art tests. Use to choose a look or write visual design rules. For rendering defects in an already chosen look, use game-lookdev-loop.
---

# Game art direction

Start with one player action, camera and first focal point. Respect existing choices. Give advice in chat. For implementation carry one shot through a playable in-engine sample.

For open choices in layout, scene dressing or copy, apply [antialgorithm](../antialgorithm/SKILL.md) when available. Keep approved references, controls and legibility fixed.

- Fix the intended emotion, quiet background, platform, renderer, controls, viewport, movement and frame budget. Mark assumptions. Reuse the project brief. Create `docs/DESIGN.md` only when requested or required.
- To find visual references, use the [source guide](../game/references/discovery.md#去哪里找). Compare originals by the question they answer and keep viewing rights separate from reuse rights.
- For photos, palettes and mixed light, [measure the reference](references/observations.md). Separate observations from possible mechanisms. Record provenance and permitted use. Exclude private references from distributed work.
- When choosing a first playable scene or a look, use the [first-scene study](references/first-scene.md). Select the action before comparing visual treatments on a fixed route. Vary the visual mechanism beyond tint. Follow the agreed count and approval process. Test settled choices directly.
- For a new world, prove one traversable view before scaling. With a map, derive each target from a player-height blockout preserving shared geometry. For implementation follow [world building](../game-lookdev-loop/references/world-building.md) if installed.

Include a competing signal, real UI and a transition. Can an unprompted player find and read the action at full size, reduced size and in motion? Time the target path. Distinguish concept, editor and substitute-device evidence.

After blind scoring, present tradeoffs and the approved choice or unresolved decision. Give UI and lookdev the same shot, alternatives and palette. For each rule identify its material, light, asset or token, valid range and visible failure. Link reproducible inputs, build, device, captures and remaining risk. Without runtime proof give a provisional brief and the missing check. Send rendering issues to lookdev and spatial issues to layout.
