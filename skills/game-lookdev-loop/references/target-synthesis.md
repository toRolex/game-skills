# Reference calibration and two-input targets

## Choose a comparable source

Open user and project references first. Match real locations by landmark, viewing direction, eye height, time, and weather. Match fictional scenes by construction materials, climate, and lighting. Inspect the source page and image. Record URL or local path, author, usage terms, applicable cues, and mismatches. When copying, embedding, or uploading is restricted, use permitted local observations and cite the source.

Give each image one job. An elevated photo can document finishes while misrepresenting first-person perspective. A graded still gives relative color relationships only, and unknown exposure rules out reading absolute illuminance or linear albedo.

## Align the view

1. Pick shared ground contacts, silhouette corners, and distant landmarks. Compare normalized coordinates, subject occupancy, and horizon height.
2. Check projection, horizontal versus vertical FOV, and aspect crop. Fit roll, pitch, and heading to horizon and vanishing lines. Adjust position and eye height from near and far scale and occlusion, then refine FOV. For orthographic cameras, match scale and axes. Recapture both sides if the game camera moves.
3. Overlay or alternate views and report maximum anchor displacement in pixels or frame fraction. Distant agreement with near drift points to parallax, eye height, or geometry. When perspective, distortion, or layout is incompatible, compare regions for light direction, shadow softness, value order, and material response. Keep originals intact.

## Two-input layout-matched targets

Only when both inputs are permitted for editing and an image editor is available, pass both together. Lock aspect, camera, horizon, anchors, contours, and object counts and positions to input 1. Transfer only named lighting, shadow, and material properties from input 2 without adding lights, text, figures, or props.

Check the output against the baseline for dimensions, horizon, contours, occlusions, object counts, and requested properties. Equal dimensions alone do not prove alignment. Tighten the failed constraint on drift. If drift persists or an input, permission, or tool is missing, compare regions directly against the original reference and disclose the limitation.

Put only a verified layout-matched target in `--pair` field 4 (`TARGET`). Use field 5 (`REF`) for unaligned or differently sized sources. Record provenance and label synthetic targets. Base every claim about a fix on real before and after gameplay frames.
