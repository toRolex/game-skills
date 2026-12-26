"""Reopen a rigid GLB in a fresh Blender process. Render matched views or check articulated parts.

blender -b --factory-startup --python-exit-code 2 -P inspect_model.py -- case.glb out --render clay
blender -b --factory-startup --python-exit-code 2 -P inspect_model.py -- case.glb travel --action open_lid --pair lid body --frames 1 24
"""
import argparse
import json
import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree


DIRECTIONS = {
    "front": (0, 1, 0), "rear": (0, -1, 0), "right": (1, 0, 0), "left": (-1, 0, 0),
    "top": (0, 0, 1), "quarter": (1, 1, 0.55), "back-quarter": (-1, -1, 0.55),
}


def select_action(requested):
    """glTF stores a clip as same-named NLA tracks, with a distinct slot per animated owner."""
    owners = [*bpy.data.objects, *bpy.data.shape_keys, *bpy.data.materials, *bpy.data.cameras, *bpy.data.lights]
    owners.extend(m.node_tree for m in bpy.data.materials if m.node_tree)
    animations = [o.animation_data for o in owners if o.animation_data and o.animation_data.nla_tracks]
    names = sorted({track.name for ad in animations for track in ad.nla_tracks if track.strips})
    print("Imported clips:", json.dumps(names))
    if requested is None:
        active = {track.name for ad in animations for track in ad.nla_tracks
                  if ad.action and any(s.action == ad.action for s in track.strips)}
        if len(active) > 1:
            raise ValueError(f"Ambiguous default clip, select --action from {names}")
        return next(iter(active), None), names
    if requested not in names:
        raise ValueError(f"Unknown --action {requested!r}, available clips: {names}")
    for ad in animations:
        track = ad.nla_tracks.get(requested)
        ad.action = None
        ad.use_nla = False
        owner = ad.id_data
        if isinstance(owner, bpy.types.Object):
            # The importer's saved rest matrix is local. Unkeyed channels would retain the default clip's pose.
            owner.matrix_basis = owner.gltf2_animation_rest
        if track and track.strips:
            strip = track.strips[0]
            ad.action = strip.action
            if hasattr(strip, "action_slot"):
                ad.action_slot = strip.action_slot
    return requested, names


def inspect_motion(scene, pairs, start, stop):
    """Test evaluated mesh surfaces at each frame, counting contacts as possible intersections."""
    for a, b in pairs:
        if a == b or any(n not in scene.objects or scene.objects[n].type != "MESH" for n in (a, b)):
            raise ValueError(f"Expected distinct mesh names for {a!r}, {b!r}")
    rows = [dict(meshes=pair, relative_motion=False, contacts=[]) for pair in pairs]
    initial = {}
    for frame in range(start, stop + 1):
        scene.frame_set(frame)
        graph = bpy.context.evaluated_depsgraph_get()
        trees, matrices = {}, {}
        for name in {name for pair in pairs for name in pair}:
            obj = scene.objects[name].evaluated_get(graph)
            if not obj.data.polygons:
                raise ValueError(f"No surface on {name}")
            matrices[name] = obj.matrix_world.copy()
            trees[name] = BVHTree.FromPolygons(
                [obj.matrix_world @ v.co for v in obj.data.vertices],
                [face.vertices[:] for face in obj.data.polygons],
            )
        for row in rows:
            a, b = row["meshes"]
            relative = np.array(matrices[a].inverted() @ matrices[b])
            if not np.allclose(relative, initial.setdefault((a, b), relative), atol=1e-6, rtol=0):
                row["relative_motion"] = True
            count = len(trees[a].overlap(trees[b]))
            if count:
                row["contacts"].append({"frame": frame, "face_pairs": count})
    for row in rows:
        row["pass"] = not row["contacts"] and (start == stop or row["relative_motion"])
    return rows


def render_views(scene, args):
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = args.samples
    scene.cycles.use_denoising = False
    scene.render.resolution_x = scene.render.resolution_y = args.size
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.world = bpy.data.worlds.new("Neutral")
    scene.world.color = (0.25, 0.25, 0.25)
    for obj in scene.objects:
        if obj.type == "LIGHT":
            obj.hide_render = True
    if args.render == "clay":
        bpy.context.view_layer.material_override = bpy.data.materials.new("Clay")
    elif args.render == "stripes":
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from surface import stripes
        bpy.context.view_layer.material_override = stripes(shift=args.shift)
    graph = bpy.context.evaluated_depsgraph_get()
    clouds = []
    for obj in scene.objects:
        if obj.type == "MESH" and not obj.hide_render:
            evaluated = obj.evaluated_get(graph)
            coords = np.empty(len(evaluated.data.vertices) * 3, dtype=np.float32)
            evaluated.data.vertices.foreach_get("co", coords)
            matrix = np.asarray(evaluated.matrix_world)
            clouds.append(coords.reshape(-1, 3) @ matrix[:3, :3].T + matrix[:3, 3])
    points = np.vstack(clouds)
    low, high = points.min(axis=0), points.max(axis=0)
    center = Vector(args.center if args.center else (low + high) / 2)
    span = args.span if args.span is not None else float(np.linalg.norm(high - low) * 1.10)
    if not math.isfinite(span) or span <= 0 or not np.isfinite(points).all() or not all(map(math.isfinite, center)):
        raise ValueError("Expected finite coordinates and positive framing span")
    for direction, strength in [((1, 1, 2), 75), ((-1, -2, 1), 50)]:
        light = bpy.data.lights.new("Softbox", "AREA")
        light.energy, light.size = strength * span ** 2, span
        source = bpy.data.objects.new(light.name, light)
        scene.collection.objects.link(source)
        source.location = center + Vector(direction) * span
        source.rotation_euler = (-Vector(direction)).to_track_quat("-Z", "Y").to_euler()
    data = bpy.data.cameras.new("Review")
    data.type, data.ortho_scale = "ORTHO", span
    data.clip_start, data.clip_end = span * 0.001, span * 10
    camera = scene.camera = bpy.data.objects.new("Review", data)
    scene.collection.objects.link(camera)
    margins = {}
    for view in args.views:
        direction = Vector(DIRECTIONS[view]).normalized()
        camera.location = center + direction * (span * 3)
        camera.rotation_euler = (0, 0, 0) if view == "top" else (-direction).to_track_quat("-Z", "Y").to_euler()
        bpy.context.view_layer.update()
        matrix = np.asarray(camera.matrix_world.inverted())
        local = points @ matrix[:3, :3].T + matrix[:3, 3]
        margins[view] = float(0.5 - np.abs(local[:, :2]).max() / span)
        if margins[view] <= 0 or (-local[:, 2]).min() <= data.clip_start or (-local[:, 2]).max() >= data.clip_end:
            raise ValueError(f"{view} clips geometry, check --span and --center")
        scene.render.filepath = str(args.out / f"{view}.png")
        if "FINISHED" not in bpy.ops.render.render(write_still=True):
            raise RuntimeError(f"Render failed for {view}")
    return dict(mode=args.render, frame=scene.frame_current, size=args.size, samples=args.samples,
                shift=args.shift, center=list(center), span=span, margins=margins)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("glb", type=Path)
    parser.add_argument("out", type=Path, help="fresh output directory for report.json and images")
    parser.add_argument("--pair", nargs=2, action="append", default=[], metavar=("MOVING", "OTHER"))
    parser.add_argument("--frames", nargs=2, type=int, metavar=("FIRST", "LAST"))
    parser.add_argument("--action", "--clip", help="imported clip name for motion checks and rendering")
    parser.add_argument("--render", choices=["clay", "material", "stripes"])
    parser.add_argument("--views", nargs="+", choices=DIRECTIONS, default=["front", "right", "quarter"])
    parser.add_argument("--frame", type=int, default=1, help="frame to render")
    parser.add_argument("--size", type=int, default=768)
    parser.add_argument("--samples", type=int, default=8)
    parser.add_argument("--center", type=float, nargs=3)
    parser.add_argument("--span", type=float, help="orthographic view width in metres")
    parser.add_argument("--shift", type=float, default=0.0, help="stripe phase, in cycles")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    if not args.pair and not args.render:
        parser.error("specify --render or --pair")
    if bool(args.pair) != bool(args.frames) or (args.frames and args.frames[1] < args.frames[0]):
        parser.error("use --pair together with --frames FIRST LAST, inclusive")
    if args.size < 4 or args.samples < 1:
        parser.error("size must be at least 4, samples positive")
    if not bpy.app.background or bpy.data.filepath or args.glb.suffix.lower() != ".glb":
        parser.error("run with -b --factory-startup and a .glb argument after --")
    args.out = args.out.resolve()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if args.action is not None:
        # Enable rest-pose capture for this background import only.
        prefs = bpy.context.preferences.addons["io_scene_gltf2"].preferences
        if not prefs.animation_ui:
            prefs.animation_ui = True
    if "FINISHED" not in bpy.ops.import_scene.gltf(filepath=str(args.glb.resolve())):
        raise ValueError(f"Cannot import {args.glb}")
    scene = bpy.context.scene
    action, names = select_action(args.action)
    args.out.mkdir(parents=True, exist_ok=False)
    report = {"glb": str(args.glb), "action": action, "available_actions": names,
              "frames": args.frames, "pairs": []}
    if args.pair:
        report["pairs"] = inspect_motion(scene, args.pair, *args.frames)
    if args.render:
        scene.frame_set(args.frame)
        report["render"] = render_views(scene, args)
    report["pass"] = all(p["pass"] for p in report["pairs"])
    (args.out / "report.json").write_text(json.dumps(report, indent=2, allow_nan=False), encoding="utf-8")
    if not report["pass"]:
        raise RuntimeError(f"Surface contact or no relative motion, inspect {args.out / 'report.json'}")


if __name__ == "__main__":
    main()
