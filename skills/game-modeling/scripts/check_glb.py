#!/usr/bin/env python3
"""Headless binary GLB validator against a spec JSON without Blender. Standard library only.

    uv run --no-project python check_glb.py asset.glb --spec spec.json [--json report.json]
    uv run --no-project python check_glb.py high.glb --spec high.json --lod low.glb low.json
    uv run --no-project python check_glb.py --example-spec

Positions in spec.json use Blender Z-up axes (X right, Y forward, Z up); glTF Y-up is converted automatically.
Exit codes: 0 all checks pass, 1 one or more checks fail, 2 unreadable GLB/spec.
"""
from __future__ import annotations

import argparse
import array
import json
import math
import struct
import sys
from pathlib import Path

EXAMPLE = {
    "root": "hero_prop",
    "max_triangles": 2500,
    "max_materials": 2,
    "max_texture": 1024,
    "require_pbr_maps": False,
    "require_tangents": False,
    "height_m": 0.45,
    "size_tolerance_m": 0.02,
    "meshes": ["hero_prop"],
    "empties": ["hook_point"],
    "positions": {"hero_prop": [0, 0, 0]},
    "position_tolerance_m": 0.005,
}
KNOWN_SPEC_KEYS = {
    "root",
    "max_triangles",
    "max_materials",
    "max_texture",
    "require_pbr_maps",
    "require_tangents",
    "length_m",
    "height_m",
    "width_m",
    "size_tolerance_m",
    "length_tolerance_m",
    "meshes",
    "empties",
    "positions",
    "position_tolerance_m",
    "parents",
    "allow_transforms",
    "allow_tiled_uvs",
    "require_uvs",
}
KIND = {5120: ("b", 1), 5121: ("B", 1), 5122: ("h", 2), 5123: ("H", 2), 5125: ("I", 4), 5126: ("f", 4)}
WIDTH = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}


def read_glb(path):
    """Parse the container without imposing the audit reader's geometry restrictions."""
    b = Path(path).read_bytes()
    if len(b) < 20 or b[:4] != b"glTF" or struct.unpack("<II", b[4:12]) != (2, len(b)):
        raise ValueError("not a complete GLB file")
    json_len, json_type = struct.unpack("<II", b[12:20])
    if json_type != 0x4E4F534A or 20 + json_len > len(b):
        raise ValueError("invalid JSON chunk in GLB")
    model = json.loads(b[20 : 20 + json_len])
    if model["asset"]["version"] != "2.0":
        raise ValueError("expected a glTF 2.0 asset")
    bin_off = 20 + json_len
    if bin_off == len(b):
        binary = b""
    else:
        if bin_off + 8 > len(b):
            raise ValueError("truncated BIN chunk header in GLB")
        bin_len, bin_magic = struct.unpack("<I4s", b[bin_off : bin_off + 8])
        if bin_magic != b"BIN\x00" or bin_off + 8 + bin_len != len(b):
            raise ValueError("invalid BIN chunk in GLB")
        binary = b[bin_off + 8 : bin_off + 8 + bin_len]
    return model, binary, len(b)


class Glb:
    def __init__(self, path: str) -> None:
        self.g, self.bin, self.total_bytes = read_glb(path)
        compressed = set(self.g.get("extensionsRequired", [])) & {
            "KHR_draco_mesh_compression",
            "EXT_meshopt_compression",
            "KHR_meshopt_compression",
            "KHR_mesh_quantization",
            "EXT_mesh_gpu_instancing",
        }
        if compressed:
            raise ValueError("unsupported geometry (%s): validate an unpacked export" % ", ".join(compressed))

    def view(self, i: int):
        v = self.g["bufferViews"][i]
        o = v.get("byteOffset", 0)
        buffer = self.g["buffers"][0]
        if "uri" in buffer or buffer["byteLength"] > len(self.bin):
            raise ValueError("external or truncated GLB buffer")
        if i < 0 or v["buffer"] != 0 or o < 0 or v["byteLength"] < 1 or o + v["byteLength"] > buffer["byteLength"]:
            raise ValueError(f"invalid or external bufferView {i}")
        return self.bin[o : o + v["byteLength"]], v.get("byteStride")

    def read(self, i: int):
        a = self.g["accessors"][i]
        if "sparse" in a or "bufferView" not in a:
            raise ValueError("sparse accessors are not supported")
        data, stride = self.view(a["bufferView"])
        code, size = KIND[a["componentType"]]
        w = WIDTH[a["type"]]
        o, step = a.get("byteOffset", 0), stride or size * w
        if i < 0 or a["count"] < 1 or step < size * w or o < 0 or o + (a["count"] - 1) * step + size * w > len(data):
            raise ValueError(f"accessor {i} out of bounds")
        if a.get("normalized"):
            raise ValueError(f"normalized accessor {i} unsupported, export floating-point attributes")
        if step == size * w:
            q = array.array(code, data[o : o + step * a["count"]])
            if sys.byteorder == "big":
                q.byteswap()
        else:
            q = [v for k in range(a["count"]) for v in struct.unpack_from("<%d%s" % (w, code), data, o + k * step)]
        if code == "f" and not all(map(math.isfinite, q)):
            raise ValueError(f"non-finite value in accessor {i}")
        return list(q) if w == 1 else list(zip(*[iter(q)] * w))


def picture_size(b: bytes):
    if b[:8] == b"\x89PNG\r\n\x1a\n":
        return struct.unpack(">II", b[16:24])
    if b[:2] == b"\xff\xd8":
        i = 2
        while i + 9 < len(b):
            if b[i] != 0xFF:
                i += 1
                continue
            m = b[i + 1]
            if 0xC0 <= m <= 0xCF and m not in (0xC4, 0xC8, 0xCC):
                h, w = struct.unpack(">HH", b[i + 5 : i + 9])
                return w, h
            i += 2 + (
                struct.unpack(">H", b[i + 2 : i + 4])[0]
                if m not in (0xFF, 0x01) and not 0xD0 <= m <= 0xD9
                else 0
            )
    return None


def matmul(a, b):
    return [[sum(a[i][k] * b[k][j] for k in range(4)) for j in range(4)] for i in range(4)]


def local(n):
    if "matrix" in n:
        m = n["matrix"]
        return [[m[c * 4 + r] for c in range(4)] for r in range(4)]
    t = n.get("translation", (0, 0, 0))
    x, y, z, w = n.get("rotation", (0, 0, 0, 1))
    s = n.get("scale", (1, 1, 1))
    r = [
        [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
        [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
        [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
    ]
    return [[r[i][j] * s[j] for j in range(3)] + [t[i]] for i in range(3)] + [[0, 0, 0, 1]]


def identity(n) -> bool:
    if "matrix" in n:
        m = local(n)
        return all(abs(m[i][j] - (i == j)) < 1e-4 for i in range(3) for j in range(3))
    q, s = n.get("rotation", (0, 0, 0, 1)), n.get("scale", (1, 1, 1))
    return all(abs(v) < 1e-4 for v in q[:3]) and abs(abs(q[3]) - 1) < 1e-5 and all(abs(v - 1) < 1e-4 for v in s)


def sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def measure(path: str):
    f = Glb(path)
    g = f.g
    out = {
        "file": path,
        "megabytes": round(f.total_bytes / 1e6, 2),
        "nodes": {},
        "duplicate_nodes": [],
        "non_triangle_primitives": 0,
        "unassigned_materials": 0,
        "materials": {},
        "images": {},
        "triangles": 0,
    }
    nodes_list = g.get("nodes", [])
    up = {c: i for i, n in enumerate(nodes_list) for c in n.get("children", [])}
    if len(up) != sum(len(n.get("children", [])) for n in nodes_list) or any(not 0 <= c < len(nodes_list) for c in up):
        raise ValueError("invalid or repeated child node")
    if g.get("scenes"):
        roots = g["scenes"][g.get("scene", 0)].get("nodes", [])
        if sorted(roots) != [i for i in range(len(nodes_list)) if i not in up]:
            raise ValueError("expected a single active scene containing all asset roots")
    world = {}

    def place(i: int, seen=None):
        if i not in world:
            seen = set() if seen is None else seen
            if i in seen:
                raise ValueError(f"cycle in node hierarchy at node {i}")
            seen.add(i)
            m = local(nodes_list[i])
            world[i] = matmul(place(up[i], seen), m) if i in up else m
        return world[i]

    lo, hi = [math.inf] * 3, [-math.inf] * 3
    for i, n in enumerate(nodes_list):
        m = place(i)
        if not all(math.isfinite(x) for row in m for x in row):
            raise ValueError(f"non-finite node transform at {i}")
        if dot(m[0], cross(m[1], m[2])) == 0:
            raise ValueError(f"singular node transform at {i}")
        if "mesh" in n and n["mesh"] < 0:
            raise ValueError(f"invalid mesh at node {i}")
        name = n.get("name", f"node{i}")
        if name in out["nodes"]:
            out["duplicate_nodes"].append(name)
            name = f"{name}#{i}"
        d = {
            "parent": nodes_list[up[i]].get("name") if i in up else None,
            "mesh": "mesh" in n,
            "identity": identity(n),
            "at": [m[0][3], -m[2][3], m[1][3]],
            "triangles": 0,
            "flipped": 0,
            "flat": 0,
            "bad_normals": 0,
            "bad_tangents": 0,
            "uv_outside": 0,
            "missing": [],
        }
        for p in g["meshes"][n["mesh"]]["primitives"] if "mesh" in n else ():
            if p.get("mode", 4) != 4:
                out["non_triangle_primitives"] += 1
                continue
            if "material" not in p:
                out["unassigned_materials"] += 1
            elif not 0 <= p["material"] < len(g.get("materials", [])):
                raise ValueError(f"invalid material on {name}")
            at = p["attributes"]
            d["missing"] += [k for k in ("NORMAL", "TANGENT", "TEXCOORD_0") if k not in at and k not in d["missing"]]
            P = f.read(at["POSITION"])
            idx = f.read(p["indices"]) if "indices" in p else list(range(len(P)))
            if len(idx) % 3 or min(idx) < 0 or max(idx) >= len(P):
                raise ValueError(f"invalid triangle indices on {name}")
            for key, kind in (("POSITION", "VEC3"), ("NORMAL", "VEC3"), ("TANGENT", "VEC4"), ("TEXCOORD_0", "VEC2")):
                if key in at:
                    acc = g["accessors"][at[key]]
                    if acc["count"] != len(P) or acc["type"] != kind:
                        raise ValueError(f"invalid {key} accessor on {name}")
            N = f.read(at["NORMAL"]) if "NORMAL" in at else None
            d["triangles"] += len(idx) // 3
            for a, b, c in zip(*[iter(idx)] * 3):
                k = cross(sub(P[b], P[a]), sub(P[c], P[a]))
                if dot(k, k) < 1e-24:
                    d["flat"] += 1
                elif N and dot(k, N[a]) + dot(k, N[b]) + dot(k, N[c]) < 0:
                    d["flipped"] += 1
            if N:
                d["bad_normals"] += sum(not abs(dot(v, v) - 1) < 0.02 for v in N)
            if "TANGENT" in at:
                d["bad_tangents"] += sum(
                    abs(dot(v, v) - 1) >= 0.02 or abs(v[3]) != 1 or (N is not None and abs(dot(v, N[i])) >= 0.02)
                    for i, v in enumerate(f.read(at["TANGENT"]))
                )
            if "TEXCOORD_0" in at:
                d["uv_outside"] += sum(
                    not (-1e-4 <= v[0] <= 1.0001 and -1e-4 <= v[1] <= 1.0001) for v in f.read(at["TEXCOORD_0"])
                )
            for q in P:
                for r in range(3):
                    v = m[r][0] * q[0] + m[r][1] * q[1] + m[r][2] * q[2] + m[r][3]
                    lo[r], hi[r] = min(lo[r], v), max(hi[r], v)
        out["triangles"] += d["triangles"]
        out["nodes"][name] = d

    if math.isfinite(lo[0]):
        out["bounds_m"] = [[lo[0], -hi[2], lo[1]], [hi[0], -lo[2], hi[1]]]
        out["size_m"] = {
            "length": hi[2] - lo[2],
            "height": hi[1] - lo[1],
            "width": hi[0] - lo[0],
        }
    else:
        out["size_m"] = {"length": 0.0, "height": 0.0, "width": 0.0}

    def unique_name(items, name):
        while name in items:
            name += "#"
        return name

    for k, im in enumerate(g.get("images", [])):
        size = picture_size(f.view(im["bufferView"])[0]) if "bufferView" in im else None
        out["images"][unique_name(out["images"], im.get("name", f"image{k}"))] = list(size) if size and min(size) else None
    for m in g.get("materials", []):
        q = m.get("pbrMetallicRoughness", {})
        maps = []
        for role, slot in (
            ("base color", q.get("baseColorTexture")),
            ("metallic-roughness", q.get("metallicRoughnessTexture")),
            ("normal", m.get("normalTexture")),
            ("occlusion", m.get("occlusionTexture")),
        ):
            if slot is None:
                continue
            index = slot["index"]
            if not 0 <= index < len(g.get("textures", [])) or not 0 <= g["textures"][index]["source"] < len(out["images"]):
                raise ValueError(f"invalid {role} texture or image reference")
            maps.append(role)
        out["materials"][unique_name(out["materials"], m.get("name", "?"))] = maps
    return out


def judge(r, s):
    rows = []

    def row(name: str, ok, text: str):
        rows.append((bool(ok), name, text))

    unknown_keys = sorted(set(s) - KNOWN_SPEC_KEYS)
    if s:
        row("spec keys", not unknown_keys, "all known" if not unknown_keys else "unknown keys: " + ", ".join(unknown_keys))

    nodes = r["nodes"]
    ms = {k: v for k, v in nodes.items() if v["mesh"]}
    total = lambda k: sum(v[k] for v in ms.values())

    empty = [name for name, v in ms.items() if not v["triangles"]]
    row("geometry", ms and not empty, f"{r['triangles']} triangles, empty meshes {empty}")
    row("unique node names", not r["duplicate_nodes"], "all unique" if not r["duplicate_nodes"] else "duplicates: " + ", ".join(r["duplicate_nodes"]))
    row("triangle primitives", r["non_triangle_primitives"] == 0, "all TRIANGLES" if r["non_triangle_primitives"] == 0 else f"{r['non_triangle_primitives']} non-triangle primitive(s)")

    if "max_triangles" in s:
        row("triangles", r["triangles"] <= s["max_triangles"], f"{r['triangles']} of {s['max_triangles']}")
    if "max_materials" in s:
        row("materials", len(r["materials"]) <= s["max_materials"], f"{len(r['materials'])} of {s['max_materials']}")
    if s.get("require_pbr_maps", False):
        row("assigned materials", not r["unassigned_materials"], f"{r['unassigned_materials']} unassigned primitives")
        row(
            "PBR maps",
            bool(r["materials"]) and all({"base color", "metallic-roughness", "normal"} <= set(v) for v in r["materials"].values()),
            "; ".join(f"{k}: {', '.join(v) or 'none'}" for k, v in r["materials"].items()) or "no materials",
        )
    if r["images"] or "max_texture" in s:
        big = {k: v for k, v in r["images"].items() if v is None or ("max_texture" in s and max(v) > s["max_texture"])}
        row(
            "textures",
            not big,
            f"{len(r['images'])} embedded, largest {max((max(v) for v in r['images'].values() if v), default=0)}"
            + (f", problem: {big}" if big else ""),
        )
    tol = s.get("size_tolerance_m", s.get("length_tolerance_m", 0.01))
    for axis in ("length", "height", "width"):
        key = f"{axis}_m"
        if key in s:
            actual = r["size_m"][axis]
            row(axis, abs(actual - s[key]) <= tol, f"{actual:.4f} m, wanted {s[key]:.4f} +- {tol:.4f}")
    if s.get("meshes") or s.get("empties"):
        lost = [n for n in s.get("meshes", []) if n not in ms] + [
            n for n in s.get("empties", []) if n not in nodes or nodes[n]["mesh"]
        ]
        row("named parts", not lost, "all present" if not lost else "missing or wrong type: " + ", ".join(lost))
    if "root" in s:
        def rooted(n):
            seen = set()
            while n in nodes and n != s["root"]:
                if n in seen:
                    return False
                seen.add(n)
                n = nodes[n]["parent"]
            return n == s["root"]

        stray = [n for n in nodes if not rooted(n)]
        row("hierarchy", s["root"] in nodes and not stray, f"under {s['root']}" if not stray else "outside: " + ", ".join(stray))
    if "parents" in s:
        wrong = [n for n, parent in s["parents"].items() if n not in nodes or nodes[n]["parent"] != parent]
        row("part parents", not wrong, "all matched" if not wrong else "wrong parent: " + ", ".join(wrong))
    turned = [n for n, v in nodes.items() if not v["identity"] and n not in s.get("allow_transforms", [])]
    row("applied transforms", not turned, f"exceptions: {s.get('allow_transforms', [])}" if not turned else "not applied: " + ", ".join(turned))
    if s.get("positions"):
        ptol = s.get("position_tolerance_m", 0.005)
        off = [n for n, p in s["positions"].items() if n not in nodes or math.dist(nodes[n]["at"], p) > ptol]
        row("pivots", not off, f"{len(s['positions'])} aligned" if not off else "off: " + ", ".join(off))
    req_attrs = ["NORMAL"]
    if s.get("require_tangents"):
        req_attrs.append("TANGENT")
    if s.get("require_uvs", True) or s.get("require_pbr_maps"):
        req_attrs.append("TEXCOORD_0")
    missing_map = {k: [a for a in v["missing"] if a in req_attrs] for k, v in ms.items()}
    missing_map = {k: v for k, v in missing_map.items() if v}
    row("mesh attributes", not missing_map, ", ".join(req_attrs) if not missing_map else str(missing_map))
    row("flipped triangles", total("flipped") == 0, str(total("flipped")))
    row("zero-area triangles", total("flat") == 0, str(total("flat")))
    row("unit normals", total("bad_normals") + total("bad_tangents") == 0, f"{total('bad_normals')} bad normals, {total('bad_tangents')} bad tangents")
    if not s.get("allow_tiled_uvs"):
        row("UVs in 0-1", total("uv_outside") == 0, f"{total('uv_outside')} outside")
    return rows


def read_spec(path):
    if not path:
        return {}
    with open(path, encoding="utf-8") as sf:
        spec = json.load(sf)
    if not isinstance(spec, dict):
        raise ValueError("spec must be a JSON object")
    for key in spec.keys() & KNOWN_SPEC_KEYS:
        value = spec[key]
        if key == "root":
            valid = isinstance(value, str) and value
        elif key in {"meshes", "empties", "allow_transforms"}:
            valid = isinstance(value, list) and all(isinstance(n, str) and n for n in value)
        elif key == "parents":
            valid = isinstance(value, dict) and all(isinstance(n, str) and n for n in value.values())
        elif key == "positions":
            valid = isinstance(value, dict) and all(
                isinstance(p, list) and len(p) == 3 and all(type(x) in (int, float) and math.isfinite(x) for x in p)
                for p in value.values()
            )
        elif key.startswith(("allow_", "require_")):
            valid = isinstance(value, bool)
        elif key.startswith("max_"):
            valid = type(value) is int and value >= 0
        else:
            valid = type(value) in (int, float) and math.isfinite(value) and value >= 0
        if not valid:
            raise ValueError(f"invalid spec value for {key}")
    return spec


def lod_checks(base, previous, current, base_spec, spec):
    before, after = previous["triangles"], current["triangles"]
    yield after < before, "LOD triangles", f"{before} -> {after}"
    tol = spec.get("size_tolerance_m", spec.get("length_tolerance_m", 0.01))
    if "bounds_m" in current and "bounds_m" in base:
        delta = max(abs(x - y) for p, q in zip(base["bounds_m"], current["bounds_m"]) for x, y in zip(p, q))
        yield delta <= tol, "LOD bounds", f"max shift {delta:.6f} m, limit {tol} m"
    for name in base_spec.get("positions", {}):
        a, b = base["nodes"].get(name), current["nodes"].get(name)
        present = bool(a and b and a["mesh"] == b["mesh"] and a["parent"] == b["parent"])
        if present:
            drift = math.dist(a["at"], b["at"])
            yield drift <= spec.get("position_tolerance_m", 0.005), "LOD pivot", f"{name} drift {drift:.6f} m"
        else:
            yield False, "LOD pivot", f"{name} missing or wrong type/parent"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("glb", nargs="?")
    ap.add_argument("--spec", help="JSON spec file (see --example-spec)")
    ap.add_argument("--json", help="write full JSON report to this path")
    ap.add_argument("--lod", nargs=2, metavar=("GLB", "SPEC"), action="append", default=[],
                    help="also check a lower detail file and its spec, repeat from nearest to farthest")
    ap.add_argument("--example-spec", action="store_true")
    a = ap.parse_args()
    if a.example_spec:
        print(json.dumps(EXAMPLE, indent=2))
        return 0
    if not a.glb:
        ap.error("give a .glb file")
    files = [(a.glb, a.spec), *a.lod]
    if a.json and any(Path(a.json).resolve() == Path(p).resolve() for pair in files for p in pair if p):
        ap.error("--json must differ from all input files")
    reports = []
    try:
        for path, spec_path in files:
            r, spec = measure(path), read_spec(spec_path)
            rows = judge(r, spec)
            if reports:
                rows.extend(lod_checks(reports[0], reports[-1], r, base_spec, spec))
            else:
                base_spec = spec
            r["checks"] = [{"ok": o, "name": n, "detail": t} for o, n, t in rows]
            reports.append(r)
            print(path)
            for n, v in r["nodes"].items():
                print(f"{n:<18} parent {(v['parent'] or '-'):<10} {v['triangles']:6d} tris  at x {v['at'][0]:+.4f} y {v['at'][1]:+.4f} z {v['at'][2]:+.4f}")
            print(f"size {r['size_m']['length']:.4f}L x {r['size_m']['height']:.4f}H x {r['size_m']['width']:.4f}W m | {r['megabytes']:.2f} MB")
            for ok, name, text in rows:
                print(f"{'PASS' if ok else 'FAIL'}  {name:<20} {text}")
        if a.json:
            if a.lod:
                reports[0]["lods"] = reports[1:]
            with open(a.json, "w", encoding="utf-8") as f:
                json.dump(reports[0], f, indent=2, allow_nan=False)
    except (OSError, ValueError, KeyError, IndexError, TypeError, AttributeError, OverflowError, struct.error) as e:
        print(f"cannot process {path}: {e}", file=sys.stderr)
        return 2
    return 0 if all(c["ok"] for r in reports for c in r["checks"]) else 1


if __name__ == "__main__":
    sys.exit(main())
