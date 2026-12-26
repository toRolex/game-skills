# Reference analysis and patch measurement

Choose a view matching gameplay camera height and action. Tag each observation `measured`, `inferred`, or `proposed`. Photographed color bakes in lighting, exposure, and display transforms. Treat it as a display target, never as a direct material base color.

| Issue | Isolate | In-game test |
| --- | --- | --- |
| Doorway unreadable across the room | Opening, trim, and wall at one exposure | Hold camera fixed, adjust one value group, and test an oblique approach |
| Prop looks too small | Silhouette against a known size at the same depth | Check at gameplay FOV beside a hand, door, or scale anchor |
| Air feels flat | Value and saturation at near, mid, and far landmarks | Check depth separation in motion plus UI and cue legibility |
| Character vanishes while turning | Lit and shaded sides against each background | Rotate through competing lights and check edge separation and specular clipping |

## Measure patches

Run from the game root with `X,Y,W,H` (`left,top,width,height`) in upright coordinates after EXIF orientation. Omit `--region` to measure the whole frame.

```sh
uv run --no-project .agents/skills/game-art-direction/scripts/palette.py reference.png \
	--region wall=30,40,120,80 --region door=210,55,60,160
```

- Export an 8-bit SDR image after tone mapping. Embedded ICC profiles convert to sRGB (untagged images are assumed sRGB), and only opaque pixels (`alpha == 255`) count.
- `palette` lists five quantized cluster representatives, not sampled pixels or physical light. `Y` (`p5`, `p50`, `p95`) reports linearized sRGB relative luminance on 0 to 1. `median_hsv_s` is median display saturation on 0 to 1. `channel_255_fraction` is the fraction of opaque pixels with any channel at 255. It flags a possible ceiling, not proof of renderer highlight clipping.
- Sample corresponding candidate surfaces and record both rectangles. Keep lit and shaded sides separate. Match median `Y` ordering and highlight spread before hue. Resolve camera or time-of-day differences before editing materials, then retest under a second light state.
- Inspect `--overlay sample-areas.png` (regions numbered in argument order) before trusting samples.
