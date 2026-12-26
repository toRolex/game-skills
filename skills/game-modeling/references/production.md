# Blender production

## Moving assemblies

Work in metres under a stable root. Separate cosmetic meshes from simplified collision and guides. Preserve existing rig controls, parent inverses, and authored origins. On a new assembly, name the pivot or socket and moving group before detailing.

- Define a hinge axis from two pin points, place the pivot there, and parent the moving group preserving world transform. Drive sliding parts along their rail, and give multi-link lids their actual path. Bake unsupported drivers and constraints into exported clips when the engine needs animation clips.
- Cut the opening, return edges, build visible lining, and delete fixed skin inside the moving panel. Check seam width at both extremes and inspect the far edge of the arc. Doors carry handles and glass. Frames and latch receivers stay fixed.
- For vehicles, separate steering, wheel roll, and suspension, and test combined extremes for wheel wells, door swing, hood clearance, and cabin sightlines. Separate lamp covers, recesses, dividers, and emission, comparing off, on, and combined signals at fixed exposure.
- For handheld props, author visible shells, moving silhouettes, and grip or socket transforms, checking finger clearance and clipping at gameplay FOV. Keep weapon assets cosmetic only, with no functional internals or fabrication details.

Run [sampled travel checks](delivery.md#reopen-in-blender) on the exported GLB and inspect grazing contacts and between-key states. Sweep real controls in the engine for engine-driven motion.

## Curved panels

Place ridges and check broad highlights on a continuous high-detail master before splitting parts. Trace sections across multiple stations for join continuity, tangent flow, and curvature under moving highlights while keeping intentional creases.

For dense smooth panels, run [surface.py](../scripts/surface.py) inside Blender in world metres (1 BU = 1 m). It reads base mesh vertices and ignores live modifiers. Run it on an evaluated **inspection copy** at target density and keep the procedural master intact. Isolate trim and neighbors. Protect soft feature lines in vertex group `keep` with weight above 0.5 (sharp edges, seams, and open boundaries are protected automatically).

```python
import bpy, sys
from pathlib import Path
sys.path.insert(0, str(Path(".agents/skills/game-modeling/scripts").resolve()))
import surface
panel = bpy.context.scene.objects["Shell"]; bpy.context.view_layer.update()
report = surface.check(panel, radius=0.08, limit=0.0004, tilt=0.6)
```

Calibrate `radius`, `limit` (metres), and `tilt` (95th-percentile normal ripple in degrees) on an accepted panel before repairing. Run a wider `radius` to expose long shallow waves. Check `measured`, `left_out`, `too_narrow`, and `too_coarse`, because sparse or excluded areas have no reliable verdict. On mixed-material meshes, pass the same prefix filter to both calls, for example `materials=("Paint",)`.

`surface.fair` mutates `obj.data` in place. Duplicate **both object and mesh** (`candidate = panel.copy(); candidate.data = panel.data.copy()`), link `candidate`, update the view layer, and pass only confirmed world-space defect points via `spots=[...]`. Isolate localized fixes first and check untouched lines afterward.

Render isolated copies with shifted stripe reflections from opposing angles. If repair hits displacement limits (`at_limit > 0`) or a protected line wanders, rebuild that section from guides. Verify stored normals, neighboring seams, and the runtime mesh, then rebake from the corrected master. Self-test with `blender -b --factory-startup --python-exit-code 1 -P .agents/skills/game-modeling/scripts/test_surface.py`.

## Runtime mesh

Spend geometry on silhouettes, bevels, working gaps, and parallax visible at the closest camera, baking shallower relief. Inspect grazing angles for collapsed bevels, pinched shading, overlapping faces, and holes. Check orientation with backface culling on and match split normals to engine triangulation.

Pack UVs to target texel density and check distortion, overlap, and mip padding. For tangent-space normal bakes, lock triangle diagonals and tangent basis through bake and import. Split UVs at hard seams, verify mirrored islands, and inspect bakes for cage hits. Match the engine's normal Y convention, color spaces, and channel packing. For glTF, keep base color in sRGB and keep normals, occlusion (R), roughness (G), and metallic (B) in linear space. Inspect roughness under broad and grazing reflections, placing wear by contact, grain by construction, and dirt in recesses.

For separate LODs, keep pivots, attach points, and moving gaps stable. Merge tiny fixed detail first, protect silhouettes at transition distances, use runtime materials, check transitions in both directions at speed, and test repeated instances against the frame budget.
