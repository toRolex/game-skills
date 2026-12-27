# Three.js Game Skills 的十项取舍

[Majid Manzarpour 的第三方技能包](https://github.com/majidmanzarpour/threejs-game-skills/blob/def2d5b2525bde4cfc1a4f4be33049f7a09c60c9/README.md#L1-L9)（`def2d5b`）覆盖 Three.js 浏览器游戏的新建、改进和交付，不能据此归因于 Leo。本库对照基线以 `feec7c31f97046b5decfb843fd5013f3755e0c5d` 为准。以下是源码对照与建议验收，未安装或运行上游工具。

**本次落地。** 在[浏览器流程](../../skills/game/references/browser-game.md)里，先列本轮必须看到的状态，再用真实输入证明玩家能抵达。在[九章制作流程](../../skills/game/production.md)里，把命中、音效、特效和取消放回同一段连续回放。保留现有技能分工，不加第二套入口。

十项分别接入现有制作流程、浏览器、画面、界面、建模和声音技能。新增[检查图工具](../../skills/game-lookdev-loop/references/review-sheets.md)用于复查姿态、接触和特效时间。下文的验收场景供使用时选择，本次工具实测范围见[运行记录](snow-and-surf.md#五本次运行)和[测试代码](../../tests/review-sheet.test.mjs)。

## 1. [threejs-game-director](https://github.com/majidmanzarpour/threejs-game-skills/blob/def2d5b2525bde4cfc1a4f4be33049f7a09c60c9/skills/threejs-game-director/SKILL.md#L42-L53) · 中断后接着做

- **已有**　[game](../../skills/game/SKILL.md) 按需求分流，先验证一段玩法再扩充内容，由一人整合回放。
- **取舍**　沿用上游的[任务恢复规则](https://github.com/majidmanzarpour/threejs-game-skills/blob/def2d5b2525bde4cfc1a4f4be33049f7a09c60c9/skills/threejs-game-director/references/asset-recovery.md#L24-L36)，把任务 ID、产物、待查状态和需求变更记入现有项目记录。仅在有跨轮任务时保留。跳过[加载个人 shell 配置的探针](https://github.com/majidmanzarpour/threejs-game-skills/blob/def2d5b2525bde4cfc1a4f4be33049f7a09c60c9/skills/threejs-game-director/scripts/probe_asset_credentials.sh#L20-L30)，凭据存在也不代表获准花费。
- **验收**　沿用[中途改需求案例](https://github.com/majidmanzarpour/threejs-game-skills/blob/def2d5b2525bde4cfc1a4f4be33049f7a09c60c9/skills/threejs-game-director/references/workflow-evaluations.md#L9-L15)。主角任务已受理后换造型，旧结果应标明已过时，未变道具继续复用，恢复后无重复提交。只修 HUD 时不启动资产生产。

## 2. [threejs-gameplay-systems](https://github.com/majidmanzarpour/threejs-game-skills/blob/def2d5b2525bde4cfc1a4f4be33049f7a09c60c9/skills/threejs-gameplay-systems/SKILL.md#L28-L52) · 用输入验证规则

- **已有**　[同起点对照](../../skills/game/production.md)已要求验证不同操作的后果，再到未调过的位置复查，比只测通关多一层反证。
- **取舍**　借“动作、压力、后果、重试”逐项验证，先检查[操控响应再加反馈](https://github.com/majidmanzarpour/threejs-game-skills/blob/def2d5b2525bde4cfc1a4f4be33049f7a09c60c9/skills/threejs-gameplay-systems/references/game-feel.md#L3-L13)。按[碰撞需求](https://github.com/majidmanzarpour/threejs-game-skills/blob/def2d5b2525bde4cfc1a4f4be33049f7a09c60c9/skills/threejs-gameplay-systems/references/physics-engine-selection.md#L5-L16)选择简单触发区或固定步长物理。保留原引擎，不套用 Vite、Rapier 或固定关卡节奏。
- **验收**　固定随机种子，从正常入口走近道具，拾取一次只加一次，绕开不加，失败重试后道具与控制都恢复。[脚手架能直接置为完成](https://github.com/majidmanzarpour/threejs-game-skills/blob/def2d5b2525bde4cfc1a4f4be33049f7a09c60c9/skills/threejs-gameplay-systems/assets/threejs-vite-game/src/game/Game.ts#L256-L310)，可检查结算画面，不能证明玩家能通关。[键盘脚本](https://github.com/majidmanzarpour/threejs-game-skills/blob/def2d5b2525bde4cfc1a4f4be33049f7a09c60c9/skills/threejs-gameplay-systems/assets/threejs-vite-game/tests/bot-playtest.template.ts#L84-L130)的位移和分数适合该样例，解谜应断言机关状态，靠墙静止不自动判为卡死。

## 3. [threejs-aaa-graphics-builder](https://github.com/majidmanzarpour/threejs-game-skills/blob/def2d5b2525bde4cfc1a4f4be33049f7a09c60c9/skills/threejs-aaa-graphics-builder/SKILL.md#L25-L39) · 在游玩距离分清对象

- **已有**　[首景](../../skills/game-art-direction/references/first-scene.md)控制机位和曝光，[逐景评审](../../skills/game-lookdev-loop/references/scene-match.md)还验反向机位、操作和帧耗。
- **取舍**　[按用途复用材质，用轮廓或动作补充颜色信息](https://github.com/majidmanzarpour/threejs-game-skills/blob/def2d5b2525bde4cfc1a4f4be33049f7a09c60c9/skills/threejs-aaa-graphics-builder/references/technical-art.md#L25-L52)。把[十项评分表](https://github.com/majidmanzarpour/threejs-game-skills/blob/def2d5b2525bde4cfc1a4f4be33049f7a09c60c9/skills/threejs-aaa-graphics-builder/references/visual-scorecard.md#L32-L60)当漏项提示，按项目选对象。舍弃统一均分线，低色彩熵只提示回看，不能否定留白。
- **验收**　同一路线关闭泛光、看灰度缩图，再在低画质下转身接近。危险与可拾取物仍可凭轮廓或动作区分，换 LOD 不改变碰撞和遮挡。用[图像差异报告](../../skills/game-lookdev-loop/scripts/visual_report.py)定位变化，辨识度仍靠玩家视角检查。

## 4. [threejs-aaa-vfx-builder](https://github.com/majidmanzarpour/threejs-game-skills/blob/def2d5b2525bde4cfc1a4f4be33049f7a09c60c9/skills/threejs-aaa-vfx-builder/SKILL.md#L23-L39) · 把特效对到命中时刻

- **已有**　[玩法词典](../../skills/game-audit/references/vocabulary.md)有预警、顿帧和震屏，[角色动作](../../skills/game-character/SKILL.md)有挂点、接触和中断。缺少覆盖整段特效的检查。
- **取舍**　用[蓄势、范围预告、冲击、持续、消退](https://github.com/majidmanzarpour/threejs-game-skills/blob/def2d5b2525bde4cfc1a4f4be33049f7a09c60c9/skills/threejs-aaa-vfx-builder/references/vfx-architecture.md#L5-L21)描述复杂动作。简单拾取只保留必要反馈。按事件时间采样，[深度预绘时排除读取该深度的特效](https://github.com/majidmanzarpour/threejs-game-skills/blob/def2d5b2525bde4cfc1a4f4be33049f7a09c60c9/skills/threejs-aaa-vfx-builder/references/vfx-architecture.md#L52-L58)。不强制多层泛光或固定闪帧。
- **验收**　正常速度录一次命中和一次提前取消。横移时起点跟手，预警边缘与实际判定一致，取消后无命中、残灯或扭曲。再开[减少动态效果](https://github.com/majidmanzarpour/threejs-game-skills/blob/def2d5b2525bde4cfc1a4f4be33049f7a09c60c9/skills/threejs-aaa-vfx-builder/references/vfx-architecture.md#L163-L169)，闪屏和强震消失，范围仍能读，判定时刻不变。

## 5. [threejs-game-ui-designer](https://github.com/majidmanzarpour/threejs-game-skills/blob/def2d5b2525bde4cfc1a4f4be33049f7a09c60c9/skills/threejs-game-ui-designer/SKILL.md#L20-L32) · 看见按钮还要按得到

- **已有**　[界面场景](../../skills/ui-workbench/references/game-scenarios.md)已要求检查长文本、安全区、遮挡、取消及恢复控制，[浏览器流程](../../skills/game/references/browser-game.md)已有双指与失焦检查。
- **取舍**　补充[数字宽度](https://github.com/majidmanzarpour/threejs-game-skills/blob/def2d5b2525bde4cfc1a4f4be33049f7a09c60c9/skills/threejs-game-ui-designer/references/ui-patterns.md#L13-L21)和[指针穿透检查](https://github.com/majidmanzarpour/threejs-game-skills/blob/def2d5b2525bde4cfc1a4f4be33049f7a09c60c9/skills/threejs-game-ui-designer/references/ui-patterns.md#L49-L56)。从 HUD 空隙起拖仍能转动视角，模态菜单应拦住底层动作。按玩法划区，不固定四角布局。
- **验收**　窄屏分数从 99 到 100 时暂停键不跳。两指边走边转，松开一指、切后台再返回，无粘键或误触。[移动测试分支用鼠标拖摇杆](https://github.com/majidmanzarpour/threejs-game-skills/blob/def2d5b2525bde4cfc1a4f4be33049f7a09c60c9/skills/threejs-gameplay-systems/assets/threejs-vite-game/tests/visual.spec.ts#L62-L84)，不能证明多点触控或真机表现。

## 6. [threejs-debug-profiler](https://github.com/majidmanzarpour/threejs-game-skills/blob/def2d5b2525bde4cfc1a4f4be33049f7a09c60c9/skills/threejs-debug-profiler/SKILL.md#L18-L28) · 先核对版本，再查黑屏

- **已有**　[渲染诊断](../../skills/game-lookdev-loop/references/diagnosis.md)已按实际渲染器隔离材质和光照，[实机计时](../../skills/game-lookdev-loop/SKILL.md)要求预热、关闭录制并报告中位数和 p95。
- **取舍**　沿用[上游排查顺序](https://github.com/majidmanzarpour/threejs-game-skills/blob/def2d5b2525bde4cfc1a4f4be33049f7a09c60c9/skills/threejs-debug-profiler/references/debug-playbook.md#L23-L38)。核对交付版本和资源请求，再看画布尺寸、遮挡、上下文、主循环、后处理与相机。别凭浏览器启动参数推断硬件加速。
- **验收**　同机位只有开泛光才黑时，旁路后处理并逐层恢复，查异常数值与深度读写。修后在原视角转动、缩放并复查相邻视角。[检查器对缺测项返回 null，汇总仍可通过](https://github.com/majidmanzarpour/threejs-game-skills/blob/def2d5b2525bde4cfc1a4f4be33049f7a09c60c9/skills/threejs-qa-release/scripts/inspect-threejs-canvas.mjs#L370-L387)。缺测记未验，软件渲染不报目标设备帧率。

## 7. [threejs-qa-release](https://github.com/majidmanzarpour/threejs-game-skills/blob/def2d5b2525bde4cfc1a4f4be33049f7a09c60c9/skills/threejs-qa-release/SKILL.md#L20-L49) · 先列必测状态，再收证据

- **已有**　[checkOffline](../../skills/game/scripts/check-offline.mjs) 隔离单个 HTML，检查走过路线的外部请求和浏览器错误，玩法断言由回调负责。[scene_review.py](../../skills/game-lookdev-loop/scripts/scene_review.py) 核对图片哈希、评审所依据的清单与轨迹、构建和帧耗，适合已有独立评审的场景。
- **取舍**　沿用[本轮清单](https://github.com/majidmanzarpour/threejs-game-skills/blob/def2d5b2525bde4cfc1a4f4be33049f7a09c60c9/skills/threejs-game-director/references/evidence-manifest.md#L29-L49)，预列轮次、视口和状态，补上构建标识和预期后果。[上游校验](https://github.com/majidmanzarpour/threejs-game-skills/blob/def2d5b2525bde4cfc1a4f4be33049f7a09c60c9/skills/threejs-game-director/scripts/check_evidence.py#L239-L275)排除报告路径重复和轮次错配，[图片仅查文件和大小](https://github.com/majidmanzarpour/threejs-game-skills/blob/def2d5b2525bde4cfc1a4f4be33049f7a09c60c9/skills/threejs-game-director/scripts/check_evidence.py#L118-L141)。沿用本库哈希校验，另核对画面内容。[固定状态截图](https://github.com/majidmanzarpour/threejs-game-skills/blob/def2d5b2525bde4cfc1a4f4be33049f7a09c60c9/skills/threejs-qa-release/scripts/inspect-threejs-canvas.mjs#L205-L231)会暂停并可能减弱动态效果，动作另录连续过程。
- **验收**　用交付物从正常入口操作，确认目标改变、失败、重试和下一次输入。故意漏掉必需视口、换旧轮次报告、让状态回执写着游玩但画面停在标题，分别应被覆盖检查或行为断言拦下。托管版另验[部署子路径和调试入口](https://github.com/majidmanzarpour/threejs-game-skills/blob/def2d5b2525bde4cfc1a4f4be33049f7a09c60c9/skills/threejs-qa-release/references/release-checks.md#L17-L24)，离线版进入延迟加载的关卡。

**像素反例。** [检查器截整页再裁首个画布范围](https://github.com/majidmanzarpour/threejs-game-skills/blob/def2d5b2525bde4cfc1a4f4be33049f7a09c60c9/skills/threejs-qa-release/scripts/inspect-threejs-canvas.mjs#L407-L446)，HUD 会进入样本。它跨 RGB 通道求极差，足够大的不透明纯红图也会得到 255，误过非空检查。应对照纯色画布、黑底叠 HUD、真实游玩三例，分别检查场景层和最终合成。即使合成图有变化，也需核实状态对应的可见物和输入后果。

## 8. [threejs-3d-generator](https://github.com/majidmanzarpour/threejs-game-skills/blob/def2d5b2525bde4cfc1a4f4be33049f7a09c60c9/skills/threejs-3d-generator/SKILL.md#L88-L111) · 只恢复未完成的阶段

- **已有**　[模型交付](../../skills/game-modeling/references/delivery.md)区分静态 GLB、Blender 回读与实际导入，[角色检查](../../skills/game-character/references/rig-weights-and-motion.md)覆盖权重、支撑脚与持物接触，比[骨名与关节数检查](https://github.com/majidmanzarpour/threejs-game-skills/blob/def2d5b2525bde4cfc1a4f4be33049f7a09c60c9/skills/threejs-3d-generator/scripts/threejs_3d_asset.py#L698-L741)更能发现变形问题。
- **取舍**　[先记提交状态，再存任务 ID 和文件指纹](https://github.com/majidmanzarpour/threejs-game-skills/blob/def2d5b2525bde4cfc1a4f4be33049f7a09c60c9/skills/threejs-3d-generator/scripts/threejs_3d_asset.py#L362-L442)。预览模型后才绑骨，验骨后才转动作。按实际骨架和移动控制器决定根位移归属，不照搬 [Tripo 指定轨道和轴](https://github.com/majidmanzarpour/threejs-game-skills/blob/def2d5b2525bde4cfc1a4f4be33049f7a09c60c9/skills/threejs-3d-generator/references/threejs-integration.md#L45-L59)。
- **验收**　用离线任务记录模拟下载中断。已受理的任务只恢复下载，提交结果未知先对账，坏骨架不进入下游。导入后走、停、跳、转身，水平位移只算一次，落脚不滑，跳跃高度符合设计。

## 9. [threejs-image-generator](https://github.com/majidmanzarpour/threejs-game-skills/blob/def2d5b2525bde4cfc1a4f4be33049f7a09c60c9/skills/threejs-image-generator/SKILL.md#L94-L122) · 按用途验图

- **已有**　[多视图配准](../../skills/game-modeling/references/four-view-turnaround.md)区分独立参考与推测视图，[材质诊断](../../skills/game-lookdev-loop/references/diagnosis.md)复查法线方向和贴图解码。
- **取舍**　[区分建模参考和游戏直接使用的图片](https://github.com/majidmanzarpour/threejs-game-skills/blob/def2d5b2525bde4cfc1a4f4be33049f7a09c60c9/skills/threejs-3d-generator/references/image-generator-workflows.md#L5-L21)。前者看完整轮廓与接触点，后者看实际尺寸和采样效果。保留项目工具。[透明请求可能退回文字提示](https://github.com/majidmanzarpour/threejs-game-skills/blob/def2d5b2525bde4cfc1a4f4be33049f7a09c60c9/skills/threejs-image-generator/scripts/generate_image.py#L361-L386)，PNG 后缀或提示词都不能证明透明度或贴图对齐。
- **验收**　把剪影放在亮暗两种底色上看边缘，检查背景和主体的实际 alpha。平铺材质排成 2×2，再旋转侧光检查接缝、凹凸与颜色特征是否对齐。有错先修这张，再批量制作。

## 10. [threejs-audio-generator](https://github.com/majidmanzarpour/threejs-game-skills/blob/def2d5b2525bde4cfc1a4f4be33049f7a09c60c9/skills/threejs-audio-generator/SKILL.md#L69-L79) · 同一事件只响一次

- **已有**　[声音制作](../../skills/game-audit/references/sound-design.md)已覆盖授权、混音、实际录音与盲听，保留原流程。上游[音效脚本](https://github.com/majidmanzarpour/threejs-game-skills/blob/def2d5b2525bde4cfc1a4f4be33049f7a09c60c9/skills/threejs-audio-generator/scripts/threejs_audio_asset.py#L198-L216)只负责请求产物，无须绑定供应商或照搬数量。
- **取舍**　按[事件、音量组、循环和停止条件](https://github.com/majidmanzarpour/threejs-game-skills/blob/def2d5b2525bde4cfc1a4f4be33049f7a09c60c9/skills/threejs-audio-generator/references/audio-workflows.md#L5-L21)列出现有音效，让声画共用事件时刻。[音效触发函数](https://github.com/majidmanzarpour/threejs-game-skills/blob/def2d5b2525bde4cfc1a4f4be33049f7a09c60c9/skills/threejs-aaa-vfx-builder/assets/vfx-kit/VfxTimeline.ts#L90-L108)默认忽略超过 0.25 秒的跳步，且不记忆历史。区分正常掉帧和主动跳转，关键确认音跟随真实提交，避免掉帧时漏播成功音。
- **验收**　首次手势后播放，命中前取消不响成功音，命中后暂停再恢复不补响。[切后台再重开](https://github.com/majidmanzarpour/threejs-game-skills/blob/def2d5b2525bde4cfc1a4f4be33049f7a09c60c9/skills/threejs-audio-generator/references/audio-workflows.md#L85-L95)后环境声只有一层，静音覆盖所有组。用同一路线带声录制对齐输入、接触和可听起音，只有日志就把听感留作未验。
