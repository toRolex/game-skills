import assert from 'node:assert/strict'
import { execFileSync } from 'node:child_process'
import { createHash } from 'node:crypto'
import { mkdtemp, readFile, rm, writeFile } from 'node:fs/promises'
import { createRequire } from 'node:module'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { after, before, test } from 'node:test'
import { captureTicks, reviewSheet } from '../skills/game-lookdev-loop/scripts/review-sheet.mjs'

const { chromium } = createRequire(import.meta.url)('playwright')
const root = await mkdtemp(join(tmpdir(), 'sheets-test-'))
let browser, page
const plan = { build: 'r1', subject: 'test', kind: 'motion', ticks: [0, 1] }
const row = (...files) => ({ label: 'side', files })
const sha = async (name) =>
  createHash('sha256')
    .update(await readFile(join(root, name)))
    .digest('hex')

async function render(name, options) {
  const path = join(root, name + '.json')
  await writeFile(path, JSON.stringify({ ...plan, ...options }))
  return reviewSheet(browser, path, join(root, name))
}

before(async () => {
  browser = await chromium.launch()
  page = await browser.newPage({ offline: true, viewport: { width: 128, height: 128 } })
  await page.setContent('<style>body{margin:0}</style><canvas width="128" height="128"></canvas>')
  for (const [name, background, x, size] of [
    ['left', 'transparent', 8, 32],
    ['right', 'transparent', 80, 32],
    ['red', 'red', 0, 0],
    ['hud', 'black', 0, 10],
    ['noise', '#010101', 0, 10],
  ]) {
    const url = await page.evaluate(
      ([background, x, size]) => {
        const canvas = document.querySelector('canvas')
        const c = canvas.getContext('2d')
        c.clearRect(0, 0, 128, 128)
        c.fillStyle = background
        c.fillRect(0, 0, 128, 128)
        c.fillStyle = size === 10 ? 'white' : 'black'
        c.fillRect(x, 8, size, size)
        if (background === '#010101') {
          c.fillStyle = 'black'
          c.fillRect(0, 20, 128, 108)
          c.fillRect(20, 0, 108, 20)
        }
        return canvas.toDataURL()
      },
      [background, x, size],
    )
    await writeFile(join(root, name + '.png'), Buffer.from(url.split(',')[1], 'base64'))
  }
})
after(async () => {
  await browser?.close()
  await rm(root, { recursive: true, force: true })
})

test('dark transparent props remain visible, hashed and protected from overwrite', async () => {
  const args = {
    kind: 'asset',
    views: ['front', 'back'],
    ticks: undefined,
    rows: [row('left.png', 'right.png')],
  }
  const result = await render('prop', args)
  assert.deepEqual(result.warnings, [])
  assert.equal(result.hashes[0].sha256, await sha('left.png'))
  await assert.rejects(render('prop', args), /EEXIST/)
  assert.equal(result.sheetSha256, await sha('prop/sheet.png'))
})

test('flat colors, black scene under HUD, frozen tail and tiny noise trigger review', async () => {
  const { warnings } = await render('stalls', {
    ticks: [0, 1, 2, 3, 4],
    rows: [row('red.png', 'left.png', 'left.png', 'hud.png', 'noise.png')],
  })
  for (const tick of [0, 2, 3, 4]) assert.ok(warnings.some((s) => s.startsWith('side / ' + tick + ':')))
  assert.ok(warnings.some((s) => s.includes('unchanged since 1')))
  assert.ok(warnings.some((s) => s.includes('unchanged since 3')))
})

test('contact inspects the crop even when the rest moves', async () => {
  const options = { kind: 'contact', rows: [row('left.png', 'right.png')] }
  await assert.rejects(render('detail', { ...options, crop: [120, 120, 20, 20] }), /exceeds/)
  const result = await render('detail', { ...options, crop: [0, 64, 64, 64] })
  assert.ok(result.warnings.some((s) => s.includes('unchanged')))
  assert.deepEqual(result.results[0].size, [128, 128])
})

test('missing files and conflicting slots fail before publishing a sheet', async () => {
  const rows = [row('left.png', 'right.png')]
  await assert.rejects(render('bad', { rows: [null] }), /label/)
  await assert.rejects(render('bad', { rows, views: ['front', 'rear'] }), /views/)
  await assert.rejects(render('bad', { rows, ticks: [0, 0] }), /increasing/)
  await assert.rejects(render('bad', { rows: [row('left.png')] }), /expected 2/)
  await assert.rejects(render('bad', { rows: [row('left.png', 'missing.png')] }), /side .*1.*missing.png/)
})

test('live capture checks the rendered tick and returns usable paths', async () => {
  const files = await captureTicks(page, join(root, 'capture'), [0, 1], (p, n) =>
    p.evaluate((n) => {
      const canvas = document.querySelector('canvas')
      const c = canvas.getContext('2d')
      c.fillStyle = 'white'
      c.fillRect(50 + n * 20, 50, 15, 15)
      return n
    }, n),
  )
  const result = await render('motion', { rows: [row(...files)] })
  assert.deepEqual(result.warnings, [])
  await assert.rejects(
    captureTicks(page, join(root, 'drift'), [5], (p) => p.evaluate(() => 4)),
    /tick 5, got 4/,
  )
})

test('video selection reports missing frame, permits retry and hashes the clip', async (t) => {
  try {
    execFileSync('ffmpeg', ['-version'])
  } catch (e) {
    if (e.code === 'ENOENT') return t.skip('FFmpeg unavailable')
    throw e
  }
  execFileSync('ffmpeg', [
    '-v',
    'error',
    '-f',
    'lavfi',
    '-i',
    'testsrc=size=128x128:rate=4',
    '-frames:v',
    '4',
    '-c:v',
    'ffv1',
    join(root, 'clip.mkv'),
  ])
  const options = { kind: 'vfx', rows: [{ label: 'pulse', video: 'clip.mkv' }] }
  await assert.rejects(render('effect', { ...options, ticks: [0, 2, 99] }), /pulse .*99.*clip.mkv/)
  const result = await render('effect', { ...options, ticks: [0, 2, 3] })
  assert.equal(result.hashes[0].sha256, await sha('clip.mkv'))
  assert.deepEqual(
    result.hashes.slice(1).map((h) => h.slot),
    [0, 2, 3],
  )
  assert.deepEqual(result.warnings, [])
})
