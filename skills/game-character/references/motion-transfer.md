# Track video and bake a Blender action

## 动作参考

先查已有素材和 `review/web-motion/` 下的任务。有合用片段直接验片，待取任务用原目录续取，用户回传时匹配[网页任务](#网页生成与回传)。合成片只供研究动作、节奏和接触，不能替代游戏动画或实机证据。

### 准备镜头

研究具体交互时，用项目里的真实角色、手模、衣袖、道具和场景摆起止姿势。在 Blender 或引擎用同一锁定机位渲染，叠图检查背景、灯光、握持和遮挡，去掉 HUD。只发送获准使用的素材。探索动作可从首帧或纯文字开始。

按镜头写 `prompt`。例如手部动作写明左右手、物体路径、预备、接触、发力、释放和停顿的时间，保持固定机位、单次连续动作与稳定背景。项目、场景、骨架、机位、帧号、游戏内目标时间、验收标准和下一步写进本地 `notes`。

### 生成与续取

用户指定网页直接走[网页交接](#网页生成与回传)。否则 Agent 在游戏根目录查模型，按 `capabilities` 选择参数。无配置或服务不可用时，未提交的任务可交接网页。不自动调用第三方付费服务。

```sh
S=.agents/skills/game-character/scripts/web_motion.py
job="review/web-motion/$action_version"
python3 -I "$S" models
python3 -I "$S" generate "$job" --prompt "$prompt" --notes "$notes" \
  --first "$first" --last "$last" --options "$options_json"
```

图片支持 PNG、JPEG、WebP。按模型能力传首图、尾图或两者，纯文字省略两图。默认沿用首图尺寸，可用 `--size` 指定画幅。`--seconds` 支持小数，或用 `--frames` 指定帧数。`--options` 读取 JSON 文件或用 `-` 读标准输入，显式参数优先。

- 多图参考按顺序重复 `--ref "$image"`，在 JSON 里按相同顺序给 `pins`。需要续拍时，原任务加 `--keep-remote`，下次把原目录 `video-id` 文件内容作为 `extend_from` 传入新目录。默认验片入库后删除远端副本。
- 中断后确认原进程退出，运行 `python3 -I "$S" resume "$job"`。没有编号时默认不重投。仅在确认服务支持幂等且原进程的记录仍有效时，才加 `--replay` 用原键和本地存档重放。服务重启或记录过期可能重复生成。不要改动原目录或切换服务。
- 用户级 `~/.config/game-skills/video.json` 可由 `VIDEO_API_CONFIG` 指向其他绝对路径。字段为 `base_url`（含 `/v1`）、`api_key_file`（绝对路径）和可选的 `model`。配置和密钥都用项目外的普通文件，权限 `0600`。只把生成参数放进 `--options`。

### 网页生成与回传

沿用已打包的网页任务。新交接时核对用户选定的网页、模型版本、模式、输入槽和上传顺序。写明比例、分辨率、时长、数量、声音、运镜以及页面提供的帧率、种子、参考强度和默认值。没有尾帧槽时尾图只供验收。没有负面框时将必要约束并入主提示。只报已核实的费用。用户自行登录、上传、提交和决定付费重试。

每个附件对应一个 `--upload`，纯文生视频省略图片参数。有负面框才加 `--negative`。过场或特效参考按镜头需要准备素材和验收条件。

```sh
S=.agents/skills/game-character/scripts
job="review/web-motion/$action_version"
python3 -I "$S/web_motion.py" pack "$job" \
  --upload 首帧 "$first_png" --upload 尾帧 "$last_png" \
  --settings "$settings" --prompt "$prompt" --resume "$notes"
```

核对 ZIP 中的 `settings.txt`、输入图与槽位。给用户编号、ZIP 和各原件下载链接、逐项设置、分框可复制的提示词，说明“生成后直接把原视频发回这里即可”。多动作同批交付，只有无法区分时才问编号。等待时继续其他工作。

回传时对照原任务的 `send/` 和 `resume.txt`，直接接收附件路径，可追加多个候选，不重新发包。

```sh
python3 -I .agents/skills/game-character/scripts/web_motion.py receive "$job" "$video"
```

### 验片与接续

服务生成和网页回传共用 [web_motion.py](../scripts/web_motion.py) 的 ffprobe 解码计帧检查。`takes/take-*/` 保存原片和 `probe.json`，可解码只代表可读。对照原图看片头、片尾、接触前后和完整回放，核对实际时长、帧率、画幅、镜头漂移、切镜、手指和道具连续性。按解码帧定时。参考片可能带音轨，只取画面。把选段和理由写回 `resume.txt`。保留原件，按需剪裁、转恒定帧率或手动补姿。都不可用时指出失败时刻和修订内容，网页任务给修订后的完整包。

按下文跟踪或按节奏手摆三维关键帧，复核第二机位及实机中断和恢复控制。将完成情况或剩余阻塞写回同一记录。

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
