---
name: game-character
description: Create or verify game characters, rigs and animation. Use for turnaround views, skinning, contacts, 从动作视频提取轨迹, reconstructing editable 3D targets, or baking tracked positions onto Blender rig controls.
---

# Game character

Check the existing rig, clips, and project conventions first. Identify stage, body plan, camera, scale, bind pose, skeleton, target engine, and budgets. Keep advice-only requests read-only in chat. Audit existing rigs from their original bind and animation data.

For footage, tracked 3D points, or a Blender control bake, follow [video tracking and motion transfer](references/motion-transfer.md). Map each tracked point to a movable control bone by hand and verify the saved action on the rig before testing in game.

Own the rig, deforming clothing, animation, and contact timing. Rigid gear uses the model's local attachment transform and agreed socket and camera convention. Report a wrong pivot to the model owner instead of compensating in the rig.

## Turnaround and proportions

For new characters, follow [turnaround and anatomy](references/turnaround-and-anatomy.md). Choose a natural bind pose for the anatomy. For winged creatures, check both extended and folded silhouettes, splitting into separate meshes only when one rig cannot handle both.

Run [align_turnaround.py](scripts/align_turnaround.py) from the game root into a fresh output directory. For white subjects supply transparent margins and use `--transparent`. Inspect pale edges.

```sh
S=.agents/skills/game-character/scripts
uv run --no-project --with 'pillow>=10.1' python "$S/align_turnaround.py" \
  --front front.png --back back.png --left left.png --right right.png \
  --out-dir review/views --prefix hero --json review/views/report.json
```

Use `uv run --offline` with cached wheels or a project Python with Pillow. Inspect `hero_align_check.png` at full size. Matching height and aspect ratio do not prove consistent face, profile, hand count, or limb layout.

When hands or body stay implausible, compare a compatible licensed base against sculpting, then fit original clothing and accessories. For unfamiliar gestures, pose first and last contact in Blender, study a permitted motion reference for timing and arcs, reconstruct intermediate poses in 3D, and verify contact from a second angle because single-view video leaves depth ambiguous. Test approach, grab, release, interruption, and return to player control in game. Reuse or blend licensed clips only after verifying them on the target rig.

## Rig and animate

Follow [rig weights and motion](references/rig-weights-and-motion.md) for joint placement, skin weights, contact windows, and visual critique. Rig first-person hands at gameplay FOV (grip, wrist roll, near-plane clearance, interaction transitions). For NPCs, check gaze, expression, cloth, foot planting, stride, and root motion. Derive vertex influence limits from the target runtime.

```sh
S=.agents/skills/game-character/scripts
uv run --no-project python "$S/audit_character_blender.py" --example-spec
blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P "$S/audit_character_blender.py" -- \
  --input hero.blend --spec char_spec.json --render-dir review/rig --json review/rig.json
```

Adapt `--example-spec` to real bone names, units, and action, omitting animation fields for a static audit. See [rig weights and motion](references/rig-weights-and-motion.md) for `head_bone`, `head_exclusion_groups`, `sole_group`, and `prop_contacts`. Inspect every bind view and motion-blur-off frame PNG for pinching, cloth intersections, slipping, hovering, and playback-speed arcs.

Hand off source and exported assets, rig, action, sample range, reports, renders, and known gaps. Recheck in the target engine after compression or retargeting, keeping Blender audit evidence separate from runtime evidence (including interaction transitions and real camera).
