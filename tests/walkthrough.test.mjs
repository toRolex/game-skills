import { test } from 'node:test'
import assert from 'node:assert/strict'
import { execFileSync } from 'node:child_process'
import { createRequire } from 'node:module'
import { mkdtemp, readFile, readdir, rm, writeFile } from 'node:fs/promises'
import { join } from 'node:path'
import { tmpdir } from 'node:os'
import { captionRecording, recordWalkthrough } from '../skills/game/scripts/walkthrough.mjs'

const { chromium } = createRequire(import.meta.url)('playwright')
test('walkthrough publishes only checked input, and can retime an existing capture', async (t) => {
  const root = await mkdtemp(join(tmpdir(), 'game replay-'))
  t.after(() => rm(root, { recursive: true, force: true }))
  const browser = await chromium.launch()
  t.after(() => browser.close())
  const game = join(root, 'door.html')
  await writeFile(game, '<details><summary>Door</summary><p>Open</p></details>')
  const step = {
    caption: '打开门',
    async run(page) {
      await page.locator('summary').click()
      await page.getByText('Open').waitFor({ timeout: 2500 })
    },
  }
  const movie = await recordWalkthrough(browser, game, [step], join(root, 'ok'))
  const copy = await captionRecording(
    movie,
    [
      { startMs: 0, caption: 'Enter' },
      { startMs: 800, caption: 'Open' },
    ],
    join(root, 'copy'),
  )
  assert.match(await readFile(join(root, 'copy', 'chapters.srt'), 'utf8'), /00:00:00,800.*\nOpen/)
  const probe = execFileSync('ffprobe', [
    '-v',
    'error',
    '-show_entries',
    'stream=codec_name,width,height',
    '-of',
    'json',
    copy,
  ])
  assert.deepEqual(JSON.parse(probe).streams, [{ codec_name: 'h264', width: 1280, height: 816 }])
  await assert.rejects(
    captionRecording(movie, [{ startMs: 999999, caption: 'Oops' }], join(root, 'late')),
    /length/,
  )
  const bad = join(root, 'failed')
  await assert.rejects(
    recordWalkthrough(
      browser,
      game,
      [
        {
          caption: 'Door',
          async run(page) {
            assert.equal(await page.getByText('Open').isVisible(), true)
          },
        },
      ],
      bad,
    ),
    assert.AssertionError,
  )
  assert.ok((await readdir(bad)).some((f) => f.endsWith('.webm')))
  assert.ok(!(await readdir(bad)).includes('walkthrough.mp4'))
})
