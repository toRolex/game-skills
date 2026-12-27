# Track video and bake a Blender action

## 网页生成与回传

游戏制作中需要新生成视频时，默认由用户在网页生成。Agent 负责准备全部输入和接收成片，不代登录、上传、提交、调用付费接口或重试扣费。已有合用的参考视频直接进入检查。用户只发回一段视频时先查待办，不要重新发包。其他用途如过场或特效参考也用同一交接方式，按镜头需要准备素材和验收条件，回传后接回原任务。

### 发给用户

1. 动作参考用项目里的真实角色、手模、衣袖、道具和场景摆好起止姿势。在 Blender 或引擎里从同一锁定机位渲染首尾两张原尺寸 PNG，保持 FOV、宽高比、灯光和物件位置连续。核对左右手、接触点、遮挡和握持，去掉 HUD 和调试标记。另需角色、物品或动作参考时一并备齐可外传的文件。缺资产先在项目内补齐或说明具体缺口。
2. 按用户选的网页和模型核对实际输入槽。给一套可直接照填的设置，写明入口、模型版本、模式、上传顺序、每个文件对应的槽位或引用标签、比例、分辨率、时长、生成数量、声音、运镜，以及页面提供的帧率、种子、参考强度和其他开关。保留默认值也要写明。区分网页控件和写进提示词的要求。没有尾帧槽时说明限制，尾图留作验收对照，不能当作已锁定的终点。没有负面框时把必要约束并入主提示。只对已核实的费用报价。
3. 写完整可粘贴的提示词，明确谁用哪只手、物件从哪里到哪里、按秒划分的预备、接触、发力、释放和收势，保留必要停顿。指定固定镜头、单次连续动作、物体数量和背景稳定，排除切镜、变形、滑动和额外肢体。按动作取舍。生成视频的节奏可与实机不同，单独记录游戏内目标时间。
4. 从游戏根目录为每个动作和修订使用独立目录。用 [web_motion.py](../scripts/web_motion.py) 打包。下面的变量由 Agent 填好，`resume` 只在本机保存，记录项目、任务、场景与骨架路径、机位、帧号、接触事件、验收标准和下一步。按实际输入槽为每个附件重复一次 `--upload`，纯文生视频省略图片参数。仅网页有对应控件时加 `--negative`。

```sh
S=.agents/skills/game-character/scripts
job="review/web-motion/$action_version"
uv run --no-project python "$S/web_motion.py" pack "$job" \
  --upload 首帧 "$first_png" --upload 尾帧 "$last_png" \
  --settings "$settings" --prompt "$prompt" --resume "$resume"
```

打开 `send/settings.txt` 和打包后的图片，对照槽位检查 ZIP。回复中直接给出编号、ZIP 和每个原文件的可下载链接、逐项设置、分框可复制的提示词，以及“生成后直接把原视频发回这里即可”。不让用户找本机路径、写提示词、解读变量或制作配置。多动作同批交付，只有可能混淆时才请标明编号。只暂停依赖视频的步骤，继续其他可做工作。

### 收到用户的视频

在 `review/web-motion/` 按对话、编号和画面匹配 `send/` 里的首尾图与 `resume.txt`。跨会话也按此恢复。只有多个动作无法区分时才问对应关系。用原附件路径接收，同一动作可一次传多个候选。

```sh
uv run --no-project python .agents/skills/game-character/scripts/web_motion.py receive "$job" "$video"
```

工具用 ffprobe 解码计帧，把原片和实测信息分别保存在 `takes/take-*/`。接收成功只代表可读。对照原图看首尾帧、接触前后和完整回放，核对时长、帧率、画幅、镜头漂移、切镜、手指与道具连续性。记录选中的片段和理由到本地 `resume.txt`。保留原件，能剪裁、转恒定帧率或手动补姿的由 Agent 处理。全部不可用时给具体失败时刻和修订后的完整交接包。

动作参考按下文继续跟踪或按节奏手摆三维关键帧，复核第二机位和实机中断、恢复控制。把原片当运动参考，不能直接替代可操作的角色动画。将完成情况或剩余阻塞写回同一记录。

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
