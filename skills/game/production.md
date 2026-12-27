# 从参考到可玩的动作

按玩家体验选适用章节。独行游戏可以没有 NPC，已定玩法直接验证。时间码指向 Chaz M 的公开演示，中列概括其方法，右列及下方实验是本库的扩展。按项目许可选工具和素材。

开放制作和试玩返修先按[需求展开与自主制作](references/autonomous-play.md)确定允许发挥的范围。制作阶段仍按以下章节选择。

## 从参考选玩法

1. 逐份标明要借的是氛围、操作复杂度、镜头还是规则。照片的直闪可以只指导曝光。用户说“像它一样简单”时，先找出能省掉的判断和按键。
2. 玩法开放时，结合[反套路创意](../antialgorithm/SKILL.md)把题材、视角与动作重新配对。候选之间要改变玩家的选择或后果。用第一分钟说明玩家看见什么、怎样试出规则、再试会改什么。尊重已定方案数和选择权。
3. 先试最可能推翻方案的地方。比如“看住它就安全”，用同一路线分别持续背对、回看、隔遮挡回看。只改变一个动作，观察结果是否跟着变化。再换一个没用于调试的拐角。若两种策略总能同样过关，先修规则或反馈。依赖视野和听觉的判断需在实机验证。
4. 选定后做一段从正常入口到后果和重试的可玩样本，再扩量。分工时带上原需求、参考、共用尺度与事件、写入范围和检查路径。由一人合并后重放。换场景或画质时，复核美术变化有没有意外改变碰撞、可见性和判断时机。

## 九章对照

| 原片 | 制作方法 | 交回什么 |
| --- | --- | --- |
| [02:17 Game Idea](https://www.youtube.com/watch?v=-0jN9buYPJE&t=137s) | 筛掉常见点子，组合参考里的视角和体验 | [同起点对照](#从参考选玩法)中两种操作的后果和反例 |
| [02:46 Concept Art](https://www.youtube.com/watch?v=-0jN9buYPJE&t=166s) | 从想玩的画面中选一个能落地的首景 | [同机位首景](../game-art-direction/references/first-scene.md)及选取依据 |
| [03:38 World Building](https://www.youtube.com/watch?v=-0jN9buYPJE&t=218s) | 单景校准后扩到全城，复用资产，统一光影 | [目标与实拍](../game-lookdev-loop/references/world-building.md)、跨区转身录像。分别比较实机前后变化与目标差距 |
| [05:24 Viewmodels](https://www.youtube.com/watch?v=-0jN9buYPJE&t=324s) | 从游戏截图选手持造型，解决手部解剖再适配衣袖 | [同视野手、袖、工具](../game-character/SKILL.md#first-person-actions)在不同光照下的对照 |
| [06:34 Animations](https://www.youtube.com/watch?v=-0jN9buYPJE&t=394s) | 多角度研究动作，用实机角色摆首尾姿，需要合成参考时[渲染首尾帧、交给用户网页生成并收回原片](../game-character/references/motion-transfer.md#网页生成与回传)，回游戏调整镜头 | [动作还原](../game-character/references/motion-transfer.md)后横移、接触、取消和恢复控制的连续录像，附对应输入 |
| [08:59 NPCs](https://www.youtube.com/watch?v=-0jN9buYPJE&t=539s) | 做阵容差异，复用并混合动作 | [阵容辨识](../game-character/SKILL.md#npc-ensembles)、[实际加载的角色](../game-character/references/rig-weights-and-motion.md#5-runtime-motion-checks)同框及走、停、转身、交谈近景 |
| [09:44 Sound Design](https://www.youtube.com/watch?v=-0jN9buYPJE&t=584s) | 组合不同来源并听游戏里的效果 | [同一路线有声回放](../game-audit/references/sound-design.md)，注明可听事件和有意留白 |
| [10:46 UI](https://www.youtube.com/watch?v=-0jN9buYPJE&t=646s) | 实拍上选稿，接入动态数据 | [切换前后](../ui-workbench/references/game-scenarios.md)的选择、实际持物和提示，含返回操作 |
| [12:00 Quests](https://www.youtube.com/watch?v=-0jN9buYPJE&t=720s) | 面对人物接任务，结合表演、口型和追问 | [同档分支](../game-audit/references/audio-dialogue.md#stage-a-quest)、打断与回访。文字、配音、口型分开判定 |

## 实测回执

跨轮制作时，用项目已有记录保存当前构建、最近一次通过的回放、待查任务和下一步。需求变化只使相关产物及下游证据失效。恢复前核实输出和工具入口仍存在，用实际加载的版本重放。

动作或特效涉及多个系统时，按同一事件编号与时钟对齐输入、接触、状态提交、音效和画面。生成[动作、接触或特效检查图](../game-lookdev-loop/references/review-sheets.md)，再看正常速度的成功、提前取消和重触发。确认哪一帧能重新操作。

用已有产物简报本次行为，同一构建和路线可合并。静帧只支持构图判断。连续动作和听感分别要有动态与声音证据。独立评审按[逐景对照](../game-lookdev-loop/references/scene-match.md#independent-review)执行，按项目约定的阈值返修。

1. **依据**。标明原要求或参考时间码、对应技能步骤、玩家起点和预期结果。把新增设计与原片事实分开。
2. **实测**。给出构建与资产标识、平台和渲染方式、操作顺序、实际结果、可打开的原始证据和定位帧或秒数。提供复跑命令或可重复的按键步骤。
3. **结论**。按行为分别报通过、失败、未验。证据只覆盖其实际可见、可听或可读的部分。失败保留原样本，交回责任人，用修复版重走相同操作，补验受影响的相邻状态。

核对制作流程时按 [三组对照](../game-audit/SKILL.md#reference-audit)逐项归因。取证不可用时继续做能独立验证的部分。
