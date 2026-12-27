# Select an asset before modeling it

If procedural anatomy fails at the closest required view, compare a licensed skinned base on that same pose, joint stress and frame cost. Retain the better verified approach.

For authorized external jobs record the input fingerprint, settings and pending submission before sending. Save the returned job ID and output hash. After interruption reconcile unknown submissions before retrying, resume accepted jobs at download and quarantine stale results. Check mesh, rig and retargeted motion in order before funding dependent work.

Check the project browser or manifest first. Inspect candidates at the closest gameplay distance, including the back side and moving states. Search aliases, material variants, and modular kits before adding a near-duplicate, preferring a variant of a compatible master.

| Situation | First choice | Reject if |
| --- | --- | --- |
| Repeating background | Instance or vary an approved family | Distinctive silhouettes, stains, or signs repeat nearby |
| Close interactive prop | Adapt a documented licensed model in Blender (silhouette, bevels, contact, pivots) | Construction, view coverage, or redistribution rights are missing |
| Distinctive object | Build a master from measured landmarks | Outline works only in one shot or moving parts collide |
| Hands, bodies, complex motion | Use an authorized base or clip and test real joint and grip contact | Retargeting breaks contact or rights disallow shipping |

## Local thumbnail catalog

Separate modeling references from shipping images. For references check full silhouettes and contacts. For sprites inspect actual alpha over light and dark backgrounds at game size. Tile textures 2×2 under rotating side light and verify color, normals and relief agree before making variants.

Use the project's catalog if it covers these needs. Otherwise run [asset_index.py](../scripts/asset_index.py) from the project root. For read-only requests, search the existing index or inspect files directly.

```sh
S=.agents/skills/game-modeling/scripts
uv run --no-project "$S/asset_index.py" refresh assets
uv run --no-project "$S/asset_index.py" find 空调 --allow runtime
uv run --no-project "$S/asset_index.py" find condenser --allow modify --allow runtime
```

- Pass every asset root in one `refresh` call (for example `refresh models textures`). `refresh` replaces `.asset-index/catalog.md` and `.asset-index/index.json`, dropping omitted roots. Exit 1 prints skipped failures on stderr while writing valid rows. Fix failures before treating the catalog as complete.
- Indexing supports PNG, JPEG, and WebP (Pillow) plus self-contained GLBs via [inspect_model.py](../scripts/inspect_model.py) and Blender on `PATH`. Pack buffers and textures for catalog previews, while keeping an unpacked GLB for geometry audits. For other formats, use the native browser or export a preview. Compare against the approved engine capture before accepting a model.
- New assets appear in `find` only after `refresh`. Repeat `--allow` for every required permission. Unfiltered `find` returns unknown-rights candidates.

## Metadata and rights

Store optional sidecar metadata at `<asset>.asset.json` (for example `assets/ac.glb.asset.json`). `asset_index.py` rejects unknown keys. Allowed fields:

- Text: `name`, `source`, `scale`, `cost`, `engine_capture`, `origin`, `license`, `attribution`.
- String lists: `aliases`, `tags`, `variants`, `anchors`.
- Permissions: `"rights": {"modify": true, "runtime": true, "source": false}` (`true`, `false`, or `null`).

Record name, master, variants, anchors, scale, measured cost, and engine capture on acceptance.

Omitted or `null` permissions mean unknown rights. Grant only documented rights. Modification (`modify`), game distribution (`runtime`), and source redistribution (`source`) are separate. Every grant requires `origin` and `license`. Because the script validates only non-empty declarations and does not check license files or terms, verify actual terms, attribution, and evidence for the chosen version before shipping. Keep unknown rights out of releases. No service purchase or private upload is implied.
