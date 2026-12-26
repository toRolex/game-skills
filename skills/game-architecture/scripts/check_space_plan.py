#!/usr/bin/env python3
"""Deterministic 2D architectural space-plan validator and optional 2x-supersampled CAD renderer.

Validates room ceilings, doorway dimensions, stair ergonomics (Blondel 2R+T),
room connectivity from entry, furniture/obstacle clearance against walkways and
doorways, urban curb/apron seams, and camera eye-height sightlines.

Usage:
    uv run --no-project --with "pillow>=10.1" python check_space_plan.py space_plan.json [--render-png out.png] [--json report.json]
    uv run --no-project python check_space_plan.py --example-spec

Exit codes: 0 all checks pass, 1 one or more checks fail, 2 invalid input/spec.
"""
from __future__ import annotations

import argparse
from collections import deque
import json
import math
from pathlib import Path
import sys
from typing import Any


EXAMPLE_SPEC: dict[str, Any] = {
    "name": "apartment_10b_and_street_entry",
    "camera_mode": "first_person",
    "entry_room": "sidewalk",
    "thresholds": {
        "min_ceiling_m": 2.40,
        "min_corridor_width_m": 1.05,
        "min_sidewalk_width_m": 1.83,
        "min_door_width_m": 0.85,
        "min_door_height_m": 2.05,
        "capsule_radius_m": 0.35,
        "walkway_margin_m": 0.075,
        "min_camera_headroom_m": 0.35,
    },
    "rooms": [
        {"name": "sidewalk", "kind": "sidewalk", "rect": [0.0, -2.5, 8.0, 0.0], "ceiling_m": None},
        {"name": "entry_hall", "kind": "corridor", "rect": [0.0, 0.0, 2.2, 4.0], "ceiling_m": 2.75},
        {"name": "living_room", "kind": "interior", "rect": [2.2, 0.0, 8.0, 4.0], "ceiling_m": 2.75},
        {"name": "bedroom", "kind": "interior", "rect": [0.0, 4.0, 4.5, 7.6], "ceiling_m": 2.75},
    ],
    "doors": [
        {"name": "front_door", "from": "sidewalk", "to": "entry_hall", "pos": [1.1, 0.0], "width_m": 0.95, "height_m": 2.15},
        {"name": "living_arch", "from": "entry_hall", "to": "living_room", "pos": [2.2, 2.0], "width_m": 1.20, "height_m": 2.20},
        {"name": "bedroom_door", "from": "entry_hall", "to": "bedroom", "pos": [1.1, 4.0], "width_m": 0.90, "height_m": 2.10},
    ],
    "stairs": [
        {"name": "entry_stoop", "riser_mm": 165, "tread_mm": 290, "width_m": 1.30, "landing_depth_m": 1.40},
    ],
    "urban_seams": [
        {"name": "corner_apron_nw", "curb_height_m": 0.15, "apron_radius_m": 2.5, "expansion_step_mm": 0.0},
    ],
    "obstacles": [
        {"name": "sofa", "room": "living_room", "rect": [5.5, 2.8, 7.6, 3.7], "height_m": 0.80},
        {"name": "coffee_table", "room": "living_room", "rect": [5.9, 1.7, 7.0, 2.3], "height_m": 0.42},
        {"name": "queen_bed", "room": "bedroom", "rect": [0.3, 5.2, 2.35, 6.8], "height_m": 0.55},
    ],
    "walkways": [
        {"name": "entry_to_living", "points": [[1.1, -1.2], [1.1, 2.0], [4.2, 2.0]], "half_width_m": 0.42},
        {"name": "entry_to_bed", "points": [[1.1, 2.0], [1.1, 4.5], [3.2, 4.5], [3.2, 6.0]], "half_width_m": 0.42},
    ],
    "cameras": [
        {"name": "cam_entry_sightline", "room": "entry_hall", "pos": [1.1, 1.6], "target": [6.4, 3.2], "eye_height_m": 1.65},
    ],
}


def rect_intersects(a: list[float], b: list[float], eps: float = 1e-6) -> bool:
    return not (a[2] <= b[0] + eps or b[2] <= a[0] + eps or a[3] <= b[1] + eps or b[3] <= a[1] + eps)


def rect_contains_rect(outer: list[float], inner: list[float], eps: float = 1e-4) -> bool:
    return (
        inner[0] >= outer[0] - eps
        and inner[1] >= outer[1] - eps
        and inner[2] <= outer[2] + eps
        and inner[3] <= outer[3] + eps
    )


def point_in_rect(pt: list[float], rect: list[float], eps: float = 1e-6) -> bool:
    return rect[0] - eps <= pt[0] <= rect[2] + eps and rect[1] - eps <= pt[1] <= rect[3] + eps


def _seg_seg_intersect(p1: tuple[float, float], p2: tuple[float, float], p3: tuple[float, float], p4: tuple[float, float]) -> bool:
    def orient(a: tuple[float, float], b: tuple[float, float], c: tuple[float, float]) -> float:
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])

    def on_seg(a: tuple[float, float], b: tuple[float, float], c: tuple[float, float]) -> bool:
        return (
            min(a[0], b[0]) - 1e-9 <= c[0] <= max(a[0], b[0]) + 1e-9
            and min(a[1], b[1]) - 1e-9 <= c[1] <= max(a[1], b[1]) + 1e-9
        )

    o1 = orient(p1, p2, p3)
    o2 = orient(p1, p2, p4)
    o3 = orient(p3, p4, p1)
    o4 = orient(p3, p4, p2)
    if (o1 > 0 and o2 < 0 or o1 < 0 and o2 > 0) and (o3 > 0 and o4 < 0 or o3 < 0 and o4 > 0):
        return True
    if abs(o1) < 1e-9 and on_seg(p1, p2, p3):
        return True
    if abs(o2) < 1e-9 and on_seg(p1, p2, p4):
        return True
    if abs(o3) < 1e-9 and on_seg(p3, p4, p1):
        return True
    if abs(o4) < 1e-9 and on_seg(p3, p4, p2):
        return True
    return False


def segment_intersects_rect(p1: list[float], p2: list[float], rect: list[float]) -> bool:
    if point_in_rect(p1, rect) or point_in_rect(p2, rect):
        return True
    x0, y0, x1, y1 = rect
    edges = [
        ((x0, y0), (x1, y0)),
        ((x1, y0), (x1, y1)),
        ((x1, y1), (x0, y1)),
        ((x0, y1), (x0, y0)),
    ]
    a = (p1[0], p1[1])
    b = (p2[0], p2[1])
    return any(_seg_seg_intersect(a, b, e0, e1) for e0, e1 in edges)


def _point_to_seg_dist(px: float, py: float, ax: float, ay: float, bx: float, by: float) -> float:
    dx, dy = bx - ax, by - ay
    l2 = dx * dx + dy * dy
    if l2 <= 1e-12:
        return math.hypot(px - ax, py - ay)
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / l2))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def segment_to_rect_distance(p1: list[float], p2: list[float], rect: list[float]) -> float:
    if segment_intersects_rect(p1, p2, rect):
        return 0.0
    x0, y0, x1, y1 = rect
    corners = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    dists = [_point_to_seg_dist(cx, cy, p1[0], p1[1], p2[0], p2[1]) for cx, cy in corners]
    edges = [
        (x0, y0, x1, y0),
        (x1, y0, x1, y1),
        (x1, y1, x0, y1),
        (x0, y1, x0, y0),
    ]
    for px, py in (p1, p2):
        for ex0, ey0, ex1, ey1 in edges:
            dists.append(_point_to_seg_dist(px, py, ex0, ey0, ex1, ey1))
    return min(dists)


def shared_opening(a, b, pos, width):
    """Return the wall axis and opening interval only if both room edges contain it."""
    for axis in (0, 1):
        span = 1 - axis
        low, high = pos[span] - width / 2, pos[span] + width / 2
        if not (max(a[span], b[span]) <= low < high <= min(a[span+2], b[span+2])):
            continue
        for first, second in ((a, b), (b, a)):
            if abs(first[axis+2] - pos[axis]) < 1e-5 and abs(second[axis] - pos[axis]) < 1e-5:
                return axis, low, high


def wall_segments(rooms, openings):
    for name, room in rooms.items():
        rect = room["rect"]
        for axis in (0, 1):
            span = 1 - axis
            for fixed in (rect[axis], rect[axis+2]):
                cursor, end = rect[span], rect[span+2]
                cuts = sorted((lo, hi) for a, pos, lo, hi in openings[name]
                              if a == axis and abs(pos - fixed) < 1e-5)
                for lo, hi in cuts + [(end, end)]:
                    if cursor < lo:
                        yield [fixed, cursor, fixed, lo] if axis == 0 else [cursor, fixed, lo, fixed]
                    cursor = max(cursor, hi)


def run_checks(spec: dict[str, Any]) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []

    def add(check: str, ok: bool, detail: str) -> None:
        results.append({"check": check, "status": "PASS" if ok else "FAIL", "detail": detail})

    th = spec.get("thresholds", {})
    min_ceiling = float(th.get("min_ceiling_m", 2.40))
    min_corridor_w = float(th.get("min_corridor_width_m", 0.90))
    min_sidewalk_w = float(th.get("min_sidewalk_width_m", 1.83))
    min_door_w = float(th.get("min_door_width_m", 0.85))
    min_door_h = float(th.get("min_door_height_m", 2.05))
    capsule_r = float(th.get("capsule_radius_m", 0.35))
    walk_margin = float(th.get("walkway_margin_m", EXAMPLE_SPEC["thresholds"]["walkway_margin_m"]))
    min_cam_headroom = float(th.get("min_camera_headroom_m", 0.35))

    rooms_raw = spec.get("rooms", [])
    if not rooms_raw:
        add("rooms_present", False, "spec must declare at least one room/zone")
        return results

    rooms: dict[str, dict[str, Any]] = {}
    for r in rooms_raw:
        name = r["name"]
        rect = [float(v) for v in r["rect"]]
        w = rect[2] - rect[0]
        h = rect[3] - rect[1]
        if name in rooms:
            add("room_name", False, f"duplicate room {name}")
            continue
        if w <= 0 or h <= 0:
            add(f"room:{name}:bounds", False, f"invalid rect {rect}")
            continue
        rooms[name] = {**r, "rect": rect, "width": w, "depth": h}
        kind = r.get("kind", "interior")
        ceil = r.get("ceiling_m")
        if kind in ("interior", "corridor"):
            if ceil is None:
                add(f"room:{name}:ceiling", False, "interior/corridor room missing ceiling_m")
            else:
                add(
                    f"room:{name}:ceiling",
                    float(ceil) >= min_ceiling,
                    f"ceiling {ceil:.2f} m (min {min_ceiling:.2f} m)",
                )
        if kind == "corridor":
            span = min(w, h)
            add(
                f"room:{name}:corridor_width",
                span >= min_corridor_w,
                f"narrow span {span:.2f} m (min {min_corridor_w:.2f} m)",
            )
        if kind == "sidewalk":
            span = min(w, h)
            add(
                f"room:{name}:sidewalk_width",
                span >= min_sidewalk_w,
                f"throughway span {span:.2f} m (min {min_sidewalk_w:.2f} m)",
            )

    for name, room in rooms.items():
        for other in rooms:
            if name < other and rect_intersects(room["rect"], rooms[other]["rect"]):
                add("room_overlap", False, f"{name} overlaps {other} on this floor")
    openings = {name: [] for name in rooms}
    min_door_w = max(min_door_w, 2 * (capsule_r + walk_margin))
    # Doors & adjacency graph
    adj: dict[str, set[str]] = {name: set() for name in rooms}
    doors = spec.get("doors", [])
    obstacles = spec.get("obstacles", [])
    for d in doors:
        dname = d["name"]
        src, dst = d["from"], d["to"]
        w = float(d["width_m"])
        h = float(d["height_m"])
        pos = [float(v) for v in d["pos"]]
        valid_endpoints = src in rooms and dst in rooms
        add(f"door:{dname}:endpoints", valid_endpoints, f"{src} <-> {dst}")
        if valid_endpoints:
            opening = shared_opening(rooms[src]["rect"], rooms[dst]["rect"], pos, w)
            add(f"door:{dname}:placement", opening is not None, f"opening at {pos} on {src}/{dst} boundary")
            if opening and w >= min_door_w and h >= min_door_h:
                axis, low, high = opening
                for room in (src, dst):
                    openings[room].append((axis, pos[axis], low, high))
                adj[src].add(dst)
                adj[dst].add(src)
        add(f"door:{dname}:width", w >= min_door_w, f"width {w:.2f} m (min {min_door_w:.2f} m)")
        add(f"door:{dname}:height", h >= min_door_h, f"height {h:.2f} m (min {min_door_h:.2f} m)")
        # Door clearance box (half-width around pos)
        half = max(w * 0.5, capsule_r + walk_margin)
        dbox = [pos[0] - half, pos[1] - half, pos[0] + half, pos[1] + half]
        blockers = [ob["name"] for ob in obstacles if rect_intersects(dbox, [float(v) for v in ob["rect"]])]
        add(
            f"door:{dname}:clearance",
            len(blockers) == 0,
            "clear" if not blockers else f"blocked by {', '.join(blockers)}",
        )

    # Connectivity BFS from entry_room
    entry = spec.get("entry_room")
    if not entry and len(rooms) > 1:
        add("connectivity", False, "specify entry_room for multi-zone plans")
    if entry:
        if entry not in rooms:
            add("connectivity", False, f"entry_room '{entry}' not in rooms")
        else:
            seen = {entry}
            q = deque([entry])
            while q:
                cur = q.popleft()
                for nxt in adj[cur]:
                    if nxt not in seen:
                        seen.add(nxt)
                        q.append(nxt)
            unreachable = [
                name for name, r in rooms.items() if r.get("reachable", True) and name not in seen
            ]
            add(
                "connectivity",
                len(unreachable) == 0,
                f"all {len(seen)} reachable from {entry}"
                if not unreachable
                else f"unreachable rooms from {entry}: {', '.join(unreachable)}",
            )

    # Stairs (Blondel 2R + T)
    for st in spec.get("stairs", []):
        sname = st["name"]
        riser = float(st["riser_mm"])
        tread = float(st["tread_mm"])
        width = float(st["width_m"])
        landing = float(st["landing_depth_m"])
        blondel = 2.0 * riser + tread
        ok_r = 150.0 <= riser <= 190.0
        ok_t = 250.0 <= tread <= 320.0
        ok_b = 580.0 <= blondel <= 660.0
        ok_w = width >= 0.90
        ok_l = landing >= width - 1e-4
        add(
            f"stair:{sname}",
            ok_r and ok_t and ok_b and ok_w and ok_l,
            f"R={riser:.0f}mm T={tread:.0f}mm 2R+T={blondel:.0f}mm W={width:.2f}m landing={landing:.2f}m",
        )

    # Urban seams
    for seam in spec.get("urban_seams", []):
        sname = seam["name"]
        curb = float(seam.get("curb_height_m", 0.15))
        apron = float(seam.get("apron_radius_m", 2.0))
        step = float(seam.get("expansion_step_mm", 0.0))
        ok = (0.0 <= curb <= 0.20) and (apron >= 2.0) and (abs(step) <= 2.0)
        add(
            f"urban_seam:{sname}",
            ok,
            f"curb={curb:.2f}m apron_R={apron:.2f}m joint_step={step:.1f}mm",
        )

    # Obstacles containment and pairwise overlap
    obs_rects: list[tuple[str, list[float], float]] = []
    for ob in obstacles:
        oname = ob["name"]
        orect = [float(v) for v in ob["rect"]]
        oh = float(ob.get("height_m", 1.0))
        obs_rects.append((oname, orect, oh))
        rname = ob.get("room")
        if rname and rname not in rooms:
            add(f"obstacle:{oname}:room", False, f"unknown room {rname}")
        if rname and rname in rooms:
            inside = rect_contains_rect(rooms[rname]["rect"], orect)
            add(f"obstacle:{oname}:in_room", inside, f"within {rname}" if inside else f"protrudes outside {rname}")

    overlaps = []
    for i in range(len(obs_rects)):
        for j in range(i + 1, len(obs_rects)):
            if rect_intersects(obs_rects[i][1], obs_rects[j][1]):
                overlaps.append(f"{obs_rects[i][0]}<->{obs_rects[j][0]}")
    if obs_rects:
        add(
            "obstacles:no_overlap",
            len(overlaps) == 0,
            "zero overlapping obstacles" if not overlaps else f"overlaps: {', '.join(overlaps)}",
        )

    walls = list(wall_segments(rooms, openings))
    # Walkways clearance
    for wk in spec.get("walkways", []):
        wname = wk["name"]
        pts = [[float(v) for v in p] for p in wk["points"]]
        req_half = max(float(wk.get("half_width_m", capsule_r + walk_margin)), capsule_r + walk_margin)
        inside = len(pts) >= 2 and all(any(point_in_rect(p, r["rect"]) for r in rooms.values()) for p in pts)
        wall_gap = min((segment_to_rect_distance(a, b, wall)
                        for a, b in zip(pts, pts[1:]) for wall in walls), default=0)
        add(f"walkway:{wname}:walls", inside and wall_gap >= req_half - 1e-4,
            f"points in plan: {inside}, wall clearance {wall_gap:.2f} m (req >= {req_half:.2f})")
        min_dist = float("inf")
        worst_obs = None
        for i in range(len(pts) - 1):
            for oname, orect, _ in obs_rects:
                d = segment_to_rect_distance(pts[i], pts[i + 1], orect)
                if d < min_dist:
                    min_dist = d
                    worst_obs = oname
        ok = min_dist >= req_half - 1e-4
        detail = (
            f"min clearance {min_dist:.2f} m (req >= {req_half:.2f} m, nearest: {worst_obs})"
            if worst_obs
            else "no obstacles"
        )
        add(f"walkway:{wname}:clearance", ok, detail)

    # Camera eye-height headroom and sightlines
    for cam in spec.get("cameras", []):
        cname = cam["name"]
        pos = [float(v) for v in cam["pos"]]
        tgt = [float(v) for v in cam["target"]]
        eye = float(cam.get("eye_height_m", 1.65))
        rname = cam.get("room")
        if rname and (rname not in rooms or not point_in_rect(pos, rooms[rname]["rect"])):
            add(f"camera:{cname}:room", False, f"position outside {rname}")
        if any(segment_intersects_rect(pos, tgt, wall) for wall in walls):
            add(f"camera:{cname}:wall", False, "sightline crosses a solid boundary")
        if rname and rname in rooms and rooms[rname].get("ceiling_m") is not None:
            ceil = float(rooms[rname]["ceiling_m"])
            headroom = ceil - eye
            add(
                f"camera:{cname}:headroom",
                headroom >= min_cam_headroom,
                f"eye {eye:.2f} m vs ceiling {ceil:.2f} m (headroom {headroom:.2f} m, min {min_cam_headroom:.2f} m)",
            )
        inside_obs = [oname for oname, orect, _ in obs_rects if point_in_rect(pos, orect)]
        add(
            f"camera:{cname}:pos_clear",
            len(inside_obs) == 0,
            "camera position clear" if not inside_obs else f"inside obstacle: {', '.join(inside_obs)}",
        )
        los_blockers = [
            oname
            for oname, orect, oh in obs_rects
            if oh >= eye - 0.15 and segment_intersects_rect(pos, tgt, orect) and not point_in_rect(tgt, orect)
        ]
        add(
            f"camera:{cname}:sightline",
            len(los_blockers) == 0,
            "sightline clear" if not los_blockers else f"blocked by tall obstacle: {', '.join(los_blockers)}",
        )

    return results


def render_blueprint(spec: dict[str, Any], out_png: Path) -> dict[str, Any]:
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        raise RuntimeError("Pillow is required for --render-png (run with `uv run --with pillow python ...`)")

    rooms = spec.get("rooms", [])
    xs = [v for r in rooms for v in (r["rect"][0], r["rect"][2])]
    ys = [v for r in rooms for v in (r["rect"][1], r["rect"][3])]
    min_x, max_x = min(xs) - 1.2, max(xs) + 1.2
    min_y, max_y = min(ys) - 1.2, max(ys) + 1.2

    S = 2  # 2x supersampling
    w_out, h_out = 1280, 900
    W, H = w_out * S, h_out * S
    margin_l, margin_t, margin_r, margin_b = 20 * S, 60 * S, 370 * S, 20 * S
    plot_w = W - margin_l - margin_r
    plot_h = H - margin_t - margin_b
    span_x = max(max_x - min_x, 1.0)
    span_y = max(max_y - min_y, 1.0)
    scale = min(plot_w / span_x, plot_h / span_y)

    margin_l += (plot_w - span_x * scale) * 0.5
    margin_b += (plot_h - span_y * scale) * 0.5

    def to_px(x: float, y: float) -> tuple[int, int]:
        px = int(round(margin_l + (x - min_x) * scale))
        py = int(round(H - margin_b - (y - min_y) * scale))
        return px, py

    img = Image.new("RGB", (W, H), (248, 249, 251))
    draw = ImageDraw.Draw(img)
    from PIL import ImageFont
    draw.font = ImageFont.load_default(size=15*S)
    draw.rectangle([W - margin_r, 56*S, W, H], fill="white")
    draw.text((W - margin_r + 20*S, 85*S), "ZONES   /   metres", fill=(28, 36, 48))

    # 1m metric grid
    for gx in range(math.floor(min_x), math.ceil(max_x) + 1):
        p0, p1 = to_px(gx, min_y), to_px(gx, max_y)
        draw.line([p0, p1], fill=(228, 232, 238), width=S)
    for gy in range(math.floor(min_y), math.ceil(max_y) + 1):
        p0, p1 = to_px(min_x, gy), to_px(max_x, gy)
        draw.line([p0, p1], fill=(228, 232, 238), width=S)

    kind_colors = {
        "interior": (235, 241, 248),
        "corridor": (244, 238, 224),
        "sidewalk": (222, 224, 220),
        "street": (195, 200, 208),
        "courtyard": (218, 236, 218),
    }

    label_boxes: list[tuple[str, tuple[int, int, int, int]]] = []

    labels = []

    def draw_pill(text, cx, cy, bg, fg):
        bbox = draw.textbbox((0, 0), text)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        pad_x, pad_y = 6 * S, 4 * S
        box = (cx - tw // 2 - pad_x, cy - th // 2 - pad_y, cx + tw // 2 + pad_x, cy + th // 2 + pad_y)
        for offset in (0, -1, 1, -2, 2, -3, 3):
            dy = offset * (th + 2 * pad_y + 5*S)
            candidate = (box[0], box[1] + dy, box[2], box[3] + dy)
            if not any(rect_intersects(candidate, prev) for _, prev in label_boxes):
                cy += dy
                box = candidate
                break
        draw.rectangle(box, fill=bg, outline=(90, 98, 110), width=S)
        draw.text((cx, cy), text, anchor="mm", fill=fg)
        label_boxes.append((text, box))

    # Rooms
    for i, r in enumerate(rooms, 1):
        x0, y0, x1, y1 = r["rect"]
        p0 = to_px(x0, y1)
        p1 = to_px(x1, y0)
        fill = kind_colors.get(r.get("kind", "interior"), (235, 241, 248))
        draw.rectangle([p0, p1], fill=fill, outline=(36, 44, 56), width=3 * S)
        ceil = r.get("ceiling_m")
        code = f"{i:02d}"
        labels.append((code, p0[0]+21*S, p0[1]+19*S, (36,44,56), (255,255,255)))
        x, y = W - margin_r + 20*S, (125 + (i-1)*62)*S
        if y + 42*S > H:
            raise ValueError("split the blueprint into smaller zones for readable labels")
        draw.text((x,y), f"{code}    {r['name']}", fill=(28,36,48))
        dims = f"{x1-x0:.2f} x {y1-y0:.2f} m" + (f"    H {ceil:.2f} m" if ceil else "")
        draw.text((x+32*S,y+22*S), dims, fill=(75,91,116))

    # Obstacles
    for ob in spec.get("obstacles", []):
        x0, y0, x1, y1 = ob["rect"]
        p0, p1 = to_px(x0, y1), to_px(x1, y0)
        draw.rectangle([p0, p1], fill=(198, 178, 152), outline=(92, 72, 48), width=2 * S)
        cx, cy = to_px((x0 + x1) * 0.5, (y0 + y1) * 0.5)
        labels.append((ob["name"], cx, cy, (252, 245, 234), (60, 44, 24)))

    # Doors
    by_name = {room["name"]: room["rect"] for room in rooms}
    for d in spec.get("doors", []):
        px, py = to_px(d["pos"][0], d["pos"][1])
        r_px = max(6 * S, int(round(d["width_m"] * 0.5 * scale)))
        a, b = by_name.get(d["from"]), by_name.get(d["to"])
        opening = a and b and shared_opening(a, b, d["pos"], d["width_m"])
        if opening:
            dx, dy = (0, r_px) if opening[0] == 0 else (r_px, 0)
            draw.line([(px-dx, py-dy), (px+dx, py+dy)], fill=(246,243,235), width=7*S)
            for sign in (-1, 1):
                x, y = px+sign*dx, py+sign*dy
                draw.ellipse([x-4*S,y-4*S,x+4*S,y+4*S], fill=(196,82,42))
        else:
            draw.ellipse([px-r_px,py-r_px,px+r_px,py+r_px], outline="red", width=3*S)

    # Walkways
    for wk in spec.get("walkways", []):
        pts = [to_px(p[0], p[1]) for p in wk["points"]]
        if len(pts) >= 2:
            draw.line(pts, fill=(32, 130, 88), width=4 * S)

    # Cameras
    for cam in spec.get("cameras", []):
        p0 = to_px(cam["pos"][0], cam["pos"][1])
        p1 = to_px(cam["target"][0], cam["target"][1])
        draw.line([p0, p1], fill=(42, 92, 198), width=3 * S)
        draw.ellipse([p0[0] - 8 * S, p0[1] - 8 * S, p0[0] + 8 * S, p0[1] + 8 * S], fill=(42, 92, 198))

    for label in labels:
        draw_pill(*label)

    # Title bar
    title = f"SPACE PLAN CAD: {spec.get('name', 'unnamed')}  |  Grid = 1.0 m  |  Green = Walkways  |  Blue = Cameras"
    draw.rectangle([0, 0, W, 56 * S], fill=(28, 36, 48))
    draw.text((24 * S, 20 * S), title, fill=(245, 247, 250))

    # Label overlap check
    label_overlaps = []
    for i in range(len(label_boxes)):
        t1, b1 = label_boxes[i]
        for j in range(i + 1, len(label_boxes)):
            t2, b2 = label_boxes[j]
            if not (b1[2] <= b2[0] or b2[2] <= b1[0] or b1[3] <= b2[1] or b2[3] <= b1[1]):
                label_overlaps.append(f"{t1} <-> {t2}")

    out_png.parent.mkdir(parents=True, exist_ok=True)
    lanczos = getattr(Image, "Resampling", Image).LANCZOS
    img.resize((w_out, h_out), lanczos).save(out_png, "PNG")
    return {"png": str(out_png), "label_overlaps": label_overlaps}


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate 2D architectural space plan JSON and optionally render CAD PNG.")
    parser.add_argument("spec", nargs="?", type=Path, help="Path to space_plan.json")
    parser.add_argument("--example-spec", action="store_true", help="Print example space_plan.json and exit 0")
    parser.add_argument("--render-png", type=Path, default=None, help="Optional output PNG path for 2x-supersampled CAD plan")
    parser.add_argument("--json", type=Path, default=None, help="Optional JSON report output path")
    args = parser.parse_args()

    if args.example_spec:
        print(json.dumps(EXAMPLE_SPEC, indent=2))
        return

    if not args.spec or not args.spec.is_file():
        print("error: provide a valid space_plan.json (or use --example-spec)", file=sys.stderr)
        sys.exit(2)

    try:
        spec = json.loads(args.spec.read_text(encoding="utf-8"))
    except Exception as exc:
        print(f"error: failed to parse spec JSON: {exc}", file=sys.stderr)
        sys.exit(2)

    try:
        checks = run_checks(spec)
    except (TypeError, IndexError, KeyError, ValueError, AttributeError) as exc:
        parser.error(f"invalid plan: {exc}")
    render_info = None
    if args.render_png is not None:
        try:
            render_info = render_blueprint(spec, args.render_png)
        except Exception as exc:
            print(f"error: failed to render blueprint: {exc}", file=sys.stderr)
            sys.exit(2)

    passed = all(c["status"] == "PASS" for c in checks)
    for c in checks:
        print(f"[{c['status']}] {c['check']}: {c['detail']}")
    if render_info:
        print(f"[INFO] rendered blueprint: {render_info['png']} (label_overlaps={len(render_info['label_overlaps'])})")

    report = {
        "spec": str(args.spec),
        "passed": passed,
        "checks": checks,
        "render": render_info,
    }
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(report, indent=2), encoding="utf-8")

    sys.exit(0 if passed else 1)


if __name__ == "__main__":
    main()
