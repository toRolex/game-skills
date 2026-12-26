# Track video and bake a Blender action

Use permitted constant-frame-rate (CFR) footage from a fixed camera. Pick visible textured features on the wrist, prop, or contact points in the first selected frame. Pixel coordinates use top-left origin (+x right, +y down). Mark the same physical point across views.

Choose one spec format for `take.json`. Frame 1 is the first decoded frame. Use source frame numbers everywhere (depth keys, overlays, Blender timeline).

- **Image only.** Single view without depth. Outputs `xy_px` only (Blender rejects it). Use timing and image arcs to pose the rig by hand.

```json
{"points": {"Wrist.R": [438, 273], "Handle": [510, 310]}}
```

- **Constrained single view.** Give every point positive optical-axis depths in meters spanning the first and last selected frame (linearly interpolated). Report the source of assumed depths because many 3D motions fit one 2D view.

```json
{
  "points": {"Wrist.R": [438, 273]},
  "focal_px": 950, "principal_px": [640, 360],
  "depth_m": {"Wrist.R": [[1, 1.2], [16, 1.6], [25, 1.5]]}
}
```

- **Stereo.** Synchronized, horizontally rectified left and right views with matching intrinsics. Verify sync on a sharp event because matching frame counts cannot prove sync. Set `baseline_m` to horizontal camera separation (`depth = focal_px * baseline_m / disparity`). Small disparities amplify pixel noise.

```json
{
  "points": {"Wrist.R": [438, 273]}, "right_points": {"Wrist.R": [362, 273]},
  "focal_px": 950, "principal_px": [640, 360], "baseline_m": 0.12
}
```

Both 3D modes assume undistorted square pixels. Measure `focal_px` and `principal_px` after any crop, scale, or rectification.

## Track from the game root

Run [track_motion.py](../scripts/track_motion.py) with fresh output paths. Add `--right right.mp4` for stereo, or omit `--overlay` to skip PNGs.

```sh
S=.agents/skills/game-character/scripts
uv run --no-project --with 'opencv-python-headless>=4.8,<5' python "$S/track_motion.py" \
  --video left.mp4 --spec take.json --json review/take.json --overlay review/marks
```

Check markers at playback speed near contact. Optical flow can miss slow drift or swap onto similar textures, and failed runs leave partial PNGs in `--overlay`.

- **Lost marker, cut, or occlusion.** Stop early with `--end`, then resume in a new take with fresh outputs, `--start`/`--end`, fresh seeds at `--start`, and updated `depth_m` keys. Pose unrecoverable gaps manually.
- **Frame count mismatch.** Stream copies can hold hidden pre-cut frames. Confirm the last continuous frame visually and pass an explicit inclusive `--end`.
- **Variable or missing timestamps.** Convert to CFR first (`ffmpeg -n -i source.mp4 -an -vf fps=30 cfr.mp4`), match both views, and recheck sync, seeds, and contacts. Establish timing before tracking if timestamps are missing.

Convert a complete `stereo` or `constrained` take into a Blender target scene with [motion_blender.py](../scripts/motion_blender.py):

```sh
blender -b --factory-startup --python-exit-code 1 -P "$S/motion_blender.py" -- \
  --input review/take.json --out review/take.blend
```

## Fit the take to the rig

Open `review/take.blend`. It holds the `Reference` camera and animated Empties parented under `Motion Alignment` (`xyz_m` relative to left camera: +X right, +Y forward, +Z up). Match the rig to 1 Blender unit per meter because baking copies world coordinates directly.

Compare start pose, contact, and release against an appended rig copy if needed. Move and rotate `Motion Alignment` to align floor and reach. Fix drift on each Empty while keeping it parented under `Motion Alignment`, then save `review/aligned.blend`. Trim the scene's `frame_start` and `frame_end` if needed, because baking ignores preview ranges.

## Bake and replay in Blender 4.5

Choose a disconnected, location-unlocked control bone per point on a local armature in Pose Position (mute active NLA tracks, avoid location drivers, use no action or a single-slot action). Each target drives the bone **head**, so fix feature-to-joint offsets on the Empty first. Enable IK and pose pole controls before baking.

```sh
blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P "$S/bake_motion.py" -- \
  --take review/aligned.blend --rig hero.blend --armature HeroRig \
  --map Wrist.R "Hand IK.R" --action Reach --out review/reach.blend
```

Repeat `--map TARGET BONE` for extra controls such as pole targets. Pass `--take review/take.json` only when raw 3D coordinates already match rig space.

[bake_motion.py](../scripts/bake_motion.py) writes a new `.blend` that preserves the original action, copies unmapped channels into the new action, and writes linear location keys on mapped controls. If a constraint pulls a control head off target beyond 0.0001 units, fix control space or pick another control.

Reopen `review/reach.blend` and play `Reach` at source speed from a second angle. Passing the baker proves only control head placement, not IK reach, elbow pole stability, or mesh contact. Key hand rotation, fingers, weight shifts, and foot plants, then run [the contact audit](rig-weights-and-motion.md) on the deforming mesh and grip bone tails. Report mode, edits, mapping, action, range, and unresolved contacts, and verify the exported clip in the target engine separately.
