# Chaz M 与 Leo 的原流程核对

以 [Chaz M 制作演示](https://www.youtube.com/watch?v=-0jN9buYPJE)的字幕、关键帧，以及 Leo 本人的公开发言和九张过程图为依据。对照共享版 `cecdf68`。自动字幕把工具写成 Humanoid，结合画面、[Humanoit 项目](https://github.com/azakhary/humanoit)与已有角色工程辨认。未逐帧核实整片动作或试听混音。工具名称用于追溯，具体项目沿用已获准的资产和服务。

## Chaz M 的九章

| 原演示 | 原先容易漏掉什么 | 制作时如何判定 |
| --- | --- | --- |
| [02:17 构思](https://www.youtube.com/watch?v=-0jN9buYPJE&t=137s) | 来回筛选，保留题材，重新组合视角和体验 | 已定需求直接沿用。开放玩法再做[同起点试验](../../skills/game/production.md#从参考选玩法) |
| [02:46 概念](https://www.youtube.com/watch?v=-0jN9buYPJE&t=166s) | 多稿中选择一张想实际玩到的画面 | [首景](../../skills/game-art-direction/references/first-scene.md)记录目标机位与可建造依据 |
| [03:38 世界](https://www.youtube.com/watch?v=-0jN9buYPJE&t=218s) | 第一景先去 NPC，对齐实拍。转身暴露缺口后才做全图白模、多角度目标、共享资产库、最后光雾 | [世界制作](../../skills/game-lookdev-loop/references/world-building.md)已有具体步骤。总流程补共享来源与扩量条件 |
| [05:24 手持](https://www.youtube.com/watch?v=-0jN9buYPJE&t=324s) | 第一稿解剖失败，转到可参数化绑定人体，取手后再着装 | [角色入口](../../skills/game-character/SKILL.md#body-and-hand-shots)提前查现有绑定。将同法延伸到过场和第三人称是本库决定 |
| [06:34 动作](https://www.youtube.com/watch?v=-0jN9buYPJE&t=394s) | 可旋转参考、节奏重编、横移 IK、冲刺复用和 [07:37 首尾帧](https://www.youtube.com/watch?v=-0jN9buYPJE&t=457s)是不同用法 | 首尾帧供生成动作参考，回游戏修镜头锁定。[追踪与烘焙](../../skills/game-character/references/motion-transfer.md)是本库实现，视频未证实具体算法 |
| [08:59 NPC](https://www.youtube.com/watch?v=-0jN9buYPJE&t=539s) | 同一人体工具做体型、服装、发型变化，混合 Mixamo 动作 | [角色群体](../../skills/game-character/SKILL.md#npc-ensembles)同场检验辨识，在目标骨架复核动作 |
| [09:44 声音](https://www.youtube.com/watch?v=-0jN9buYPJE&t=584s) | 多种声源各有用途，不能用合成占位声代表最终听感 | [分源试听再实机混合](../../skills/game-audit/references/sound-design.md) |
| [10:46 界面](https://www.youtube.com/watch?v=-0jN9buYPJE&t=646s) | 从游戏截图出多稿，定稿后重建动态组件，物件可旋转 | [界面场景](../../skills/ui-workbench/references/game-scenarios.md)用实际输入与状态变化复核 |
| [12:00 任务](https://www.youtube.com/watch?v=-0jN9buYPJE&t=720s) | NPC 对话连上语音和口型 | [对白](../../skills/game-audit/references/audio-dialogue.md)的分支、打断和回访属于额外验收 |

## Leo 的原始资料

Leo 没有在这些材料中公开一份完整的依次执行脚本。以下按可核查的决策组织，执行入口见[自主制作](../../skills/game/references/autonomous-play.md)。

- [皮卡原话](https://x.com/Leo_Elory/status/2136942361485738098)同时规定个体差异、可见内部、悬挂和扬尘。[雪怪原话](https://x.com/Leo_Elory/status/2134082239097139464)给出游荡、追逐、抓取、抛回山顶的后果。把要求落实到实际发生的动作。
- [只改坡向](https://x.com/Leo_Elory/status/2134390459078431223)和[排除风偏与下坠](https://x.com/Leo_Elory/status/2136935926148268244)说明自主发挥有边界。返修要查锁定项有没有跟着变化。
- [时限建议](https://x.com/Leo_Elory/status/2134772387082010894)与[并行自述](https://x.com/Leo_Elory/status/2136955955124355508)支持具体目标下的持续试验。不能据此推断每个参与者的任务、统一耗时或自动取得派工权限。
- [代码建模偏好](https://x.com/Leo_Elory/status/2135072029602914324)与[沙漠游戏技术栈](https://x.com/Leo_Elory/status/2136935490053894545)指导浏览器路线。没有证据表明所有人体都应从几何体拼起。
- [九张过程图](https://x.com/Leo_Elory/status/2136960626761126137)可见独立车辆、角色多角度、手与道具、动作序列、特效演变及环境画面。按失败类型选[检查图](../../skills/game-lookdev-loop/references/review-sheets.md)，最终回到玩家视角。图中看不出作者使用了哪套自动评分或截图脚本。
- [声音反馈](https://x.com/Leo_Elory/status/2136953519198413223)和[讲解视频建议](https://x.com/Leo_Elory/status/2135835041108550036)分别支持预留试听返修时间、用回放交付。自动录制与字幕是本库实现。

[滑雪和冲浪的第三方实验](snow-and-surf.md)只作补充。样片通过才扩量、重复失败回查上游、接收人复验及版本同步均由本库制定。
