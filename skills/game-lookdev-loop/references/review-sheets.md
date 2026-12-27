# Visual review sheets

Use [review-sheet.mjs](../scripts/review-sheet.mjs) during production or when asked to generate inspection images. Pick the smallest comparison that could expose the defect. Preserve the original frames, input trace and continuous clip. A sheet shows sampled appearance. It cannot establish control, contact force, sound, frame cost or what happened between samples.

## Run

From a project with Node, Playwright and its Chromium already available, save one JSON plan and choose a new output directory. Resolve input paths relative to the plan. Use local, trusted files. GLB input uses Blender and the sibling [model inspector](../../game-modeling/scripts/inspect_model.py). Video input uses FFmpeg. Existing stills need neither. If a dependency is unavailable, use the game's native captures and review the same slots manually.

```sh
node .agents/skills/game-lookdev-loop/scripts/review-sheet.mjs plan.json review-01
```

Choose 2–48 columns of evidence per row, 1–12 named rows. Long runs wrap. Split dense comparisons by event. Keep one resolution within a row. Use static PNG, JPEG or WebP files in slot order. Keep the build ID, camera, seed, clock rate and any rendering overrides with the capture. Label each different build or camera in the row. Confirm matching clocks and framing before comparing.

### Asset

```json
{
  "kind":"asset", "subject":"Latch", "build":"r17 / imported prop",
  "model":"latch.glb", "views":["front","quarter","right","rear","back-quarter","left"]
}
```

The inspector also supports `top`. Compare silhouette, backside, scale cues, seams and resting plane. Recheck pivots and materials inside the game. For existing renders replace `model` with `"rows":[{"label":"In game","files":[...]}]` and name the actual views. A synthesized view is a hypothesis.

### Motion and contact

```json
{
  "kind":"motion", "subject":"Plant and pivot", "build":"r17 / 120 Hz / seed 21",
  "ticks":[80,88,96],
  "rows":[
    {"label":"Side","files":["s80.png","s88.png","s96.png"]},
    {"label":"Back","files":["b80.png","b88.png","b96.png"]}
  ]
}
```

Start with anticipation, load, support, release and recovery as applicable. Add adjacent frames around a suspected slip. Inspect weight transfer, occlusion and joint arcs from both views. For a detail sheet use the same trace with a fixed camera. Draw a box around the entire interaction in original pixels measured from the top left. All contact rows use the same frame dimensions and box.

```json
{
  "kind":"contact", "subject":"Heel vs deck", "build":"r17 / 120 Hz / seed 21",
  "ticks":[87,88,89], "crop":[120,142,96,68],
  "rows":[{"label":"Side","files":["s87.png","s88.png","s89.png"]}]
}
```

The outline locates the detail in the uncropped frame. Match it to the runtime socket or sole distance over the hold. If the camera pans away, recapture or split the interval. A tracking error can mimic a slide.

### VFX

```json
{
  "kind":"vfx", "subject":"Pulse", "build":"r17 / 60 fps / event at frame 48",
  "ticks":[30,42,47,48,55,76],
  "rows":[{"label":"Hit","video":"hit.mp4"},{"label":"Cancel","video":"cancel.mp4"}]
}
```

For video, ticks are **zero-based decoded frame indices** on the first video stream. Align starts and rates first. For variable rates, locate each event by presentation timestamp and supply the corresponding stills. For images, ticks identify simulation steps or recorded frames. Never silently mix clocks.

Compare idle, wind-up, warning boundary, impact, sustain and clear as appropriate. Check the origin while moving, the real damage radius and the exact state change. Cancel before impact, retrigger during decay and try reduced motion. Verify no stale emitter, light, shake or distortion survives reset. Preserve readable timing and range without strong flashes. Check the depth pass excludes effects that read its depth. Review normal-speed playback for legibility.

## Freeze a live game

Use a project-specific adapter. The following assumes a test build with a replay hook that resets or steps to the requested tick, renders, then holds **all** clocks. Return the observed rendered tick. Keep input, simulation and camera fixed while capturing. This example does not add the hook to a game.

```js
import { captureTicks } from './.agents/skills/game-lookdev-loop/scripts/review-sheet.mjs'

const files = await captureTicks(page, 'side-r17', [80, 88, 96], (page, tick) =>
  page.evaluate(async n => {
    await window.qa.seekAndFreeze(n)
    return window.qa.renderedTick
  }, tick)
)
```

Use the returned absolute paths as one row's files. Capture the alternate camera from the same replay. A mismatched tick stops sampling. Preserve any earlier frames separately. Confirm the action is reachable with real controls in a separate run.

## Interpret the result

Open `sheet.png` and check each label against the intended state. `evidence.json` records the plan, per-row native dimensions, source and sample SHA-256 hashes, sheet hash and 64×64 pixel diagnostics. Keep private paths out of shared reports.

- Exit 0 means the sheet rendered without a heuristic warning. Inspect every sample anyway.
- Exit 2 preserves both files for review. Warnings flag luminance span below 2, over 98% nearly black pixels, or adjacent mean absolute RGB change below 0.05 on an 8-bit scale. Contact measures only the box. Confirm intentional holds, symmetric views and dark fades against the original. Check the scene without the HUD when a blank frame is suspected.
- Exit 1 indicates an input, dependency or render error. Fix the offending slot, dimensions or missing source and retry. An existing output directory is never overwritten.
