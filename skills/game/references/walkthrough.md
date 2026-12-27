# 录一段能复核的实机讲解

用实际交付版本，按玩家顺序走过每个改动。每段字幕写按什么、哪里应该变；看不到的结论另附证据。至少展示一个失败、取消或恢复动作。录屏前清除私人信息，使用临时存档。只录获准展示的内容。

## 单 HTML 游戏

从游戏根目录在已有 Playwright 回放里导入 [walkthrough.mjs](../scripts/walkthrough.mjs)。改成游戏真实控件和可见断言，使用新输出目录。需 Playwright 的录像组件、FFmpeg（libass、libx264）、ffprobe 和支持字幕语言的字体。工具隔离单 HTML、禁用网络并记录真实操作。等待加载放在 prepare，不要在这里跳过待测行为。

```js
import { recordWalkthrough } from './.agents/skills/game/scripts/walkthrough.mjs'

await recordWalkthrough(browser, 'dist/game.html', [
  {caption:'按 P 暂停，确认菜单出现', async run(page) {
    await page.keyboard.press('p')
    await page.locator('#pause-menu').waitFor()
  }},
  {caption:'继续游戏，回到原来的操作界面', async run(page) {
    await page.locator('#resume').click()
    await page.locator('#pause-menu').waitFor({state:'hidden'})
    await page.locator('#hud').waitFor()
  }}
], 'review/pause-01', {prepare: page => page.locator('#hud').waitFor()})
```

每个 run 都要让错误结果抛错。画布游戏检查实际状态变化和对应屏幕区域。保留 WebM、构建哈希和章节记录。字幕按实际操作用时估算，慢渲染时尤其要复看画面。若错位，用原片时间码重新标注。

## 其他引擎或已有录屏

用项目录屏器保留连续路线，从原片开头计毫秒。用下列接口配字幕，示例数字换成逐段核对过的起点。每段一行，最多 28 字。

```js
import { captionRecording } from './.agents/skills/game/scripts/walkthrough.mjs'
await captionRecording('play.mp4', [
  {startMs:0, caption:'沿弯道加速，观察后轮的尘土'},
  {startMs:4200, caption:'越过坡顶，路标仍能辨认'}
], 'review/road-01')
```

打开 walkthrough.mp4，逐段核对动作、字幕、时序和遮挡，确认最后一次操作真的生效。输出为静音字幕版，听感需另验有声原片。录制不可用时先保留操作步骤和实机帧，说明缺什么，必要时请用户回传同路线原始录屏再接续。缺失的画面不能用生成视频补作证明。
