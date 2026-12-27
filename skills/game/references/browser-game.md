# Browser games and Three.js

Use the sections that fit the request. Keep the project's engine, dependencies and delivery target. A standalone file and a hosted build can share source while using different asset policies.

## Prove the game in the browser

Before capture, list the required build, seed, viewport, input, expected state and visible consequence for each case. Match the loaded build and recorded state to the picture. Separate missing cases from failures. Check the actual deployment subpath and keep debug controls out of the release.

For repeatable shots expose a test-only clock, seeded reset, input replay and independent camera. Step to an integer tick, render, freeze and report the actual tick. Compare [matched views and event frames](../../game-lookdev-loop/references/review-sheets.md) around the reported second, then replay with normal controls. Directly setting a win state only tests its presentation.

Use a trigger for a simple pickup. For moving bodies give one system ownership of position and contact events. Step physics at a fixed interval, bound catch-up and interpolate display poses. Sweep or use continuous collision detection for fast, small objects. Cross a thin barrier at maximum speed, graze it, stay inside a trigger, then retry. Verify each intended consequence happens exactly once.

- Choose a short route with a decision, a visible consequence and a reset. Run it on the intended renderer before expanding the world. Bind keyboard, pointer and touch to the same actions. Keep simulation state independent of scene objects so a quality switch cannot reset a puzzle.
- Give each pointer a job until release or cancellation. Clear held input on blur, lost capture and pause. Resume from the current clock without simulating the hidden interval. Test walking while turning, letting go over a button, rotating mid-gesture and interrupting an action. Start audio from a player gesture and check actual playback.
- In Three.js update the camera projection after resizing. Match the drawing buffer to the quality budget and send its physical dimensions to screen-space passes. Match hit tests to the canvas's CSS bounds. Recheck framing, controls and legibility at both aspect extremes.
- Test the normal route with real input and a contrasting strategy from the same starting state. For a gaze mechanic, compare the same view with and without the target at the last visible sliver and after full occlusion. Recheck after dressing, wind and LOD changes. For photography, trigger then cancel on adjacent frames. Compare stored image, sound, flash and progress, then reload.

## Choose a code-built asset

When a family needs consistent variation or a moving part must match gameplay, prototype one procedural model before multiplying it. Use the project renderer. Preserve the option to use an authored mesh for a difficult close-up. Parameterize the silhouette, separate moving pivots, derive contact geometry from the same dimensions and attach effects to measured motion. For a vehicle, try two wheelbases over one crest. Check suspension travel, tire contact and dust onset on both, then review in the player camera with effects off and on. Compare actual transfer size, cold start and frame cost on the target. Relax a soft size goal only within the agreed allowance. Keep a lower-cost alternative if the gain is invisible.

## Generate geometry that survives a turn

Start with the [shared blockout](../../game-lookdev-loop/references/world-building.md) if building a world. Pick a parameterized family for repeated forms and reserve hand-built silhouettes or [authored assets](../../game-modeling/SKILL.md) for close inspection.

1. Derive stable randomness from world seed, cell and object ID. Generate anchors in common units. Reserve walkable space, interaction reach and sightlines before scattering props. Derive collision and occlusion from the same placements. Keep gameplay geometry stable across detail levels.
2. For a repeated form such as a leaf, sample a bent spine. Offset paired edge vertices by the width profile along a twisting cross axis. Join neighboring pairs, set UVs along arc length, then compute normals and bounds. Check both sides in grazing light. Vary silhouette, damage and tilt in clusters.
3. Group compatible geometry and material by spatial cell. With InstancedMesh, compose each transform in mesh-local space, call setMatrixAt, mark instanceMatrix.needsUpdate after edits and refresh bounds for moved instances. Allow for shader displacement. Keep an instance-to-object lookup for picking.
4. Compare a close approach, turn, cell crossing and distant silhouette with fixed seed and camera. Check for a pile at the origin, missing backs, synchronized motion, popping and blocked turns. Record frame cost on the actual device before accepting denser dressing.

## Build and debug a custom shader

For a changing slope or wave, share the height function or lookup table, coordinates, time and interpolation between simulation and rendering. For overhangs also track the surface parameter or branch. Compare board contacts against displaced vertices across tile boundaries and quality changes. Store local height offsets when half precision loses small variations at distance.

Pan at the lowest supported resolution. Attenuate subpixel detail using the projected footprint, isolate shadow sampling noise and compare edge filtering with post-processing off and on. Measure on the target before changing resolution dynamically. Add hysteresis and recheck every screen-space pass after each resize.

- Pick a reference cue and its failure view. For water, compare above, across and below the surface while turning. Keep a material bypass and capture the same frame with the effect off.
- Use the existing material when its lighting fits. For a WebGL ShaderMaterial, name the coordinate space of every varying. Pass world position through the instance transform before modelMatrix. Drive time from simulation, clamp or reset discontinuities and update resolution on resize. Inspect UV, normals, depth and masks separately as false colors before mixing layers.
- For refraction render only the intended layer into a separate target, excluding the sampling surface. Restore target, viewport and layer mask afterwards. Distort projected coordinates with the surface normal, fade near invalid edges and decide which pass owns foreground objects. Turn the camera and cross the waterline to catch feedback, double silhouettes or a visible seam.
- Keep lighting math linear. Decode color textures once, keep normal and mask data unconverted, apply tone mapping and display conversion once at final output. Match animated silhouettes and alpha cutouts in depth and shadow passes. For onBeforeCompile variants, distinguish generated programs in the cache key.
- Exercise every used variant in the built game. Check browser shader diagnostics, transparent ordering, motion, depth and low-quality fallback. Compare against [renderer-specific checks](../../game-lookdev-loop/references/diagnosis.md). Report software rendering separately from hardware performance.

## Ship a single HTML file when requested

1. Keep a normal multi-file build for debugging. Build the offline variant in a separate destination. Bundle the entry and lazy scenes into one JS graph, disable preload links, combine CSS and resolve assets through the bundler. Inspect its output manifest for extra chunks. Use the installed bundler's options.
2. Inline the actual entry and styles at their original positions. Escape closing script and style tags in embedded strings. Use replacement callbacks so dollar sequences in bundled code survive. Convert asset references including CSS fonts, posters, audio and GLBs to typed data URLs or embedded bytes. Resolve nested glTF buffers, decoders, workers and WASM too. Replace source references by exact resolved path. Fail on unknown dependencies.
3. Keep licenses with the deliverable. If archived, extract and compare the HTML bytes to the release build. Test only that file in a clean folder with network disabled and fresh storage. Visit late-loaded stages, exercise settings and audio, finish and retry. Reopen to test saves and exports when supported. Record the actual browser and storage limitations.

### Check an offline route

Use the project's Playwright browser with [checkOffline](../scripts/check-offline.mjs), or perform the equivalent checks manually. From the game root with the skills installed, adapt the following to real controls and a visible consequence. The callback owns the gameplay assertions.

```js
import { chromium } from 'playwright'
import { checkOffline } from './.agents/skills/game/scripts/check-offline.mjs'

const browser = await chromium.launch()
try {
  await checkOffline(browser, 'dist/game.html', async page => {
    await page.locator('#start').click()
    await page.locator('#hud').waitFor()
    await page.keyboard.press('p')
    await page.locator('#pause-page').waitFor()
    await page.locator('#resume').click()
    await page.locator('#pause-page').waitFor({ state: 'hidden' })
  })
} finally {
  await browser.close()
}
```

The helper copies only the HTML to a temporary folder and checks observed requests and browser errors during the replay. A pause test covers startup and resume only. It cannot certify unvisited scenes, audible output, a physical phone or frame rate. Keep evidence outside the temporary folder.
