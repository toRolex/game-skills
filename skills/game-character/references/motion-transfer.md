# Track video and bake a Blender action

## 动作参考

先查项目已有参考与 `review/web-motion/` 中的成片和待办：优先复用合用的已有三维参考或视频片段；有匹配的待办时先续取，提交状态不明时先核实原任务，不重复提交。确认缺少合用参考或用户指定生成新片时，按下方流程摆首尾帧并生成；基于已有片段续拍时，先核对提示词与时长，用户设了确认点时先展示材料并等待批准，再按[导入与续取](#导入与续取)提交并按正常速度验片。

**已有三维参考**时，转到侧面和背面看清重心、手腕弧线与遮挡。按项目角色和操作节奏重排关键姿势，横移时检查手臂 IK。进出冲刺等成对过渡可复用已有动作片段，检查两端衔接。

**缺少合用参考或用户指定生成新片**时，在 Blender 或引擎里复用项目角色、骨架、手模、道具和游戏相机。研究动作优先用有地面尺度的中性白盒。依赖地形、遮挡或场景交互时，直接复用相关关卡几何，避免重搭布景。

先按请求定义动作结束时画面里能看到的结果，再摆首尾帧。比如要求人物倒地，尾帧应看清全身落地停稳，接触和失衡在中间。保持游戏视场角，允许视线跟随动作。用第二视角检查支撑点、悬空与穿插。

提交前对照首尾图、提示词与时长，确认覆盖同一段完整动作，留出反应和收势时间；用户设了确认点时，先展示材料并等待批准再提交。确认后交给支持首尾帧的视频模型生成连续动作（见[导入与续取](#导入与续取)）。按正常速度验片，检查接触、道具连续性和最终姿势，剔除靠切镜或镜头移动跳过动作的片段。

**回到游戏**，标出参考中预备、接触、释放和收势的帧号，按这些节拍手摆或用下文的追踪结果驱动骨架。在实际关卡对齐接触帧，同视角并排看参考与实机，每轮修最明显的偏差再复拍。用真实输入检查镜头锁定、取消和控制交还，随实录指出哪段参考改变了哪处动作。

### 导入与续取

在游戏根目录运行 [web_motion.py](../scripts/web_motion.py)。`receive` 可离线直接导入，也可接收网页回传。每条原片和 `ffprobe` 记录都保存在独立的 `takes/take-*/` 目录。

```sh
S=.agents/skills/game-character/scripts/web_motion.py
python3 "$S" receive review/web-motion/reach-v1 clip.mp4
```

用视频模型生成或续拍参考时，先读取 `video-use`，运行 `python3 "$S" models` 核实能力。新片用 `generate JOB --first first.png --last last.png --options shot.json` 提交到新目录（多参考图改用多个 `--ref`）；续拍把原任务 `receipt.json` 中的 `id` 写入 `shot.json` 的 `extend_from`，用 `generate NEW_JOB --options shot.json` 提交到新目录。把提示词和模型参数写入 `shot.json`，密钥和地址留在 `video-use` 的私有配置中。只发送获准的素材，仅使用已配置服务，不自行转付费云接口。用户指定网页或未提交且服务不可用时，走[网页交接](#网页生成与回传)。

断线后确认旧进程已退出，运行 `python3 "$S" resume JOB`。已有任务 ID 时只续取。缺 ID 时先核实原任务，只有确认原服务仍识别同一幂等键，才用 `resume JOB --replay`。旧版任务缺收据且无 ID 时停止重放。合成片仅供动作研究，不能作为实机证据。

### 网页生成与回传

沿用已有交接包。新任务按网页实际槽位和上传顺序交付编号、ZIP、原件、设置和分框提示。无尾帧槽则留作验收，无负面框则合并必要约束。只报核实的费用。用户自行登录、提交并决定付费重试。回传按画面和笔记匹配原任务，只有歧义时才问编号。

## Choose a tracking spec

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
