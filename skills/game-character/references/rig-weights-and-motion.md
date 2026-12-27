# Rigging, skin weights, contact, and frame-by-frame QA

## 1. Core skeleton and joint placement

Author rigs in Blender Z-up (1 BU = 1 m) with the character facing `-Y` and root at `(0, 0, 0)`. Facing `-Y` puts `.L` on rig-local `+X` and `.R` on `-X`, which [audit_character_blender.py](../scripts/audit_character_blender.py) hard-codes for cross-side bleed checks.

- **Humanoid chain (21 to 25 deform bones plus optional fingers and face).** `Root` (on floor, optional for root motion) to `Hips`, `Spine`, `Spine1` or `Chest`, `Neck`, `Head`. Mirrored `.L`/`.R` arms (`Shoulder` or `Clavicle`, `UpperArm`, `LowerArm`, `Hand`) and legs (`UpperLeg`, `LowerLeg`, `Foot`, `Toe` with ball pivot slightly above floor for heel-to-toe roll).
- **Winged creature or bird.** One shared skeleton (`Root`, spine, neck, head, beak, eyelids, wing and feather fan, tail, legs, toes). Disable wing deform bones on the closed-wing idle mesh for crisp folded wings, and bind the open-wing flight mesh to all deform bones.
- **Joints.** Give knees and elbows a 2 to 5 degree pre-bend toward the bend interior so IK poles never flip or lock. Mirror L and R bone heads and tails across `X = 0` (set `symmetry_tolerance_m` to `0.002` for 2 mm accuracy).

## 2. Check skin weights

Run `Limit Total` and `Normalize All` on deform vertex groups, match `max_influences_per_vertex` to the target engine, and tighten `weight_sum_tolerance` (for example `0.02`) when required.

For a deform bone named `Head` (case-insensitive, optional `namespace:`), the auditor screens `weights:head_bleed` by rest-bone proximity. Set `head_bone` for custom names.

For oversized heads, long hair, creatures, or exact shoulder and wing boundaries, paint non-deforming vertex groups over every forbidden region and pass `"head_bone": "Skull", "head_exclusion_groups": ["NoHead"]` to replace the proximity heuristic. Audit exclusion groups on the source `.blend`, because exporters usually drop non-deforming groups. Turn the head and raise arms or wings to verify jaw, glasses, eyelids, and boundary seams visually.

## 3. IK, ground contact, and prop contact

Use the active action or set `action`. Omit animation fields for a static bind audit. Keys not shown by `--example-spec` include `sole_group` inside `stance_windows` and the `prop_contacts` schema:

```json
{
  "action": "Reach",
  "sample_frames": [1, 2, 3, 4, 5, 6],
  "stance_windows": [{"bone": "Foot.L", "frame_start": 1, "frame_end": 5, "sole_group": "Sole.L"}],
  "prop_contacts": [{"bone": "HandGrip.R", "frame": 4, "target_pos": [-0.4, -0.3, 1.1], "max_dist_m": 0.02}]
}
```

- **Sample frames.** Whole-mesh penetration runs only on `sample_frames` (omitting it picks up to six evenly spaced frames). List every integer frame for full review.
- **Stance windows.** Declare each planted interval separately and exclude airborne frames. Each inclusive window checks pose bone **tail** world XY drift from the start of the window and checks the lowest deformed vertex with combined weight at least 0.5 across the foot and its deform descendants. Set `sole_group` for IK controls, blended toes, or paws.
- **Prop contacts.** Place the grip bone **tail** at the socket. Each entry checks world distance to `target_pos` in meters (`max_dist_m` default `0.03`). Add one entry per contact frame for moving props and inspect finger penetration visually.

## 4. Frame-by-frame visual critique (motion blur off)

With `--render-dir`, inspect the four bind PNGs and every sampled frame PNG. Add stance and prop frames to `sample_frames` explicitly because only `sample_frames` are rendered.

1. **Bind turnaround (`bind_front`, `bind_back`, `bind_left`, `bind_right`).** Match the approved turnaround silhouette, confirm feet sit flat on `Z = 0`, and check seams and normal maps.
2. **Joint stress (arm raise 90 and 150 degrees, deep squat, torso twist).** Check shoulder candy-wrapper collapse, armpit pinching, elbow or knee volume loss, and inner body poke-through.
3. **Locomotion and contact.** Check weight shift over the planted foot, heel-flat-toe roll, arm and pelvis counter-swing, and zero floor penetration.
4. **Facial close-ups (if rigged).** Check blink seal without eyeball poke-through, jaw open without cheek tear, and gaze alignment.

## 5. Runtime motion checks

For a complex transition, mark compression, extension and the order of head, chest and hip movement in an authorized reference. Compare [side and rear sheets, then a contact detail](../../game-lookdev-loop/references/review-sheets.md) at matching ticks. Watch old and new at normal speed, then slow both equally (e.g. 0.4×). To locate pops, sample a joint in a consistent space at fixed step h and rank the magnitude of (next − 2 current + previous) / h². Exclude resets. Inspect peaks beside the support change before adjusting an intentional impact.

- **Held items.** Use a permitted moving reference for complex actions. Compare preparation, contact, release and the first controllable frame at matching speed and FOV. Hold aim constant while strafing left and right, then turn in place. Reverse direction, start and stop sprinting, and cancel mid-action. Check inertia, silhouette and when the player can steer again.
- **Ensemble.** Compare body proportions, hair, clothing and silhouettes in the same playable scene at equal camera distance. Swap positions to rule out lighting or background as the only distinguishing cue. Multiple required roles are separate characters, not competing designs for one role. Check the rights to the body, clips and export independently of tool access.
- **Clip reuse.** Map rest pose, axes and scale. Choose a full stride between matching support phases, align root travel to speed, and blend idle, walk, turn and sit on the target rigs. Test upper-body actions over the blend. Inspect feet and clothing on contrasting builds in the assembled scene.
- **Export loss.** Compare the source with the loaded mesh at conversation distance. Where weights, bones or shape keys were dropped, check elbows, collar, seat contact and expression. Follow one voiced line through export, gameplay and interruption. Confirm jaw, gaze and expression follow the correct speaker and reset on exit or skip. Identify any performance retained only in the source.
