import { copyFile, mkdtemp, rm } from 'node:fs/promises'
import { basename, join } from 'node:path'
import { tmpdir } from 'node:os'
import { pathToFileURL } from 'node:url'

// Supply a Playwright Browser and a replay that asserts the game's visible outcome.
export async function checkOffline(browser, html, replay, options = {}) {
  const dir = await mkdtemp(join(tmpdir(), 'offline-game-'))
  const file = join(dir, basename(html))
  const faults = new Set()
  let context
  try {
    await copyFile(html, file)
    context = await browser.newContext({ ...options, storageState: undefined, offline: true, serviceWorkers: 'block' })
    context.on('request', request => {
      const url = new URL(request.url())
      if (['http:', 'https:'].includes(url.protocol) ||
          (url.protocol === 'file:' && url.pathname !== pathToFileURL(file).pathname)) {
        faults.add(`External resource: ${url.protocol}//${url.host}${url.pathname}`)
      }
    })
    context.on('page', page => {
      page.on('pageerror', error => faults.add(error.message))
      page.on('console', message => {
        if (message.type() === 'error') faults.add(message.text())
      })
      page.on('websocket', () => faults.add('WebSocket connection attempted'))
      page.on('crash', () => faults.add('Page crashed'))
    })
    const page = await context.newPage()
    await page.goto(pathToFileURL(file).href)
    await replay(page)
  } catch (error) {
    if (!faults.size) throw error
    throw new Error([...faults].join('\n'), { cause: error })
  } finally {
    try {
      await context?.close()
    } finally {
      await rm(dir, { recursive: true, force: true })
    }
  }
  if (faults.size) throw new Error([...faults].join('\n'))
}
