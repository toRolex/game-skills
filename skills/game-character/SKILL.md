---
name: game-character
description: Create or verify characters, rigs, animation, viewmodels, 片头、过场、预渲染人体与手部特写, 第一人称拿放与日常动作, NPC ensembles, locomotion and facial performance. Use for turnarounds, skinning, contacts, 网页生成动作参考、回传视频续作、从动作视频提取轨迹 or baking tracked targets onto Blender controls.
---

# Game character

Check the existing rig, clips, and project conventions first. Identify stage, body plan, camera, scale, bind pose, skeleton, target engine, and budgets. Keep advice-only requests read-only in chat. Audit existing rigs from their original bind and animation data.

When gameplay animation needs generated motion reference or the user returns a clip, follow [网页生成与回传](references/motion-transfer.md#网页生成与回传). Prepare the actual game renders, uploads, prompts and settings for the user. Resume from the returned footage.

For footage, tracked 3D points, or a Blender control bake, follow [video tracking and motion transfer](references/motion-transfer.md). Map each tracked point to a movable control bone by hand and verify the saved action on the rig before testing in game.

Own the rig, deforming clothing, animation, and contact timing. Rigid gear uses the model's local attachment transform and agreed socket and camera convention. Report a wrong pivot to the model owner instead of compensating in the rig.

## Body and hand shots

For realistic human parts in any camera, including a pre-rendered insert, follow [production before dispatch](../game/production.md#开工与扩量). Use the same character source across shots.

1. Locate the approved body, hands, bind file, weights, actions and loaded variant. Report paths, finger controls and compatibility before assigning shots. Reuse the character or derive a close-up mesh from its rig. When unavailable, evaluate [Humanoit](https://github.com/azakhary/humanoit) or an equivalent licensed rig first. Check character data rights separately from tool code. Give a concrete style or technical reason and a matching camera test before substituting procedural anatomy.
2. Prove one difficult grip on the bare rig with the actual prop. Check thumb opposition, wrist, deformation, sliding and penetration through approach, load and release from the intended and a second angle. Then fit sleeves or gloves and repeat. Share the verified rig, attachment and action IDs before splitting shots. Geometry proxies only establish framing.
3. Study a rotatable reference for timing and arcs. Test lateral IK and transitions where movement drives the arms. For missing motion use [start and end poses](references/motion-transfer.md#网页生成与回传). Verify at speed after import or playback, including cuts and control return where applicable. If fingers still fail, compare rig, weights and grip against the failed take before adding surface detail.

## First-person actions

For a new viewmodel, capture a clean gameplay frame. If the look is open, sketch alternative hand, cuff and tool silhouettes over that same frame. Keep FOV and the interaction target fixed. Choose by grip readability and how much the raised tool hides while moving. Rebuild the pick on the actual rig. Test the bare rig and grip before fitting clothing. Compare the selected combination indoors and outdoors with the HUD on and off. Separate material color from lighting or an overlay that darkens the entire view.

For a physical interaction, trace one object from its resting place to the grip and back or to its intended destination. Agree with gameplay on when possession changes and when the effect commits. Preserve the world pose at handoff. Check both the hand and the original site for duplicates, missing frames or sliding. Try an angled approach and the outer edge of the prompt. If the grip is out of reach, move into a reachable stance along a clear path or prompt the player to approach.

Compare temporary use with intentional equipment. Start empty and holding another item. Interrupt before contact, after commitment and during release. Check the item, resource cost, next input and restored save against the intended outcome. For movement, groups or speaking characters use [runtime motion checks](references/rig-weights-and-motion.md#5-runtime-motion-checks).

## NPC ensembles

Start each role from what a player needs to recognize before hearing a line. Pair a silhouette cue with a characteristic action. Build variants from compatible bodies and clips. Vary posture, timing and clothing where the role motivates them. Stage the cast together at approach distance, hide labels, then swap positions and lighting. If the intended speaker becomes ambiguous, fix the cue before adding face detail. Check [locomotion and performance in play](references/rig-weights-and-motion.md#5-runtime-motion-checks).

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

For unfamiliar gestures, pose first and last contact in Blender, study a permitted motion reference for timing and arcs, reconstruct intermediate poses in 3D, and verify contact from a second angle because single-view video leaves depth ambiguous. Test approach, grab, release, interruption, and return to player control in game. Reuse or blend licensed clips only after verifying them on the target rig.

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
