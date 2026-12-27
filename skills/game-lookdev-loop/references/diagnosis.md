# Symptom tests and engine entry points

Reproduce on the affected rendering path with matched projection, display transform, and exposure. Trace backward through unlit, normal, depth, roughness, and lighting-only buffers (or substitute a neutral material and disable one contribution at a time) to the first divergent stage. Verify fixes through the full pipeline.

## Symptom isolation

For black frames confirm the loaded build and requests, canvas dimensions, overlay visibility, live context and advancing draws. Check a plain clear, unlit subject, camera and clipping, then restore passes in order. Inspect float targets for NaN or infinity before bloom or tone mapping. For intermittent occlusion compare visible subject ID pixels with and without the suspected layer at the same tick, excluding HUD. A zero baseline means the test cannot measure visibility.

| Symptom | Discriminating test | Repair and verify |
| --- | --- | --- |
| Floating feet, props, or razor edges | Inspect wireframe, depth, and contact planes. Rotate the key light to separate geometric gaps, shadow bias, and missing indirect occlusion. | Fix scale, pivot, pose, or collision. Add silhouette thickness or bevels. Tune bias and cascades, and check near and far self-shadowing. |
| Gray wash or lost focal point | Lock exposure. Isolate direct light, sky, bounce, probes, fog, and bloom. Late wash points to image formation. | Cut double bounce, stray fill, near fog, and bloom spill. Motivate the key. Add occluders, raking light, and warm and cool separation. Rotate the actor. |
| Crushed blacks or disconnected interiors | Compare pre-tonemap color, shadow mask, and exposure curve. Check whether moving actors receive background-consistent indirect light. | Fix probe or bake coverage, light units against scale, and double occlusion. Inspect both doorway sides and the crossing. |
| Plastic or pasted surfaces | Place a reference sphere under neutral light. Rotate light and inspect albedo, normals, metalness, roughness, and sRGB versus linear texture decode. | Fix tangent basis, normal sign, UVs, packed channels, inverted smoothness, and roughness clamps. Separate dielectric, bare metal, and clearcoat. Vary roughness along wear paths before pigment or micro-normals, and check distant specular aliasing. |
| Mirror streets or glowing wet crevices | Split diffuse and specular terms. Move reflected objects off-screen. Compare wetness masks with depressions and drainage. | Separate porous darkening, thin films, and puddles. Shape reflections with roughness, fine normals, view angle, and occlusion. Check off-screen probe fallback. |
| Blown or oddly colored practicals | Trace gray steps and saturated highlights through lighting, exposure, bloom, tone mapping, and output encoding for double transforms or early clipping. | Restore headroom before shoulder, black level, and white balance. Toggle glare, vignette, and grain separately. Recheck darks, HUD, and all lighting states. |
| Stable stills, broken motion | Pan at fixed speed. Compare adjacent frames and velocity. Isolate jitter, temporal reconstruction, dynamic resolution, and high-frequency normals at disocclusions and thin lines. | Check previous transforms, history resets, transparency, mipmaps, normal variance, and LOD transitions. Apply intended screen grain after temporal reconstruction, and verify at playback speed. |

Verify intentional stylization against the design. Stepped shading can be intended, while unstable band thresholds in motion are a defect. Compare taste variants from one camera. Pixel counts cannot pick the better look.

## Active renderer entry points

Confirm version, pipeline, and device capabilities, and trace the real order of lighting, transparency, temporal reconstruction, post, display transform, and UI.

| Renderer | Inspect first | Evidence rules |
| --- | --- | --- |
| Godot | Active `Camera3D` environment overrides, `WorldEnvironment`, lights, shared resources, and active Forward+, Mobile, or Compatibility path. | Capture the drawn game viewport. Check stretch and render scale. Use the visual profiler or frame timings. Logic-only headless runs cannot validate pixels. |
| Unreal Engine | Game camera, Post Process Volume priority and blend, scalability, exposure, dynamic resolution, and active GI, reflection, and upscaling paths. | Replay from the game camera. Use Buffer Visualization or material overrides and target-build GPU timings. Label offline cinematic renders separately. |
| Unity | Built-in, URP, or HDRP pipeline, camera stack, quality tier, Volume layers, renderer passes, and material variants. | Trace draw and post order in Frame Debugger. Capture and time the Player build. Separate editor overhead from device CPU and GPU times. |
| Three.js or web | WebGL or WebGPU path, drawing-buffer size, pixel ratio, texture color spaces, render-target precision, and duplicate composer or output encoding. | Wait for assets and presentation. Capture the canvas or page with HUD and zoom recorded. Separate browser intervals from GPU timings and flag software rendering. |
| Custom | Frame graph, attachment formats, pre-exposure, motion vectors, history invalidation, shader variants, and swap chain. | Dump intermediate buffers from one frame. Time passes separating CPU submission, GPU work, and presentation waits. |
| Blender control | Camera, world lighting, material units, sampling, denoising, and display transform. | Isolate mesh or material defects offline, then reimport and verify in the game. Offline render time cannot establish game FPS. |

## Over-budget triage

Find the bottleneck first. On a busy render thread, inspect draw submissions, material variants, and shadow casters. On a busy GPU, compare pass timings across full-screen bandwidth, overlapping lights, shadow updates, volumetrics, and reflections. Move static space to bakes or probes while keeping critical dynamic shadows. After scaling resolution or update rates, replay the route for leaks, trails, and popping. Judge the complete frame because CPU and GPU work overlap.
