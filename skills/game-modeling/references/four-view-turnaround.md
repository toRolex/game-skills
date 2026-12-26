# Register independent views

Choose references that lock design, variant, and moving-part state. Keep original references separate from generated or inferred views. Never use a render of your own model to fill in the target, or you hide the error being measured.

- **Hard surfaces.** Start with a true side profile for length, then add front, rear, and plan views for width, placement, and taper. Use oblique photos for depth and reflections, plus the opposite side when ports, seams, controls, or markings differ. Condition missing views on one accepted anchor when appropriate, and resolve contradictions against originals.
- **Vehicles and boats.** Mark wheel centers, track, wheelbase, overhangs, and ground plane before tracing glass, shoulder, and roof. For boats, mark centerline, waterline, beam, and multiple hull sections. Compare transverse sections and corner volumes even when the side silhouette matches.
- **Props.** Mark footprint, hand or body contacts, pivot line, connector openings, and edge radii. First-person props also need the actual grip pose and lens. Drawers and lids need the extended silhouette and exposed interior surfaces.
- **Legacy character reference.** If only a four-view sheet is requested, anchor a biped on front in the target A or T pose, derive back and left from front, then right from left. Anchor a creature on a side bind pose and derive the other three from it. Use an even, shadow-free backdrop, align crown, eyes, extremities, and ground, and keep asymmetric markings on the right physical side.

Register each orthographic view to one datum and scale from a known in-plane span using `ortho_span_m = (known_metres / pixel_distance) * canvas_width_px`. Check unused landmarks for perspective distortion. Fit camera transform, focal length, sensor, crop, and resolution in Blender for perspective photos, and keep that camera fixed across passes.

## Compare silhouettes

Prepare a white-foreground grayscale mask or transparent image from the independent reference, removing ground shadows and keeping internal openings. Render an opaque clay pass with matching pose, scale, center, transparency, and size via the [round-trip renderer](delivery.md#reopen-in-blender) or the fitted camera.

```bash
S=.agents/skills/game-modeling/scripts
uv run --no-project "$S/compare_silhouette.py" target.png clay/front.png --overlay error.png
```

See `compare_silhouette.py --help` for `--min-iou`, `--max-p95`, overlay colors, and input checks. Always inspect `worst_xy` in both directions because high total IoU hides local detail errors.

Fix registration errors before editing geometry. Log each remaining discrepancy by part, view, direction, and magnitude. Cross-check a second view or measured section before shifting an assembly, reshaping a profile, or fixing a local detail. Re-export and recheck adjacent views at the same framing.
