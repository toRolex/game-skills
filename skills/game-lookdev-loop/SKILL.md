---
name: game-lookdev-loop
description: Build a playable 3D world from reference views, scale one scene to a district, or diagnose and polish an existing 3D game's lighting, materials, and shaders against real references. Use for 街道太假、像样板间、照着目标图做、转身就穿帮, cinematic lookdev, shimmer, matched screenshot reports, asset turnarounds, motion and contact sheets, VFX timing, and visual regressions in motion.
---

# Game lookdev loop

Respect the approved look and framing. Use the project design brief if present, then the supplied references and scene. Identify the focal object, device and frame budget. State assumptions. Use art direction for open style choices.

Consultations use existing evidence and leave files untouched. Audits stop after diagnosis. For reports alone verify capture comparability then go to reporting. For [scene matching and independent review](references/scene-match.md), choose review rules before tuning.

For a new playable environment, multi-view build or district expansion, follow [world building](references/world-building.md) through the merged lighting pass. For a local fix, stay with the affected views below.

## Lock the comparison

For assets, motion, contact details or effect timing, generate [visual review sheets](references/review-sheets.md) from matched renders or a frozen replay. Fix the main light for the first comparison. Before adding variants, check a grayscale thumbnail without bloom and turn past the object at low quality. Distinguish hazards and pickups by silhouette or movement. Include the same short moving segment in blind comparisons.

Capture the defect and a regression view. Cover 2–4 lighting states for a broad pass. Save untouched baseline, build ID, inputs and timing trace. Use the game's replay path. Lock camera pose, projection, FOV axis, viewport, resolution scale, quality, weather, clock, seed, tick, HUD and exposure history. Replay the same transition for auto-exposure.

Preserve work in progress. Capture an isolated base if needed. Use fresh round folders. Inspect every frame for loading screens, blanks and wrong scenes. Keep [source references, synthetic targets](references/target-synthesis.md) and gameplay captures distinct.

## Diagnose

Use [symptom checks](references/diagnosis.md) on the active renderer. Change one variable at a time, starting with existing quality switches. Rank findings by shot and region, observed gap, discriminating test, responsible mesh, slot, light, node or shader line and pass criterion. Label untested hypotheses.

Fix confirmed defects first. Route scale and passage to layout, mesh and pivot to modeling, skin and contact to character work. Retest the same view. Prefer reversible switches in one build. Match settings across compile variants and bakes. Weigh measured costs separately from taste. For alternatives consult `../game-craft-sweep/catalog.md` when installed.

## Verify in play

For a narrow fix check its outcome and nearest regression. For a full pass cover the following in one or more captures. Prioritize the largest gap and reserve integration and replay time. At deadline return the best verified version with missing checks explicit.

1. **Composition and cost.** Read the 160 px grayscale strip for the first focal point. Check full frames for silhouette separation, navigable paths, highlight detail, threats in shadow, light motivation, exposure, and frame-time headroom.
2. **Detail and materials.** Compare native-resolution crops with identical boxes for edge thickness, grounding, wear, and reflections. Recheck at another angle and distance. Keep full frames and record crop coordinates.
3. **Motion, timing, and fallback.** Record rest, panning, quick turns, disocclusions, and lighting-boundary crossings. Watch at playback speed, then step through shimmer, ghosting, lost reflections, and exposure jumps. Time separately on the target device after warm-up with capture and overlays off. Record sample counts, median, and p95 at rest and in motion, CPU and GPU breakdowns, and deltas against `1000 / target FPS` ms. If over budget, isolate the expensive stage, scale back, and reverify. Disclose missing hardware or budget.

Test fallback on **untouched original versus final build with the change disabled**. Use `--expect-identical` for deterministic renders. For noisy renders, lock everything possible, measure repeat-capture baseline variation, and compare residual location, size, and frequency. Mark parity unverified if inconclusive.

## Reporting

Run [visual_report.py](scripts/visual_report.py) on same-size 8-bit captures into a fresh `--out` directory. Set `RUN` to the capture folder and `BASE` and `CANDIDATE` to build IDs. Repeat `--pair` for multiple shots (`NAME|BEFORE|AFTER|[TARGET]|[REF]|[NOTE]`, leaving unused fields empty).

```bash
uv run --no-project python .agents/skills/game-lookdev-loop/scripts/visual_report.py \
	--out "${RUN:?Set RUN to the capture directory}/report" --title "门厅逆光" --base "$BASE" --after "$CANDIDATE" \
	--expect-change --pair "入口|$RUN/before.png|$RUN/after.png|||保留门内暗部台阶"
```

- Add `--with pillow` before `python` for grayscale, indexed, or interlaced PNG, JPEG, or WebP. Export high-bit-depth sources to 8-bit display images.
- Set `--threshold` from measured baseline noise for subtle edits. Omit both flags only for exploratory runs and inspect captures directly.
- Inspect originals, red diff and grayscale strip. Recapture repairs. Check `manifest.json` for `failures`, `pixelsIdentical` (`identical` checks file hashes only), changed count and percent, p01, p05, p50, p95, and `highlightClipPct` (any RGB channel at or above 250 flags review).

Never mix luminance scales. `visual_report.py` measures full-frame encoded RGB luma on 0 to 255, including transparent pixels, without ICC conversion or compositing. For opaque region checks, if installed, run `uv run --no-project ../game-art-direction/scripts/palette.py IMAGE --region wall=X,Y,W,H` from this skill's directory (linear sRGB relative luminance `Y` on 0 to 1).

For independent scene acceptance, [check each scored target](references/scene-match.md#check-a-scored-target-offline) with [scene_review.py](scripts/scene_review.py).

Lead the handoff with local paths to `report.html`, key after frames, motion evidence, and timing traces. When `embedded` is false, deliver the whole folder. Summarize defects, fixes, trade-offs, and exact verification status across stills, motion, cost, and fallback.
