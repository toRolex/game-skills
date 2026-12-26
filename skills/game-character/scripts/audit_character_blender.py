#!/usr/bin/env python3
"""Headless Blender character rig, skin-weight, contact, and frame-by-frame animation auditor.

Usage:
    blender -b --python-exit-code 1 --python audit_character_blender.py -- \
      --input char.blend [--spec char_spec.json] [--render-dir out_dir] [--json report.json]
    python3 audit_character_blender.py --example-spec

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
    "target_height_m": 1.75,
    "height_tolerance_m": 0.08,
    "ground_z_tolerance_m": 0.02,
    "max_triangles": 25000,
    "max_materials": 4,
    "require_armature": True,
    "required_bones": ["Hips", "Spine", "Head", "UpperArm.L", "UpperArm.R", "UpperLeg.L", "UpperLeg.R", "Foot.L", "Foot.R"],
    "symmetry_tolerance_m": 0.008,
    "max_influences_per_vertex": 4,
    "weight_sum_tolerance": 0.05,
    "cross_side_margin_m": 0.06,
    "cross_side_weight_threshold": 0.25,
    "head_bone": "Head",
    "head_exclusion_groups": [],
    "action": None,
    "sample_frames": [1, 6, 12, 18, 24],
    "ground_penetration_tolerance_m": 0.015,
    "stance_windows": [
        {"bone": "Foot.L", "frame_start": 1, "frame_end": 12, "max_slip_m": 0.02, "max_hover_m": 0.03}
    ],
    "prop_contacts": [],
}


def parse_args() -> argparse.Namespace:
    argv = sys.argv[1:]
    if "--" in argv:
        argv = argv[argv.index("--") + 1 :]
    parser = argparse.ArgumentParser(description="Headless Blender character rig, weight, and contact auditor.")
    parser.add_argument("--input", type=Path, help="Input .blend/.glb/.gltf file")
    parser.add_argument("--spec", type=Path, default=None, help="Optional char_spec.json")
    parser.add_argument("--render-dir", type=Path, default=None, help="Render four bind views and each sampled frame without motion blur")
    parser.add_argument("--samples", type=int, default=12, help="Cycles CPU samples for audit renders (default: 12)")
    parser.add_argument("--json", type=Path, default=None, help="Optional JSON report path")
    parser.add_argument("--example-spec", action="store_true", help="Print example char_spec.json and exit 0")
    return parser.parse_args(argv)


def mirror_name(name: str) -> str | None:
    for a, b in ((".L", ".R"), ("_L", "_R"), (".l", ".r"), ("_l", "_r")):
        if name.endswith(a):
            return name[: -len(a)] + b
    return None


def is_left_bone(name: str) -> bool:
    return name.endswith((".L", "_L", ".l", "_l"))


def is_right_bone(name: str) -> bool:
    return name.endswith((".R", "_R", ".r", "_r"))


def bone_distance(point, bone) -> float:
    offset = point - bone.head_local
    axis = bone.tail_local - bone.head_local
    t = offset.dot(axis) / max(axis.length_squared, 1e-12)
    return (offset - axis * min(1.0, max(0.0, t))).length


def main() -> None:
    args = parse_args()
    if args.example_spec:
        print(json.dumps(EXAMPLE_SPEC, indent=2))
        return

    try:
        import bpy
        import bmesh
        from mathutils import Vector
    except ImportError:
        print("error: run this script inside Blender: blender -b --python audit_character_blender.py -- ...", file=sys.stderr)
        sys.exit(2)

    if not args.input or not args.input.is_file():
        print(f"error: input file not found: {args.input}", file=sys.stderr)
        sys.exit(2)

    def check_fields(item, allowed, label):
        if not isinstance(item, dict):
            print(f"error: {label} must be a JSON object", file=sys.stderr)
            sys.exit(2)
        unknown = item.keys() - allowed
        if unknown:
            print(f"error: unknown {label} fields {sorted(unknown)}. Use {sorted(allowed)}", file=sys.stderr)
            sys.exit(2)

    spec: dict[str, Any] = {}
    if args.spec:
        if not args.spec.is_file():
            print(f"error: spec file not found: {args.spec}", file=sys.stderr)
            sys.exit(2)
        spec = json.loads(args.spec.read_text(encoding="utf-8"))
        check_fields(spec, EXAMPLE_SPEC.keys(), "spec")
        for window in spec.get("stance_windows", []):
            check_fields(window, EXAMPLE_SPEC["stance_windows"][0].keys() | {"sole_group"}, "stance window")
        for contact in spec.get("prop_contacts", []):
            check_fields(contact, {"bone", "frame", "target_pos", "max_dist_m"}, "prop contact")

    suffix = args.input.suffix.lower()
    if suffix == ".blend":
        bpy.ops.wm.open_mainfile(filepath=str(args.input), use_scripts=False)
    elif suffix in (".glb", ".gltf"):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.gltf(filepath=str(args.input))
    else:
        print(f"error: unsupported input format '{suffix}'", file=sys.stderr)
        sys.exit(2)

    checks: list[dict[str, Any]] = []

    def add(name: str, ok: bool, detail: str) -> None:
        checks.append({"check": name, "status": "PASS" if ok else "FAIL", "detail": detail})

    scene = bpy.context.scene
    mesh_objs = [o for o in scene.objects if o.type == "MESH"]
    arm_objs = [o for o in scene.objects if o.type == "ARMATURE"]
    if len(arm_objs) > 1:
        print("error: isolate one armature and its meshes per audit", file=sys.stderr)
        sys.exit(2)

    if not mesh_objs:
        add("meshes_present", False, "scene contains zero mesh objects")
        sys.exit(1)

    # 1. Mesh budgets, scale, height, ground alignment (at rest / bind frame)
    arm_obj = arm_objs[0] if arm_objs else None
    orig_pose_pos = None
    if arm_obj is not None:
        orig_pose_pos = arm_obj.data.pose_position
        arm_obj.data.pose_position = "REST"
        bpy.context.view_layer.update()

    depsgraph = bpy.context.evaluated_depsgraph_get()
    total_tris = 0
    materials: set[str] = set()
    world_min = Vector((float("inf"), float("inf"), float("inf")))
    world_max = Vector((float("-inf"), float("-inf"), float("-inf")))
    unapplied_scales: list[str] = []

    for obj in mesh_objs + arm_objs:
        if any(abs(s - 1.0) > 1e-3 for s in obj.scale):
            unapplied_scales.append(f"{obj.name}({obj.scale.x:.2f},{obj.scale.y:.2f},{obj.scale.z:.2f})")

    for obj in mesh_objs:
        for slot in obj.material_slots:
            if slot.material:
                materials.add(slot.material.name)
        eval_obj = obj.evaluated_get(depsgraph)
        me = eval_obj.to_mesh()
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.transform(bm, matrix=obj.matrix_world, verts=bm.verts)
        bmesh.ops.triangulate(bm, faces=bm.faces)
        total_tris += len(bm.faces)
        for v in bm.verts:
            world_min.x = min(world_min.x, v.co.x)
            world_min.y = min(world_min.y, v.co.y)
            world_min.z = min(world_min.z, v.co.z)
            world_max.x = max(world_max.x, v.co.x)
            world_max.y = max(world_max.y, v.co.y)
            world_max.z = max(world_max.z, v.co.z)
        bm.free()
        eval_obj.to_mesh_clear()

    height_m = world_max.z - world_min.z
    add(
        "applied_scale",
        len(unapplied_scales) == 0,
        "all scales are 1.0" if not unapplied_scales else f"unapplied scales: {', '.join(unapplied_scales[:6])}",
    )
    if "max_triangles" in spec and spec["max_triangles"] is not None:
        add("triangle_budget", total_tris <= int(spec["max_triangles"]), f"{total_tris} tris (max {spec['max_triangles']})")
    if "max_materials" in spec and spec["max_materials"] is not None:
        add("material_budget", len(materials) <= int(spec["max_materials"]), f"{len(materials)} materials (max {spec['max_materials']})")
    if "target_height_m" in spec and spec["target_height_m"] is not None:
        th = float(spec["target_height_m"])
        htol = float(spec.get("height_tolerance_m", 0.08))
        add("standing_height", abs(height_m - th) <= htol, f"{height_m:.3f} m (target {th:.3f} ± {htol:.3f} m)")
    gtol = float(spec.get("ground_z_tolerance_m", 0.02))
    add("ground_z_alignment", abs(world_min.z) <= gtol, f"rest min Z = {world_min.z:.4f} m (tol ±{gtol:.3f} m)")

    # 2. Armature & bone checks
    req_arm = bool(spec.get("require_armature", True))
    if req_arm:
        add("armature_present", arm_obj is not None, f"found {len(arm_objs)} armature(s)" if arm_obj else "no armature found")

    deform_bones: set[str] = set()
    if arm_obj is not None:
        bones = arm_obj.data.bones
        bone_names = set(bones.keys())
        deform_bones = {b.name for b in bones if b.use_deform}

        req_bones = spec.get("required_bones", [])
        if req_bones:
            missing = [b for b in req_bones if b not in bone_names]
            add(
                "required_bones",
                len(missing) == 0,
                f"all {len(req_bones)} required bones present" if not missing else f"missing bones: {', '.join(missing)}",
            )

        zero_len = [b.name for b in bones if b.length < 1e-3]
        add("bone_lengths", len(zero_len) == 0, "all bones non-zero length" if not zero_len else f"zero-length: {', '.join(zero_len[:6])}")

        sym_tol = float(spec.get("symmetry_tolerance_m", 0.008))
        asym_pairs = []
        for b in bones:
            mname = mirror_name(b.name)
            if mname and mname in bones:
                mb = bones[mname]
                h_err = (Vector((-b.head_local.x, b.head_local.y, b.head_local.z)) - mb.head_local).length
                t_err = (Vector((-b.tail_local.x, b.tail_local.y, b.tail_local.z)) - mb.tail_local).length
                if max(h_err, t_err) > sym_tol:
                    asym_pairs.append(f"{b.name}<->{mname}({max(h_err, t_err):.4f}m)")
        add(
            "bone_symmetry",
            len(asym_pairs) == 0,
            "all L/R pairs symmetric" if not asym_pairs else f"asymmetric: {', '.join(asym_pairs[:6])}",
        )

    # 3. Skin weight checks
    max_inf = int(spec.get("max_influences_per_vertex", 4))
    wsum_tol = float(spec.get("weight_sum_tolerance", 0.05))
    cross_margin = float(spec.get("cross_side_margin_m", 0.06))
    cross_thresh = float(spec.get("cross_side_weight_threshold", 0.25))

    if arm_obj is not None:
        skinned_meshes = [
            o for o in mesh_objs
            if any(m.type == "ARMATURE" and m.object == arm_obj for m in o.modifiers) or o.parent == arm_obj
        ]
        add("skinned_meshes_present", len(skinned_meshes) > 0, f"{len(skinned_meshes)} skinned mesh(es)")

        unweighted = 0
        over_inf = 0
        unnorm = 0
        cross_bleed = 0
        head_bleed = 0
        total_verts = 0
        head_name = spec.get("head_bone") or next(
            (b.name for b in bones if b.use_deform and b.name.casefold().split(":")[-1] == "head"), None
        )
        head = bones.get(head_name) if head_name in deform_bones else None
        excluded = set(spec.get("head_exclusion_groups", []))
        missing = excluded.copy()
        limb_names = ("shoulder", "clavicle", "arm", "wing", "hip", "leg", "thigh", "foot")
        limbs = [b for b in bones if b.use_deform and any(s in b.name.casefold().split(":")[-1] for s in limb_names)]

        for obj in skinned_meshes:
            vg_names = {vg.index: vg.name for vg in obj.vertex_groups}
            to_rig = arm_obj.matrix_world.inverted_safe() @ obj.matrix_world
            for v in obj.data.vertices:
                total_verts += 1
                co = to_rig @ v.co
                groups = {vg_names[g.group]: g.weight for g in v.groups if g.group in vg_names and g.weight > 1e-4}
                missing.difference_update(groups)
                active = [(name, w) for name, w in groups.items() if name in deform_bones]
                if not active:
                    unweighted += 1
                    continue
                if len(active) > max_inf:
                    over_inf += 1
                wsum = sum(w for _, w in active)
                if abs(wsum - 1.0) > wsum_tol:
                    unnorm += 1
                if head and head.name in groups:
                    if excluded:
                        head_bleed += bool(excluded.intersection(groups))
                    else:
                        # The rest skeleton is a proxy. Authored masks take precedence for unusual proportions.
                        distance = bone_distance(co, head)
                        if distance > max(2 * head.length, 0.35 * height_m) or any(
                            bone_distance(co, b) + 0.1 * head.length < distance for b in limbs
                        ):
                            head_bleed += 1
                for bname, w in active:
                    if co.x > cross_margin and is_right_bone(bname) and w > cross_thresh:
                        cross_bleed += 1
                        break
                    if co.x < -cross_margin and is_left_bone(bname) and w > cross_thresh:
                        cross_bleed += 1
                        break

        add("weights:zero_unweighted", unweighted == 0, f"{unweighted}/{total_verts} unweighted vertices")
        add("weights:max_influences", over_inf == 0, f"{over_inf}/{total_verts} vertices exceed {max_inf} influences")
        add("weights:normalized", unnorm == 0, f"{unnorm}/{total_verts} vertices with weight sum outside 1.0±{wsum_tol}")
        add("weights:no_cross_side_bleed", cross_bleed == 0, f"{cross_bleed}/{total_verts} cross-side bleed vertices")
        if head:
            method = "exclusion groups" if excluded else "rest-bone proximity estimate"
            add("weights:head_bleed", head_bleed == 0, f"{head_bleed}/{total_verts} forbidden {head.name} influences ({method})")
            if missing:
                add("weights:head_groups", False, f"empty or missing exclusion groups: {sorted(missing)}")
        elif head_name or excluded:
            add("weights:head_bone", False, f"no deform head bone found (requested {head_name!r})")

    # Restore pose position for animation checks
    if arm_obj is not None and orig_pose_pos is not None:
        arm_obj.data.pose_position = "POSE"
        bpy.context.view_layer.update()

    # 4. Animation, ground penetration, foot-slip, and prop contact checks
    action_name = spec.get("action")
    sample_frames = spec.get("sample_frames")
    animation = arm_obj.animation_data if arm_obj else None
    act = bpy.data.actions.get(action_name) if action_name else (animation.action if animation else None)
    if arm_obj and action_name and act:
        animation = arm_obj.animation_data_create()
        animation.action = act
    has_anim = bool(animation and act and not getattr(act, "is_empty", False) and getattr(animation, "action_slot", True))
    if act or action_name or sample_frames or spec.get("stance_windows") or spec.get("prop_contacts"):
        add("animation:action_found", has_anim, f"loaded action '{act.name}'" if has_anim else
            f"no usable armature action ({action_name or 'active'}) for requested animation checks")
    if not sample_frames and has_anim:
        f0, f1 = act.frame_range
        f0_i, f1_i = int(round(f0)), int(round(f1))
        if f1_i > f0_i:
            sample_frames = sorted({int(round(f0_i + (f1_i - f0_i) * i / 5)) for i in range(6)})
        else:
            sample_frames = [f0_i]
    sample_frames = [int(f) for f in (sample_frames or [])]

    if has_anim and sample_frames:
        def min_z(objects, group_names=None):
            dg = bpy.context.evaluated_depsgraph_get()
            lowest = float("inf")
            for obj in objects:
                ev = obj.evaluated_get(dg)
                mw = ev.matrix_world
                if group_names is not None:
                    ids = {g.index for g in ev.vertex_groups if g.name in group_names}
                    if not ids:
                        continue
                for v in ev.data.vertices:
                    if group_names is None or sum(g.weight for g in v.groups if g.group in ids) >= 0.5:
                        lowest = min(lowest, (mw @ v.co).z)
            return lowest

        pen_tol = float(spec.get("ground_penetration_tolerance_m", 0.015))
        worst_z = float("inf")
        worst_frame = sample_frames[0]
        for f in sample_frames:
            scene.frame_set(f)
            f_min_z = min_z(mesh_objs)
            if f_min_z < worst_z:
                worst_z = f_min_z
                worst_frame = f
        add(
            "animation:ground_penetration",
            math.isfinite(worst_z) and worst_z >= -pen_tol,
            f"min Z = {worst_z:.4f} m at frame {worst_frame} (limit >= -{pen_tol:.3f} m)",
        )

        # Stance window foot-slip checks
        for sw in spec.get("stance_windows", []):
            bname = sw["bone"]
            fs, fe = int(sw["frame_start"]), int(sw["frame_end"])
            max_slip = float(sw.get("max_slip_m", 0.02))
            if bname not in arm_obj.pose.bones:
                add(f"stance:{bname}", False, f"pose bone '{bname}' not found")
                continue
            if fs > fe:
                add(f"stance:{bname}", False, f"reversed stance window {fs}-{fe}")
                continue
            foot = bones[bname]
            groups = {b.name for b in [foot, *foot.children_recursive] if b.use_deform}
            if "sole_group" in sw:
                groups = {sw["sole_group"]}
            max_hover = float(sw.get("max_hover_m", 0.03))
            soles = []
            pts_xy: list[tuple[float, float]] = []
            for f in range(fs, fe + 1):
                scene.frame_set(f)
                soles.append((min_z(skinned_meshes, groups), f))
                pb = arm_obj.pose.bones[bname]
                wpos = arm_obj.matrix_world @ pb.tail
                pts_xy.append((wpos.x, wpos.y))
            p0 = pts_xy[0]
            drift = max(math.hypot(x - p0[0], y - p0[1]) for x, y in pts_xy)
            add(
                f"stance:{bname}:{fs}-{fe}",
                drift <= max_slip,
                f"max XY slip {drift:.4f} m (limit <= {max_slip:.3f} m)",
            )
            low, low_frame = min(soles)
            high, high_frame = max(soles)
            add(
                f"stance:{bname}:{fs}-{fe}:sole",
                math.isfinite(high) and low >= -pen_tol and high <= max_hover,
                f"sole min Z {low:.4f} m (f{low_frame}) to {high:.4f} m (f{high_frame}), "
                f"allowed [{-pen_tol:.3f}, {max_hover:.3f}] m" if math.isfinite(high) else
                f"no sole vertices with combined weight >= 0.5 in {sorted(groups)} at frame {high_frame}",
            )

        # Prop / target contact checks
        for pc in spec.get("prop_contacts", []):
            bname = pc["bone"]
            f = int(pc["frame"])
            tgt = Vector(pc["target_pos"])
            max_d = float(pc.get("max_dist_m", 0.03))
            if bname not in arm_obj.pose.bones:
                add(f"contact:{bname}:f{f}", False, f"pose bone '{bname}' not found")
                continue
            scene.frame_set(f)
            pb = arm_obj.pose.bones[bname]
            wpos = arm_obj.matrix_world @ pb.tail
            d = (wpos - tgt).length
            add(
                f"contact:{bname}:f{f}",
                d <= max_d,
                f"distance {d:.4f} m (limit <= {max_d:.3f} m)",
            )

    # 5. Headless Cycles CPU critique renders (motion blur strictly OFF)
    rendered_files: list[str] = []
    if args.render_dir is not None:
        args.render_dir.mkdir(parents=True, exist_ok=True)
        scene.render.engine = "CYCLES"
        scene.cycles.device = "CPU"
        scene.cycles.samples = max(4, args.samples)
        scene.render.use_motion_blur = False
        scene.render.resolution_x = 384
        scene.render.resolution_y = 384
        scene.render.image_settings.file_format = "PNG"

        if scene.world is None:
            scene.world = bpy.data.worlds.new("CharAuditWorld")
        scene.world.use_nodes = True
        bg = scene.world.node_tree.nodes.get("Background")
        if bg:
            bg.inputs[0].default_value = (0.85, 0.87, 0.90, 1.0)
            bg.inputs[1].default_value = 0.9

        if not any(o.type == "LIGHT" for o in scene.objects):
            ldata = bpy.data.lights.new("CharSun", type="SUN")
            ldata.energy = 2.2
            lobj = bpy.data.objects.new("CharSun", ldata)
            lobj.rotation_euler = (math.radians(45), math.radians(10), math.radians(30))
            scene.collection.objects.link(lobj)

        cam_data = bpy.data.cameras.new("CharAuditCam")
        cam_obj = bpy.data.objects.new("CharAuditCam", cam_data)
        scene.collection.objects.link(cam_obj)
        scene.camera = cam_obj

        center = (world_min + world_max) * 0.5
        span = max(height_m, world_max.x - world_min.x, world_max.y - world_min.y, 0.5)
        dist = span * 2.2
        cam_data.type = "ORTHO"
        cam_data.ortho_scale = span * 1.25

        # Bind-pose 4-angle turnaround
        if arm_obj is not None:
            arm_obj.data.pose_position = "REST"
            bpy.context.view_layer.update()

        angles = [
            ("bind_front", Vector((center.x, center.y - dist, center.z))),
            ("bind_back", Vector((center.x, center.y + dist, center.z))),
            ("bind_left", Vector((center.x - dist, center.y, center.z))),
            ("bind_right", Vector((center.x + dist, center.y, center.z))),
        ]
        for tag, loc in angles:
            cam_obj.location = loc
            cam_obj.rotation_euler = (center - loc).to_track_quat("-Z", "Y").to_euler()
            out_png = args.render_dir / f"{tag}.png"
            scene.render.filepath = str(out_png)
            bpy.ops.render.render(write_still=True)
            rendered_files.append(str(out_png))

        # Animation frame-by-frame strip (motion blur OFF, 3/4 view)
        if has_anim and sample_frames:
            arm_obj.data.pose_position = "POSE"
            loc_3q = Vector((center.x + dist * 0.65, center.y - dist * 0.80, center.z + span * 0.15))
            cam_obj.location = loc_3q
            cam_obj.rotation_euler = (center - loc_3q).to_track_quat("-Z", "Y").to_euler()
            for f in sample_frames:
                scene.frame_set(f)
                out_png = args.render_dir / f"frame_{f:04d}.png"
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
            "triangles": total_tris,
            "materials": len(materials),
            "height_m": round(height_m, 4),
            "rest_min_z": round(world_min.z, 4),
            "armatures": len(arm_objs),
            "deform_bones": len(deform_bones),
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
