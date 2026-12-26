---
name: game-architecture
description: Plan or audit playable 3D spaces, from streets and connected buildings to rooms, furniture, doors, player clearance and camera sightlines. Use for spatial design and traversal checks.
---

# Game architecture

Use the brief, agreed layout and adjacencies, routes, controller and camera. For advice, use existing evidence and reply in chat. Stop plans at the spatial study. Take builds and repairs through engine import and play.

For playable world builds and multi-zone handoffs, use [world building](../game-lookdev-loop/references/world-building.md) if installed. Keep layout-only work scoped to the spatial study.

## Block out the route

Set metric origin, floor datum, axes and camera height. Separate measurements, estimates and gameplay adjustments. Use permitted references for massing, street transitions and human scale. Invent original geometry for fictional places. Mark entry, first landmark, visible exit and tightest turn.

Use [scale and circulation](references/scale-and-circulation.md) for dimensions. Compare only open alternatives. Lock the plan before detailing. Add elevations, sections or eye views for height, occlusion and overhangs.

Block out the connected route in one coordinate system. Walk it before dressing. Set finish targets from shared threshold cameras. Resolve conflicting windows, corners or curbs before splitting work. Use lookdev comparisons where available. Check seams in both directions.

Own the envelope, circulation and world transforms. Give prop modeling local origin, size, travel and clearance. Move instances in the scene. Change shape, pivots and LODs in the reusable master. Check assemblies at both travel extremes.

## Check each floor

Use a separate file per floor and a fresh output folder. In the [plan](scripts/check_space_plan.py), split irregular zones into nonoverlapping axis-aligned rectangles in metres. Centre each door on a shared edge that fits its full width. Other boundaries are solid. Supply real walking polylines, obstacles and sightlines. Adapt example thresholds to the controller. Split large plans across sheets.

Run from the game root. Adapt each example before checking.

```sh
S=.agents/skills/game-architecture/scripts
uv run --no-project python "$S/check_space_plan.py" --example-spec
uv run --no-project --with 'pillow>=10.1' python "$S/check_space_plan.py" space_plan.json --render-png review/plan.png --json review/plan.json
```

Inspect labels, openings, green routes and blue sightlines. Resolve failures or document model limits. Without PNG, omit Pillow. Offline use cached packages with `uv run --offline` or project Python with Pillow.

## Check the assembled geometry

Read [seams and materials](references/surface-and-seams.md) for thresholds, facade joins and grade changes. Convert engine units and axes. Audit the source and export when available. Give [Blender](scripts/audit_arch_blender.py) sole-height XYZ waypoints, a step smaller than the narrowest hazard, and camera positions and targets.

```sh
S=.agents/skills/game-architecture/scripts
uv run --no-project python "$S/audit_arch_blender.py" --example-spec
blender -b --factory-startup --python-exit-code 1 -P "$S/audit_arch_blender.py" -- \
  --input scene.glb --spec arch_spec.json --render-dir review/views --json review/scene.json
```

Match reported checks to every intended path and camera. Mark absent routes or cameras unverified even on a passing report. Inspect scale, triangle budget, near-coplanar surfaces, support, headroom, torso gaps and sightlines. Check every plan and view for obstructions, light leaks, unclear entrances and clipping.

## Play the route

Samples cannot establish continuous collision, navigation or door motion. In the target build, traverse both ways with real controls and camera under relevant lighting. Test closed and moving doors, stairs, corners, furniture gaps and camera lag. Record specs, captures, device, frame times, failures and untested cases.
