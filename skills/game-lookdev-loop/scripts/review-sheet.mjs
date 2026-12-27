import { execFileSync } from 'node:child_process'
import { createHash } from 'node:crypto'
import { createReadStream } from 'node:fs'
import { tmpdir } from 'node:os'
import { mkdir, mkdtemp, readFile, rm, writeFile } from 'node:fs/promises'
import { createRequire } from 'node:module'
import { dirname, join, resolve } from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'

const kinds = ['asset', 'motion', 'contact', 'vfx']
const sha = (bytes) => createHash('sha256').update(bytes).digest('hex')
const text = (value) => typeof value === 'string' && value.trim().length > 0

function checkTicks(ticks) {
  if (
    !Array.isArray(ticks) ||
    !ticks.length ||
    !ticks.every((x, i) => Number.isSafeInteger(x) && x >= 0 && (!i || x > ticks[i - 1]))
  )
    throw new Error('Supply strictly increasing nonnegative frame numbers in ticks')
}

function validate(plan) {
  if (!plan || typeof plan !== 'object') throw new Error('Expected a plan object')
  const { kind, build, subject, rows, ticks, crop, views, model } = plan
  if (!kinds.includes(kind) || !text(build) || !text(subject))
    throw new Error('Expected kind (asset, motion, contact, vfx), build and subject')
  if (kind === 'asset') {
    if (
      ticks !== undefined ||
      !Array.isArray(views) ||
      !views.every(text) ||
      new Set(views.map((v) => v.trim())).size !== views.length
    )
      throw new Error('Supply distinct view names')
  } else {
    if (views !== undefined) throw new Error('Only assets use views')
    checkTicks(ticks)
  }
  const count = kind === 'asset' ? views.length : ticks.length
  if (count < 2 || count > 48) throw new Error('Choose 2–48 samples per row')
  if (
    kind === 'contact' &&
    (!Array.isArray(crop) ||
      crop.length !== 4 ||
      !crop.every(Number.isSafeInteger) ||
      crop[0] < 0 ||
      crop[1] < 0 ||
      crop[2] <= 0 ||
      crop[3] <= 0)
  )
    throw new Error('Contact requires crop [x, y, width, height] in source pixels')
  if (kind !== 'contact' && crop !== undefined) throw new Error('Only contact uses crop')
  if (model !== undefined) {
    if (kind !== 'asset' || !text(model) || !model.toLowerCase().endsWith('.glb') || rows !== undefined)
      throw new Error('Use model for one GLB asset without rows')
    return
  }
  if (
    !Array.isArray(rows) ||
    !rows.length ||
    rows.length > 12 ||
    !rows.every((r) => text(r?.label)) ||
    new Set(rows.map((r) => r.label.trim())).size !== rows.length
  )
    throw new Error('Supply 1–12 distinctly labelled rows')
  for (const { label, files, video } of rows) {
    if (video !== undefined) {
      if (kind === 'asset' || !text(video) || files !== undefined)
        throw new Error('Use one video or files per timed row')
    } else if (!Array.isArray(files) || files.length !== count || !files.every(text)) {
      throw new Error(`${label}: expected ${count} files`)
    }
  }
}

// The game owns the clock. A sample is valid only when its hook confirms the rendered tick.
export async function captureTicks(page, dir, ticks, pose) {
  checkTicks(ticks)
  await mkdir(dir)
  const files = []
  for (const tick of ticks) {
    const actual = await pose(page, tick)
    if (actual !== tick) throw new Error(`Requested tick ${tick}, got ${actual}`)
    const file = resolve(dir, String(tick) + '.png')
    await page.screenshot({ path: file })
    files.push(file)
  }
  return files
}

async function sources(plan, base, out) {
  if (plan.model) {
    const script = fileURLToPath(new URL('../../game-modeling/scripts/inspect_model.py', import.meta.url))
    const raw = join(out, 'model')
    execFileSync(
      'blender',
      [
        '-b',
        '--factory-startup',
        '--disable-autoexec',
        '--python-exit-code',
        '2',
        '-P',
        script,
        '--',
        resolve(base, plan.model),
        raw,
        '--render',
        'material',
        '--size',
        '512',
        '--samples',
        '4',
        '--views',
        ...plan.views,
      ],
      { stdio: 'inherit' },
    )
    return [{ label: 'GLB / Blender', files: plan.views.map((view) => join(raw, view + '.png')) }]
  }
  return plan.rows.map(({ label, video, files }, i) => {
    if (files) return { label, files: files.map((f) => resolve(base, f)) }
    const filter = plan.ticks.map((n) => 'eq(n\\,' + n + ')').join('+')
    const prefix = join(out, 'video-' + i + '-')
    execFileSync('ffmpeg', [
      '-nostdin',
      '-v',
      'error',
      '-protocol_whitelist',
      'file,pipe',
      '-i',
      resolve(base, video),
      '-map',
      '0:v:0',
      '-vf',
      'select=' + filter,
      '-fps_mode',
      'passthrough',
      '-frames:v',
      String(plan.ticks.length),
      '-start_number',
      '0',
      prefix + '%d.png',
    ])
    return { label, files: plan.ticks.map((_, j) => prefix + j + '.png') }
  })
}

// Run in an isolated, offline page so the game clock and page styles cannot affect the sheet.
async function compose({ plan, rows }) {
  const { kind, subject, build, crop } = plan
  const labels = plan.views ?? plan.ticks.map((n) => 'f ' + n)
  const count = labels.length
  const columns = Math.min(count, count === 6 && kind === 'asset' ? 3 : 6)
  const width = Math.floor(1440 / columns)
  const height = kind === 'asset' ? Math.min(width, 390) : Math.min(340, Math.round(width * 0.72))
  const lines = rows.length * Math.ceil(count / columns) * (crop ? 2 : 1)
  const canvas = document.createElement('canvas')
  canvas.width = 1440
  canvas.height = 86 + lines * (height + 40)
  if (canvas.height > 16000) throw new Error('Split this sheet into smaller runs')
  const c = canvas.getContext('2d')
  c.fillStyle = '#10141c'
  c.fillRect(0, 0, canvas.width, canvas.height)
  function caption(str, x, y, size, color, maxWidth) {
    c.fillStyle = color
    c.font = '600 ' + size + 'px system-ui, sans-serif'
    c.fillText(str, x, y, maxWidth)
  }
  caption(kind.toUpperCase() + '   /   ' + subject, 12, 34, 24, '#f5f7fc', 1416)
  caption(
    build +
      '    ·    ' +
      rows.length +
      (rows.length === 1 ? ' ROW' : ' ROWS') +
      '    /    ' +
      count +
      ' SAMPLES',
    12,
    61,
    16,
    '#aabbd6',
    1416,
  )
  const probe = document.createElement('canvas')
  probe.width = probe.height = 64
  const pc = probe.getContext('2d', { willReadFrequently: true })
  const results = []
  const background = kind === 'asset' ? '#e1e4ec' : '#07090f'
  let size
  let line = 0
  for (const { label, images, files } of rows) {
    if (!crop) size = undefined
    let previous
    const signals = []
    for (const [i, data] of images.entries()) {
      const im = new Image()
      im.src = data
      try {
        await im.decode()
      } catch {
        throw new Error(label + ' / ' + labels[i] + ': cannot decode ' + files[i])
      }
      const w = im.naturalWidth,
        h = im.naturalHeight
      size ??= [w, h]
      if (size[0] !== w || size[1] !== h) throw new Error(label + ': inconsistent source dimensions')
      if (crop && (crop[0] + crop[2] > w || crop[1] + crop[3] > h))
        throw new Error('Contact crop exceeds frame')
      const x = (i % columns) * width + 5
      const top = 78 + (line + Math.floor(i / columns) * (crop ? 2 : 1)) * (height + 40)
      const rect = crop ?? [0, 0, w, h]
      pc.fillStyle = background
      pc.fillRect(0, 0, 64, 64)
      pc.drawImage(im, ...rect, 0, 0, 64, 64)
      const pixels = pc.getImageData(0, 0, 64, 64).data
      let delta = 0,
        low = 255,
        high = 0,
        black = 0
      for (let j = 0; j < pixels.length; j += 4) {
        const luma = pixels[j] * 0.2126 + pixels[j + 1] * 0.7152 + pixels[j + 2] * 0.0722
        if (luma < 5) black++
        low = Math.min(low, luma)
        high = Math.max(high, luma)
        if (previous)
          delta +=
            Math.abs(pixels[j] - previous[j]) +
            Math.abs(pixels[j + 1] - previous[j + 1]) +
            Math.abs(pixels[j + 2] - previous[j + 2])
      }
      signals.push({
        range: high - low,
        blackFraction: black / 4096,
        delta: previous ? delta / (64 * 64 * 3) : null,
      })
      previous = pixels
      function tile(y, [sx, sy, sw, sh], name) {
        const fit = Math.min((width - 10) / sw, height / sh)
        const dx = x + (width - 10 - sw * fit) / 2,
          dy = y + (height - sh * fit) / 2
        c.fillStyle = background
        c.fillRect(x, y, width - 10, height)
        c.drawImage(im, sx, sy, sw, sh, dx, dy, sw * fit, sh * fit)
        caption(name + '   /   ' + labels[i], x + 3, y + height + 23, 16, '#dce6fc', width - 16)
        return [dx, dy, fit]
      }
      const [dx, dy, fit] = tile(top, [0, 0, w, h], label)
      if (crop) {
        c.strokeStyle = '#ffb153'
        c.lineWidth = 2
        c.strokeRect(dx + crop[0] * fit, dy + crop[1] * fit, crop[2] * fit, crop[3] * fit)
        tile(top + height + 40, crop, 'DETAIL')
      }
    }
    results.push({ label, size, signals })
    line += Math.ceil(count / columns) * (crop ? 2 : 1)
  }
  return { png: canvas.toDataURL().split(',')[1], results }
}

async function collect(plan, base, scratch) {
  const hashes = []
  const rows = []
  for (const source of plan.model ? [plan.model] : plan.rows.map((r) => r.video).filter(Boolean)) {
    const hash = createHash('sha256')
    for await (const chunk of createReadStream(resolve(base, source))) hash.update(chunk)
    hashes.push({ file: source, sha256: hash.digest('hex') })
  }
  const inputs = await sources(plan, base, scratch)
  for (const [index, { label, files }] of inputs.entries()) {
    const images = []
    for (const [i, file] of files.entries()) {
      const slot = plan.views?.[i] ?? plan.ticks[i]
      const name = plan.rows?.[index].files?.[i] ?? (plan.model || plan.rows[index].video)
      const bytes = await readFile(file).catch((err) => {
        throw new Error(label + ' / ' + slot + ': missing sample from ' + name, { cause: err })
      })
      const type = bytes.length >= 4 ? bytes.readUInt32BE(0) : null
      const format =
        type === 0x89504e47
          ? 'png'
          : type >>> 8 === 0xffd8ff
            ? 'jpeg'
            : type === 0x52494646 && bytes.toString('ascii', 8, 12) === 'WEBP'
              ? 'webp'
              : null
      if (!format) throw new Error(label + ' / ' + slot + ': expected PNG, JPEG or WebP: ' + name)
      images.push('data:image/' + format + ';base64,' + bytes.toString('base64'))
      hashes.push({ label, slot, file: name, sha256: sha(bytes) })
    }
    rows.push({ label, images, files })
  }
  return { rows, hashes }
}

export async function reviewSheet(browser, manifest, directory) {
  const base = dirname(resolve(manifest)),
    out = resolve(directory)
  const plan = JSON.parse(await readFile(manifest, 'utf8'))
  validate(plan)
  await mkdir(out)
  try {
    const scratch = await mkdtemp(join(tmpdir(), 'review-sheet-'))
    let inputs
    try {
      inputs = await collect(plan, base, scratch)
    } finally {
      await rm(scratch, { recursive: true, force: true })
    }
    const page = await browser.newPage({ offline: true })
    let sheet
    try {
      sheet = await page.evaluate(compose, { plan, rows: inputs.rows })
    } finally {
      await page.close()
    }
    const { png, results } = sheet
    const warnings = []
    const slots = plan.views ?? plan.ticks
    for (const { label, signals } of results) {
      for (const [i, s] of signals.entries()) {
        const where = label + ' / ' + slots[i]
        if (s.range < 2 || s.blackFraction > 0.98) warnings.push(where + ': near-flat or mostly black sample')
        if (i && s.delta < 0.05) warnings.push(where + ': nearly unchanged since ' + slots[i - 1])
      }
    }
    const bytes = Buffer.from(png, 'base64')
    await writeFile(join(out, 'sheet.png'), bytes)
    const report = { plan, hashes: inputs.hashes, results, warnings, sheetSha256: sha(bytes) }
    await writeFile(join(out, 'evidence.json'), JSON.stringify(report, null, 2) + '\n')
    return report
  } catch (error) {
    await rm(out, { recursive: true, force: true })
    throw error
  }
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const [file, out] = process.argv.slice(2)
  if (!file || !out) throw new Error('Usage: node review-sheet.mjs plan.json NEW_DIRECTORY')
  const project = createRequire(resolve('package.json'))
  const browser = await project('playwright').chromium.launch()
  try {
    const { warnings } = await reviewSheet(browser, file, out)
    console.log(join(out, 'sheet.png'))
    if (warnings.length) {
      console.warn(warnings.join('\n'))
      process.exitCode = 2
    }
  } finally {
    await browser.close()
  }
}
