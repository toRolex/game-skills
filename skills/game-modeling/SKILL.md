---
name: game-modeling
description: >-
  Index thumbnails, search reusable assets by license, or build and verify
  hard-surface game assets in Blender (vehicles, furniture, appliances, handheld
  props, articulated assemblies). Use for multi-view matching, surface repair,
  UVs, materials, LODs, moving parts, GLB export, headless GLB validation, or
  engine import checks.
---

# Game modeling

For a hand, wrist or other human part, even in a prop close-up, use [character source and grip checks](../game-character/SKILL.md#body-and-hand-shots) before modeling. Keep the rigid prop on its agreed attachment.

Run only the requested stages. Leave source files untouched during GLB checks, reference critiques, or advice-only questions, and do not refresh indexes or render previews for advice. For repairs, keep a recoverable master, test changed parts with neighbors, and update catalog previews only after acceptance.

Character anatomy, deforming clothing, and skinning belong to `game-character`. Room layout and circulation belong to `game-architecture` when available.

Before modeling from scratch, [select and catalog candidates](references/asset-selection.md). Search with `asset_index.py find`, or run an authorized `asset_index.py refresh` passing every asset root together.

For shared props, own local scale, moving parts, socket coordinates, and contact surfaces. Coordinate placement and clearance with the layout owner and pass the exact socket to the animator. Fix a wrong hinge in the model, and fix a missed grip on a correct hinge in the rig.

## Match the brief

Align with project conventions, target camera, closest view distance, interaction states, engine axes, device, and budget. Derive triangle, material, texture, and LOD limits from concurrent visible instances. Print the editable contract from [check_glb.py](scripts/check_glb.py):

```bash
S=.agents/skills/game-modeling/scripts
uv run --no-project python "$S/check_glb.py" --example-spec
```

Save agreed limits, named parts, pivot coordinates, and size tolerances in `spec.json`. For new shapes or matching jobs, [register independent views](references/four-view-turnaround.md) and separate measured dimensions from estimates. Keep an unpainted blockout until independent views agree, because one projection leaves depth unresolved.

## Build and repair

Work in a versioned `.blend` or reproducible script and inspect the saved source. Pass `--python-exit-code 2` in background Blender so script errors do not exit 0, for example `blender -b source.blend --python-exit-code 2 -P build.py`.

- **[Moving assemblies](references/production.md#moving-assemblies).** Build around travel axes and verify rest plus extreme poses with attachments before cutting seams or adding hardware.
- **[Curved panels](references/production.md#curved-panels).** Measure and fair curvature on a mesh copy, then inspect shifted reflections, silhouettes, and sections.
- **[Runtime mesh](references/production.md#runtime-mesh).** Finalize triangulation, normals, UVs, bakes, and LOD transitions only after shapes and clearances agree.

## Reopen and prove the delivery

For multiple angles generate an [asset sheet](../game-lookdev-loop/references/review-sheets.md) from the exported GLB or matched runtime renders. Keep moving contact checks separate.

Run [file, Blender, and engine checks](references/delivery.md) on the delivered GLB bytes, or use the native importer for other formats. Inspect full frames, close details, and every requested motion in the target engine. Fix failures at the source, re-export, and rerun affected checks with the original reference, camera, and limits fixed.

Hand off the assets, measured results, and paths to matched views, reports, and engine captures. List inferred details, residual differences, and untested stages. Keep file validation, Blender round trip, and engine verification separate.
