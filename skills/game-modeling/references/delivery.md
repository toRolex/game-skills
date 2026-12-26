# Verify the exported model

## GLB and LODs

```bash
S=.agents/skills/game-modeling/scripts
uv run --no-project python "$S/check_glb.py" case.glb --spec spec.json --json report.json
uv run --no-project python "$S/check_glb.py" case.glb --spec spec.json --lod far.glb far.json --json levels.json
```

[check_glb.py](../scripts/check_glb.py) validates GLB 2.0 triangle meshes with embedded geometry, float attributes, and embedded PNG or JPEG images. Validate an unpacked export before Draco, meshopt, quantization, or GPU instancing, then test the compressed file in its consumer. The validator reads rest transforms only, before skinning or animation.

Keys beyond `--example-spec` (unknown keys fail):

- Extents in Blender metres: `width_m` (X), `length_m` (Y), `height_m` (Z), checked against `size_tolerance_m`.
- Hierarchy and pivots: `parents` (`{"child": "parent"}`) for direct parents, and `positions` for pivots, sockets, and attach points.
- Exceptions and strict flags: `"allow_transforms": ["axle"]`, `"allow_tiled_uvs": true`, `"require_uvs": false`, `"require_tangents": true`, and `"require_pbr_maps": true` (requires assigned materials plus base color, metallic-roughness, and normal maps on every material). Without `require_pbr_maps`, unassigned primitive materials pass silently. Verify every exception in the target engine.
- `--lod FILE SPEC` checks decreasing triangles, world bounds, and level 0's `positions` (type, parent, world position) against the lower level's tolerances. Inspect engine-generated LODs directly in the engine.

## Reopen in Blender

Run [inspect_model.py](../scripts/inspect_model.py) in background Blender with `--python-exit-code 2`:

```bash
S=.agents/skills/game-modeling/scripts
blender -b --factory-startup --python-exit-code 2 -P "$S/inspect_model.py" -- case.glb clay --render clay --views front rear right top quarter
blender -b --factory-startup --python-exit-code 2 -P "$S/inspect_model.py" -- case.glb open --action hingeAction --render material --frame 12 --pair lid body --frames 1 12
```

- Camera axes are `front` `+Y`, `right` `+X`, and `top` `+Z` (square ortho, transparent PNG). Reuse `--size`, `--span`, and `--center X Y Z` from `report.json` across passes. Run `--render stripes --shift 0` and `--shift 0.25` for curved reflections. Open full silhouettes and close details. A passing render confirms framing and file output only.
- Select clips by imported NLA track name via `--action` (`--clip`), writing each clip to a fresh directory. Omitting `--action` keeps Blender's default pose. Check `action`, `available_actions`, and the frame range.
- `--pair MOVING OTHER` tests polygon overlap at integer frames only. It can flag intended grazing contact and misses full containment and between-frame collisions. Refine fast motion with subframes in Blender and verify clearances in the engine.

## Target engine

For a rigid GLB in Godot 4, import it in an isolated project with the target import settings and run [check_godot.gd](../scripts/check_godot.gd) against the passing `check_glb.py` report for that file:

```bash
godot --headless --path . --import
godot --headless --path . --script "$S/check_godot.gd" -- res://case.glb "$PWD/report.json" hingeAction lid
```

Omit the last two arguments for a static asset. The script checks named nodes, mesh presence, direct parents, world origins, and rest bounds within 0.1 mm, plus transform change across 24 samples for the optional clip and node. Pass a separate report per LOD. Add a project test when custom importers rename nodes, quantize geometry, or merge surfaces.

Import through the real project pipeline into an isolated scene. Inspect hierarchy, units, forward axis, sockets, collision shapes, materials, normal maps, transparency, and mip behavior. Place beside a known-scale object under the real gameplay camera, FOV, lighting, controls, LOD switches, and representative instance count. Test pickup or seating contact, open and close cycles, and simultaneous motions. Record scene, camera, state, and device in captures. List outstanding engine checks when only Blender is available.
