# From one reference to a playable world

Use this sequence for world production. For plans, describe the stages and release criteria only. For a single scene, finish with the lighting pass on that scene. Reuse approved work and evidence from the same build. Keep project limits on tools, reference rights, staffing and cost.

## 1. Prove one view in play

- Pick a representative approach, interaction and turn. Start with the user's references and approved geometry. If the look is open, use [art direction](../../game-art-direction/SKILL.md). Generate an ideal view with the permitted image tool when a target is missing. For a new concept, block it out in the game engine. For existing geometry, start from the playable blockout capture. Defer NPC dressing unless it affects the shot or play.
- Lock the player camera, projection, FOV axis, time and exposure. Keep the original reference, generated target and engine captures separate. [Calibrate the target](target-synthesis.md) against the agreed layout. Reject a generated door, window or light source that contradicts the plan or adjacent view. Correct the target before building to it. With no permitted generation path, compare to supplied material directly and report the gap.
- **Repeat without waiting for a new prompt.** Capture the actual build, inspect it beside the target, identify the largest visible mismatch and change its source. Check geometry and scale before materials, lights and shadows. Recapture the same view, compare with the best prior result and replay the approach and turn. Keep improvements that preserve play. If the same gap persists, change the hypothesis or production method.
- Apply [scene review](scene-match.md#independent-review) before scaling the look. Include an unused reverse angle and continuous input. Return failures to the owner, repeat the loop and replace any reverse view used for tuning. Respect owner approval, independent review and agreed time limits. At a limit or blocker, keep the best verified build and name the unmet criteria. Offline previews alone cannot release the look to the whole map.

## 2. Share one map, split the views

1. Build the full connected blockout in Blender or the project's equivalent. Walk it using [layout and clearance checks](../../game-architecture/SKILL.md). Freeze one map revision, coordinate system and route. Capture player-height views within each zone and through shared boundaries in both directions. Save each camera pose, FOV, landmarks and adjacent view IDs.
2. Use each screenshot as the layout input for its own detailed image target. Keep the same visual reference across zones. Check silhouettes, openings, occlusions and object positions across neighbors. If the blockout changes, recapture affected shots and replace stale targets.
3. Where authorized, assign a separate subagent to each independent view, batching to available capacity. Map every view ID to a worker and writable objects before dispatch. Include the shared revision, camera, target, original references and expected engine replay. Assign each shared object or seam to one writer. Other views reference it and report conflicts. One integrator owns the assembled map, global lighting and build. Without parallel workers, process the same views sequentially.
4. **Share the asset bank while building.** Search the [catalog](../../game-modeling/references/asset-selection.md) and in-progress claims before modeling. Claim a missing master once. Publish its stable name, thumbnail, source, scale, anchors, variants and rights as soon as reusable. Other views instance that master. Have one owner refresh the catalog with **all** roots together and confirm another view can find the asset. Partial refreshes drop omitted roots.
5. Build editable geometry for each view and run the same capture and repair loop as in stage 1. The integrator supplies engine captures when workers only have authoring tools. Merge and walk across boundaries both ways. Approach, interact and turn back. Route duplicate props, exposed backs, gaps and blocked paths to their source owners. Replay affected neighbors after each fix.

## 3. Finish lighting on the assembled map

Capture the merged baseline before changing global light or post effects. Check sky and bounce light, water reflections, aerial perspective, exposure adaptation and grading against the reference. Try restrained mist over water only where motivated. Toggle each proposed change on the same route. Reject effects that hide incorrect geometry, lose landmarks or break continuity.

Replay stops, turns and indoor/outdoor crossings under relevant lighting states. Check cost and fallback using [in-play verification](../SKILL.md#verify-in-play). Revisit the original view and a fresh reverse angle after the final merge. Hand off the build, reference and target provenance, before/after frames, route recording, shared asset changes, independent findings and outstanding gaps. Keep engine and target-device claims separate.

## Sources

[Chaz M, 03:39](https://www.youtube.com/watch?v=-0jN9buYPJE&t=219s) covers the single scene, [04:15](https://www.youtube.com/watch?v=-0jN9buYPJE&t=255s) the shared blockout and asset bank, and [05:10](https://www.youtube.com/watch?v=-0jN9buYPJE&t=310s) the finishing pass. His [production thread](https://x.com/chazm_ball/status/2134100347761177019) describes independent scoring. Held-out views, ownership rules and replay checks are project safeguards. No fixed pass count or universal score is implied.
