#!/usr/bin/env python3
"""Headless Blender 3D architectural geometry, clearance, Z-fighting, and camera sightline auditor.

Usage:
    blender -b --python-exit-code 1 --python audit_arch_blender.py -- \
      --input scene.glb [--spec arch_spec.json] [--render-dir out_dir] [--json report.json]
    python3 audit_arch_blender.py --example-spec

Exit codes: 0 all checks pass, 1 one or more checks fail, 2 invalid arguments/input.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import sys
from typing import Any


EXAMPLE_SPEC: dict[str, Any] = {
    "require_applied_scale": True,
    "max_triangles": 150000,
    "ground_z_tolerance_m": 0.05,
    "z_fighting_tolerance_m": 0.004,
    "allow_z_fighting_pairs": 0,
    "walk_paths": [
        {
            "name": "main_corridor",
            "points": [[0.0, 0.5, 0.0], [0.0, 3.5, 0.0]],
            "capsule_radius_m": 0.32,
            "min_headroom_m": 2.05,
            "step_m": 0.5,
        }
    ],
    "cameras": [
        {
            "name": "entry_fp",
            "location": [0.0, 0.6, 1.65],
            "target": [0.0, 3.5, 1.50],
            "fov_deg": 70.0,
        }
    ],
}


def parse_args() -> argparse.Namespace:
    argv = sys.argv[1:]
    if "--" in argv:
        argv = argv[argv.index("--") + 1 :]
    parser = argparse.ArgumentParser(description="Headless Blender 3D architecture auditor.")
    parser.add_argument("--input", type=Path, help="Input .glb/.gltf/.blend file")
    parser.add_argument("--spec", type=Path, default=None, help="Optional arch_spec.json")
    parser.add_argument("--render-dir", type=Path, default=None, help="Render orthographic plan + camera audit PNGs")
    parser.add_argument("--samples", type=int, default=12, help="Cycles CPU samples for audit renders (default: 12)")
    parser.add_argument("--json", type=Path, default=None, help="Optional JSON report path")
    parser.add_argument("--example-spec", action="store_true", help="Print example arch_spec.json and exit 0")
    return parser.parse_args(argv)


def main() -> None:
    args = parse_args()
    if args.example_spec:
        print(json.dumps(EXAMPLE_SPEC, indent=2))
        return

    try:
        import bpy
        import bmesh
        from mathutils import Vector
        from mathutils.bvhtree import BVHTree
    except ImportError:
        print("error: run this script inside Blender: blender -b --python audit_arch_blender.py -- ...", file=sys.stderr)
        sys.exit(2)

    if not args.input or not args.input.is_file():
        print(f"error: input file not found: {args.input}", file=sys.stderr)
        sys.exit(2)

    spec: dict[str, Any] = {}
    if args.spec:
        if not args.spec.is_file():
            print(f"error: spec file not found: {args.spec}", file=sys.stderr)
            sys.exit(2)
        spec = json.loads(args.spec.read_text(encoding="utf-8"))

    # Load scene cleanly
    suffix = args.input.suffix.lower()
    if suffix == ".blend":
        bpy.ops.wm.open_mainfile(filepath=str(args.input.resolve()), use_scripts=False)
    elif suffix in (".glb", ".gltf"):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.gltf(filepath=str(args.input))
    else:
        print(f"error: unsupported input format '{suffix}' (expected .glb, .gltf, or .blend)", file=sys.stderr)
        sys.exit(2)

    depsgraph = bpy.context.evaluated_depsgraph_get()
    mesh_objs = [o for o in bpy.context.scene.objects if o.type == "MESH"]

    checks: list[dict[str, Any]] = []

    def add(name: str, ok: bool, detail: str) -> None:
        checks.append({"check": name, "status": "PASS" if ok else "FAIL", "detail": detail})

    if not mesh_objs:
        add("meshes_present", False, "scene contains zero mesh objects")
        sys.exit(1)

    # 1. Applied scale, triangle budget, world bounds, degenerate faces, Z-fighting
    require_scale = bool(spec.get("require_applied_scale", True))
    max_tris = spec.get("max_triangles")
    z_tol = float(spec.get("ground_z_tolerance_m", 0.05))
    zf_tol = float(spec.get("z_fighting_tolerance_m", 0.004))
    allow_zf = int(spec.get("allow_z_fighting_pairs", 0))

    unapplied = []
    total_tris = 0
    degenerate_faces = 0
    world_min = Vector((float("inf"), float("inf"), float("inf")))
    world_max = Vector((float("-inf"), float("-inf"), float("-inf")))

    all_verts: list[Vector] = []
    all_polys: list[tuple[int, int, int]] = []
    poly_meta: list[tuple[str, Vector, Vector, float]] = []  # (obj_name, center, normal, radius)

    for obj in mesh_objs:
        sx, sy, sz = obj.scale
        if any(abs(s - 1.0) > 1e-3 for s in (sx, sy, sz)):
            unapplied.append(f"{obj.name}({sx:.2f},{sy:.2f},{sz:.2f})")

        eval_obj = obj.evaluated_get(depsgraph)
        me = eval_obj.to_mesh()
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.transform(bm, matrix=obj.matrix_world, verts=bm.verts)
        bmesh.ops.triangulate(bm, faces=bm.faces)
        bm.normal_update()
        bm.verts.ensure_lookup_table()
        bm.faces.ensure_lookup_table()

        base_idx = len(all_verts)
        for v in bm.verts:
            co = v.co.copy()
            all_verts.append(co)
            world_min.x = min(world_min.x, co.x)
            world_min.y = min(world_min.y, co.y)
            world_min.z = min(world_min.z, co.z)
            world_max.x = max(world_max.x, co.x)
            world_max.y = max(world_max.y, co.y)
            world_max.z = max(world_max.z, co.z)

        for f in bm.faces:
            area = f.calc_area()
            if area < 1e-6:
                degenerate_faces += 1
                continue
            total_tris += 1
            tri = (base_idx + f.verts[0].index, base_idx + f.verts[1].index, base_idx + f.verts[2].index)
            all_polys.append(tri)
            c = f.calc_center_median()
            n = f.normal.normalized() if f.normal.length > 1e-8 else Vector((0, 0, 1))
            r = max((v.co - c).length for v in f.verts)
            poly_meta.append((obj.name, c, n, r))

        bm.free()
        eval_obj.to_mesh_clear()

    if require_scale:
        add(
            "applied_scale",
            len(unapplied) == 0,
            "all mesh scales are 1.0" if not unapplied else f"unapplied scales: {', '.join(unapplied[:8])}",
        )
    if max_tris is not None:
        add("triangle_budget", total_tris <= int(max_tris), f"{total_tris} tris (max {max_tris})")
    add("degenerate_faces", degenerate_faces == 0, f"{degenerate_faces} degenerate faces")
    add(
        "ground_z_alignment",
        abs(world_min.z) <= z_tol,
        f"world min Z = {world_min.z:.4f} m (tolerance ±{z_tol:.3f} m)",
    )

    bvh = BVHTree.FromPolygons(all_verts, all_polys)

    # Detect near-coplanar Z-fighting across distinct objects
    zfight_pairs: set[tuple[str, str]] = set()
    # Cap check to reasonable face count for fast execution
    stride = max(1, len(poly_meta) // 4000)
    for idx in range(0, len(poly_meta), stride):
        oname, c, n, _ = poly_meta[idx]
        hits = bvh.find_nearest_range(c, zf_tol)
        for loc, hnorm, hidx, dist in hits:
            if hidx == idx:
                continue
            hname, hc, hn, _ = poly_meta[hidx]
            if hname == oname:
                continue
            if n.dot(hn) > 0.995:
                perp = abs((c - hc).dot(n))
                if perp < zf_tol:
                    pair = (min(oname, hname), max(oname, hname))
                    zfight_pairs.add(pair)

    add(
        "z_fighting",
        len(zfight_pairs) <= allow_zf,
        "zero near-coplanar cross-object overlaps"
        if not zfight_pairs
        else f"{len(zfight_pairs)} Z-fighting object pair(s): {', '.join(f'{a}<->{b}' for a, b in sorted(zfight_pairs)[:6])}",
    )

    # 2. Walk path capsule & headroom checks
    for wp in spec.get("walk_paths", []):
        wname = wp["name"]
        pts = [Vector(p) for p in wp["points"]]
        rad = float(wp.get("capsule_radius_m", 0.32))
        min_head = float(wp.get("min_headroom_m", 2.05))
        step = float(wp.get("step_m", 0.5))
        if not math.isfinite(step) or step <= 0:
            raise ValueError("step_m must be positive")

        if len(pts) < 2 or rad <= 0 or min_head <= 0:
            add(f"walk_path:{wname}", False, "need two points, positive radius and height")
            continue
        unsupported = 0
        min_wall_dist = float("inf")
        min_ceil_dist = float("inf")
        for i in range(len(pts) - 1):
            a, b = pts[i], pts[i + 1]
            seg_len = (b - a).length
            n_steps = max(1, int(math.ceil(seg_len / step)))
            for s in range(n_steps + 1):
                p = a.lerp(b, s / n_steps)
                # Waypoints refer to the sole, not the centre of the player capsule.
                above = z_tol + 0.01
                floor, normal, _, _ = bvh.ray_cast(p + Vector((0, 0, above)),
                                                   Vector((0, 0, -1)), 2 * above)
                if floor is None or abs(floor.z - p.z) > z_tol + 1e-5 or normal.z < 0.5:
                    unsupported += 1
                # Upward ray for headroom
                hit_loc, _, _, hit_dist = bvh.ray_cast(p + Vector((0, 0, 0.10)), Vector((0, 0, 1)), 20.0)
                if hit_loc is not None:
                    min_ceil_dist = min(min_ceil_dist, hit_dist + 0.10)
                # Horizontal nearest distance at waist and chest heights
                for z_off in (0.90, 1.45):
                    probe = p + Vector((0, 0, z_off))
                    nloc, _, _, ndist = bvh.find_nearest(probe, rad * 3.0)
                    if nloc is not None and abs(nloc.z - probe.z) < 0.45:
                        horiz = math.hypot(nloc.x - probe.x, nloc.y - probe.y)
                        min_wall_dist = min(min_wall_dist, horiz)

        add(f"walk_path:{wname}:ground_support", unsupported == 0,
            f"{unsupported} samples lack a walkable surface within {z_tol:.3f} m")
        ceil_ok = min_ceil_dist >= min_head
        wall_ok = min_wall_dist >= rad
        add(
            f"walk_path:{wname}:headroom",
            ceil_ok,
            "open sky" if math.isinf(min_ceil_dist) else f"min ceiling {min_ceil_dist:.2f} m (req >= {min_head:.2f} m)",
        )
        add(
            f"walk_path:{wname}:capsule_clearance",
            wall_ok,
            "clear" if math.isinf(min_wall_dist) else f"min horizontal clearance {min_wall_dist:.2f} m (req >= {rad:.2f} m)",
        )

    # 3. Camera sightline checks
    cameras = spec.get("cameras", [])
    for cam in cameras:
        cname = cam["name"]
        loc = Vector(cam["location"])
        tgt = Vector(cam["target"])
        vec = tgt - loc
        dist = vec.length
        if dist < 1e-4:
            add(f"camera:{cname}:sightline", False, "camera location equals target")
            continue
        direction = vec.normalized()
        hit_loc, _, _, hit_dist = bvh.ray_cast(loc + direction * 0.05, direction, max(0.01, dist - 0.15))
        add(
            f"camera:{cname}:sightline",
            hit_loc is None,
            f"unobstructed ({dist:.2f} m)" if hit_loc is None else f"blocked at {hit_dist + 0.05:.2f} m / {dist:.2f} m",
        )

    # 4. Optional headless Cycles CPU audit renders
    rendered_files: list[str] = []
    if args.render_dir is not None:
        names = [camera["name"] for camera in cameras]
        if len(set(names)) != len(names) or any(not name or name == "plan_top" or Path(name).name != name for name in names):
            raise ValueError("camera names must be distinct filenames other than plan_top")
        args.render_dir = args.render_dir.resolve()
        args.render_dir.mkdir(parents=True, exist_ok=True)
        scene = bpy.context.scene
        scene.render.engine = "CYCLES"
        scene.cycles.device = "CPU"
        scene.cycles.samples = max(4, args.samples)
        scene.render.resolution_percentage = 100
        scene.render.resolution_x = 640
        scene.render.resolution_y = 360
        scene.render.image_settings.file_format = "PNG"

        # Ensure ambient world lighting so unlit greybox scenes are readable
        if scene.world is None:
            scene.world = bpy.data.worlds.new("AuditWorld")
        scene.world.use_nodes = True
        bg = scene.world.node_tree.nodes.get("Background")
        if bg:
            bg.inputs[0].default_value = (0.65, 0.68, 0.72, 1.0)
            bg.inputs[1].default_value = 0.8

        # Add neutral sun if scene has no lights
        if not any(o.type == "LIGHT" for o in scene.objects):
            ldata = bpy.data.lights.new("AuditSun", type="SUN")
            ldata.energy = 2.0
            lobj = bpy.data.objects.new("AuditSun", ldata)
            lobj.rotation_euler = (math.radians(50), math.radians(15), math.radians(35))
            scene.collection.objects.link(lobj)

        # Render orthographic top-down plan
        cam_data = bpy.data.cameras.new("AuditCam")
        cam_obj = bpy.data.objects.new("AuditCam", cam_data)
        scene.collection.objects.link(cam_obj)
        scene.camera = cam_obj

        center = (world_min + world_max) * 0.5
        span = max(world_max.x - world_min.x, world_max.y - world_min.y, 2.0) * 1.25
        cam_data.type = "ORTHO"
        cam_data.ortho_scale = max(span, (world_max.y-world_min.y) * (640/360) * 1.25)
        cam_obj.location = (center.x, center.y, world_max.z + 5.0)
        cam_obj.rotation_euler = (0.0, 0.0, 0.0)
        plan_png = args.render_dir / "plan_top.png"
        scene.render.filepath = str(plan_png)
        bpy.ops.render.render(write_still=True)
        rendered_files.append(str(plan_png))

        # Render each declared camera viewpoint
        cam_data.type = "PERSP"
        for cam in cameras:
            cname = cam["name"]
            loc = Vector(cam["location"])
            tgt = Vector(cam["target"])
            cam_data.lens_unit = "FOV"
            cam_data.angle = math.radians(float(cam.get("fov_deg", 70.0)))
            cam_obj.location = loc
            direction = tgt - loc
            cam_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
            out_png = args.render_dir / f"{cname}.png"
            scene.render.filepath = str(out_png)
            bpy.ops.render.render(write_still=True)
            rendered_files.append(str(out_png))

    passed = all(c["status"] == "PASS" for c in checks)
    for c in checks:
        print(f"[{c['status']}] {c['check']}: {c['detail']}")
    for rf in rendered_files:
        print(f"[INFO] rendered: {rf}")

    report = {
        "input": str(args.input),
        "passed": passed,
        "stats": {
            "mesh_objects": len(mesh_objs),
            "triangles": total_tris,
            "world_min": [round(world_min.x, 4), round(world_min.y, 4), round(world_min.z, 4)],
            "world_max": [round(world_max.x, 4), round(world_max.y, 4), round(world_max.z, 4)],
        },
        "checks": checks,
        "renders": rendered_files,
    }
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(report, indent=2), encoding="utf-8")

    sys.exit(0 if passed else 1)


if __name__ == "__main__":
    main()
