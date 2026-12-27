import { execFileSync } from 'node:child_process'
import { createHash } from 'node:crypto'
import { mkdir, readFile, rename, writeFile } from 'node:fs/promises'
import { join, resolve } from 'node:path'
import { checkOffline } from './check-offline.mjs'

function timestamp(ms) {
  return new Date(ms).toISOString().slice(11, 23).replace('.', ',')
}

function validate(steps, live) {
  if (!Array.isArray(steps) || !steps.length) throw new Error('Supply at least one chapter')
  for (const step of steps) {
    if (
      typeof step?.caption !== 'string' ||
      !step.caption.trim() ||
      /[\r\n<>{}\\]/.test(step.caption) ||
      [...step.caption].length > 28
    )
      throw new Error('Use a plain caption of 1–28 characters per chapter')
    if (live && typeof step.run !== 'function') throw new Error('Each chapter needs a checked replay')
  }
}

async function encode(source, chapters, out, replay) {
  const duration = Number(
    execFileSync(
      'ffprobe',
      ['-v', 'error', '-show_entries', 'format=duration', '-of', 'default=nk=1:nw=1', source],
      { encoding: 'utf8' },
    ),
  )
  if (!(duration > 0 && duration < 86400)) throw new Error('Cannot time this recording')
  const rawMs = Math.round(duration * 1000)
  // Playwright starts recording before navigation. Trim startup using elapsed replay time.
  const trimMs = replay ? Math.max(0, rawMs - replay.elapsedMs) : 0
  const end = rawMs - trimMs
  if (replay)
    await writeFile(join(out, 'replay.json'), JSON.stringify({ ...replay, trimMs, chapters }, null, 2) + '\n')
  const cues = chapters.map(({ startMs, caption }, i) => {
    const stop = chapters[i + 1]?.startMs ?? end
    if (!Number.isSafeInteger(startMs) || startMs < 0 || stop - startMs < 200)
      throw new Error('Check chapter order and recording length at ' + caption)
    return i + 1 + '\n' + timestamp(startMs) + ' --> ' + timestamp(stop) + '\n' + caption + '\n'
  })
  await writeFile(join(out, 'chapters.srt'), cues.join('\n'))
  // Keep subtitles below the source image so they cannot hide a HUD or interaction.
  const vf =
    'scale=1280:720:force_original_aspect_ratio=decrease,pad=1280:816:(ow-iw)/2:(720-ih)/2:color=0x141b26,setsar=1,' +
    "subtitles=chapters.srt:force_style='FontName=Noto Sans CJK SC,FontSize=12,MarginV=8,Outline=0,Shadow=0'"
  execFileSync(
    'ffmpeg',
    [
      '-v',
      'error',
      '-xerror',
      '-nostdin',
      '-ss',
      String(trimMs / 1000),
      '-i',
      source,
      '-map',
      '0:v:0',
      '-an',
      '-vf',
      vf,
      '-c:v',
      'libx264',
      '-threads',
      '4',
      '-preset',
      'veryfast',
      '-pix_fmt',
      'yuv420p',
      '-movflags',
      '+faststart',
      'draft.mp4',
    ],
    { cwd: out },
  )
  execFileSync('ffmpeg', ['-v', 'error', '-xerror', '-i', 'draft.mp4', '-f', 'null', '-'], { cwd: out })
  await rename(join(out, 'draft.mp4'), join(out, 'walkthrough.mp4'))
  return join(out, 'walkthrough.mp4')
}

// For an engine capture with separately verified, zero-based chapter offsets.
export async function captionRecording(source, chapters, directory) {
  validate(chapters, false)
  await mkdir(directory)
  return encode(resolve(source), chapters, resolve(directory))
}

// A rejected assertion leaves the raw take available for diagnosis and publishes no walkthrough.
export async function recordWalkthrough(
  browser,
  html,
  steps,
  directory,
  { viewport = { width: 1280, height: 720 }, prepare, reducedMotion } = {},
) {
  validate(steps, true)
  const out = resolve(directory)
  await mkdir(out)
  const chapters = []
  const sha256 = createHash('sha256')
    .update(await readFile(html))
    .digest('hex')
  let video, elapsedMs
  await checkOffline(
    browser,
    html,
    async (page) => {
      video = page.video()
      if (prepare) await prepare(page)
      const start = performance.now()
      for (const { caption, run } of steps) {
        const startMs = chapters.length ? Math.round(performance.now() - start) : 0
        await run(page)
        // Wait for the compositor as well as the assertion on slow renderers.
        await page.screenshot({ timeout: 90000 })
        await page.waitForTimeout(Math.max(1600, [...caption].length * 105))
        chapters.push({ startMs, caption })
      }
      elapsedMs = Math.round(performance.now() - start)
    },
    { viewport, reducedMotion, recordVideo: { dir: out, size: viewport } },
  )
  const source = await video.path()
  return encode(source, chapters, out, { sha256, viewport, reducedMotion, elapsedMs })
}
