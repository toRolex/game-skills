---
name: game
description: 游戏制作、过场动画、局部特写、返修和派工总入口。立项调研、同类游戏对照、从图像或录音找参考与玩法、方案评分和本人试玩反馈。制作或验收整款游戏，以及场景、角色、声音、界面和 Three.js 离线交付。
---

新游戏、玩法未定或要找参考时，先按[立项调研](references/discovery.md)核对原意、同类、反例和旧作。只调研就停在所需的参考或方案与验证计划，不启动制作。已定局部改动直接走对应技能。

制作时先说清玩家从什么状态开始、做什么、何时能看出结果，再打开相关技能。咨询只答，排期不执行，样稿独立于正式游戏。沿用项目的模型、费用、素材授权和既定设计。

制作或返修先走[开工与扩量](production.md#开工与扩量)，局部任务只检查受影响的资产与行为。按画面里实际出现的对象选技能。片头、预渲染或第三人称镜头里只露一只手，也先走 [人物与手部](../game-character/SKILL.md#body-and-hand-shots)。先报已有资产和复用决定，再派工。样片未通过前只做独立准备。

- 整款游戏、玩法未定、按视频制作或复盘，对照[九章](production.md#九章对照)。
- 凡有创意取舍，包括普通场景陈设、菜单布局、提示语和反馈，先用 [antialgorithm](../antialgorithm/SKILL.md) 处理未定部分。按原稿实现和纯技术修复保留已定选择。
- 方案未定时，在写提示、派工或动手前，按问题查[工艺清单](../game-craft-sweep/catalog.md)或[玩法与系统词典](../game-audit/references/vocabulary.md)的相关小节。选能改变决定的技法，说明用在哪里、玩家能察觉什么、怎样试出它无效。排除与画风、设备或预算冲突的选项。查词不启动批量改动。

| 目标 | 技能 |
| --- | --- |
| 比较方向、盲评打分、本人试玩、选择迭代方式 | [方案评审与本人试玩](../game-audit/references/playtest.md)，区分方案依据、实机证据和真人判断 |
| 一句话做游戏、补充物件或事件、低干预制作、按试玩反馈只改一处 | 动手或派工前用[需求展开与自主制作](references/autonomous-play.md)，保留用户锁定项 |
| 录制功能讲解、交付自主制作的可玩版本 | [实机回放与字幕](references/walkthrough.md)，与网页生成参考分开 |
| 限时攻关、持续试验 | [ambitious](../ambitious/SKILL.md)，与制作技能合用 |
| Three.js、浏览器里的程序化场景与自定义着色器、单 HTML 交付 | [浏览器游戏制作与验收](references/browser-game.md)，保留已有引擎 |
| 从单景扩到整张地图、按机位分工 | 先读[世界搭建](../game-lookdev-loop/references/world-building.md)，再按下列分工合图 |
| 确定画风、首景选稿 | [game-art-direction](../game-art-direction/SKILL.md) |
| 空间布局、通行 | [game-architecture](../game-architecture/SKILL.md) |
| 资产、模型、枢轴 | [game-modeling](../game-modeling/SKILL.md) |
| 需要网页生成视频或收到回传视频 | [game-character](../game-character/SKILL.md) 的[网页生成与回传](../game-character/references/motion-transfer.md#网页生成与回传) |
| 第一人称手持、拿放、日常交互、NPC 阵容、动作和表演 | [game-character](../game-character/SKILL.md)。操作场景物件时联查模型枢轴、手部接触、物件归属、声音和界面 |
| HUD、菜单、游戏内设备、交互样稿 | [ui-workbench](../ui-workbench/SKILL.md)。视觉待定时用实机底图选稿，定稿后接入真实数据和操作 |
| 声音设计、环境声、拟音、配音和混音 | [game-audit](../game-audit/SKILL.md) 的[声音制作](../game-audit/references/sound-design.md)，从声源试听到实机回放 |
| 玩法、对白、任务、核对参考流程、排查只有数值变化的交互 | [game-audit](../game-audit/SKILL.md) |
| 多视角资产、动作序列、接触细节、特效生命周期 | [自动生成检查图](../game-lookdev-loop/references/review-sheets.md)，对照原始回放核查 |
| 按目标打磨画面与帧耗 | [game-lookdev-loop](../game-lookdev-loop/SKILL.md) |
| 明确要求按清单批量实施 | [game-craft-sweep](../game-craft-sweep/SKILL.md) |

项目有专用验收技能时，按项目指引选对构建、存档和测试路线。跨环节用同一段实机回放核对接触、状态提交、声画反馈与取消恢复。交付按[实测回执](production.md#实测回执)给出证据。到期保留最佳已验版本，注明缺项。只在用户要求或项目约定时写文档。缺技能时说明缺项并继续可做的部分。
