# /// script
# requires-python = ">=3.11"
# dependencies = ["pillow>=10.1"]
# ///
"""Refresh a project-local thumbnail catalog, or search it without writing."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from urllib.parse import quote

from PIL import Image, ImageOps


INDEX = Path(".asset-index")
THUMBS = INDEX / "thumbs"
RENDER = Path(__file__).with_name("inspect_model.py").resolve()
RIGHTS = ("modify", "runtime", "source")
TEXT = {"name", "origin", "license", "attribution", "source", "scale", "cost", "engine_capture"}
LISTS = {"aliases", "tags", "variants", "anchors"}
SIZE = 192


def metadata(path):
    sidecar = path.with_name(path.name + ".asset.json")
    if sidecar.is_symlink():
        raise ValueError(f"expected a regular file at {sidecar}")
    data = json.loads(sidecar.read_text("utf-8")) if sidecar.exists() else {}
    if not isinstance(data, dict) or data.keys() - TEXT - LISTS - {"rights"}:
        raise ValueError(f"invalid fields in {sidecar}")
    for field in TEXT & data.keys():
        if not isinstance(data[field], str) or not data[field].strip():
            raise ValueError(f"{field} must be nonempty text")
    for field in LISTS & data.keys():
        if not isinstance(data[field], list) or not all(isinstance(s, str) for s in data[field]):
            raise ValueError(f"{field} must be a list of strings")
    rights = data.get("rights", {})
    if (not isinstance(rights, dict) or rights.keys() - set(RIGHTS)
            or any(v is not None and not isinstance(v, bool) for v in rights.values())):
        raise ValueError(f"expected true, false or null for each of {RIGHTS}")
    missing = {"", "?", "unknown", "未知"}
    if any(rights.values()) and any(data.get(k, "").strip().lower() in missing for k in ("origin", "license")):
        raise ValueError("record origin and license before granting permissions")
    return {"name": path.stem, "rights": {}, **data}


def render_glb(path, output):
    from check_glb import read_glb

    # An external dependency would escape the content hash and could read unrelated files.
    model, _, _ = read_glb(path)
    for group in ("buffers", "images"):
        for item in model.get(group, []):
            if not isinstance(item, dict):
                raise ValueError(f"invalid entry in {group}")
            uri = item.get("uri")
            if "uri" in item and not (isinstance(uri, str) and uri.startswith("data:") and ";base64," in uri):
                raise ValueError("use a self-contained GLB with embedded buffers and textures")
    run = subprocess.run(
        ["blender", "-b", "--factory-startup", "--disable-autoexec", "-t", "4",
         "--python-exit-code", "2", "-P", RENDER, "--", path.resolve(), output.resolve(),
         "--render", "material", "--views", "quarter", "--size", str(SIZE), "--samples", "4"],
        capture_output=True, text=True, errors="replace", timeout=180,
    )
    if run.returncode:
        raise ValueError(f"Blender failed: {(run.stdout + run.stderr)[-600:]}")
    return output / "quarter.png"


def thumbnail(path, digest):
    model = path.suffix.lower() == ".glb"
    kind = "model" if model else "image"
    target = THUMBS / f"{kind}-{digest}.png"
    if target.is_symlink():
        raise ValueError(f"unexpected symlink at {target}")
    if target.is_file():
        try:
            with Image.open(target, formats=["PNG"]) as cached:
                cached.verify()
            return target, False
        except (OSError, SyntaxError):
            pass
    with TemporaryDirectory(dir=INDEX) as tmp:
        source = render_glb(path, Path(tmp) / "render") if model else path
        with Image.open(source, formats=["PNG", "JPEG", "WEBP"]) as image:
            preview = ImageOps.exif_transpose(image)
            if image.format == "PNG" and preview.mode in ("I", "I;16"):
                preview = preview.convert("I").point(lambda x: x / 257).convert("L")
            preview = preview.convert("RGBA")
            preview.thumbnail((SIZE, SIZE), Image.Resampling.LANCZOS)
            if not preview.getbbox():
                raise ValueError("empty transparent thumbnail")
            temp = Path(tmp) / "preview.png"
            preview.save(temp)
            temp.replace(target)
    return target, True


def entry(path):
    if path.resolve() != Path.cwd() / path or not path.is_file():
        raise ValueError(f"expected a local asset at {path}")
    with path.open("rb") as source:
        digest = hashlib.file_digest(source, "sha256").hexdigest()
    return {"path": path.as_posix(), "sha256": digest, **metadata(path)}


def files(roots):
    def scan_error(error):
        raise error

    for root in roots:
        if (root.is_absolute() or any(p.startswith(".") for p in root.parts)
                or not root.is_dir() or root.resolve() != Path.cwd() / root):
            raise ValueError(f"expected a project-relative asset directory: {root}")
        for folder, dirs, names in os.walk(root, onerror=scan_error):
            dirs[:] = [d for d in dirs if not d.startswith(".")]
            for name in names:
                path = Path(folder) / name
                if name.startswith(".") or path.is_symlink():
                    continue
                if path.suffix.lower() in {".glb", ".png", ".jpg", ".jpeg", ".webp"}:
                    yield path


def label(value):
    return re.sub(r"([\\|\x60*_\[\]<>])", r"\\\1", " ".join(value.split()))


def catalog(rows):
    lines = ["# Asset previews", "", "Blender previews and image samples. Check the engine capture before reuse.",
             "", "| Preview | Asset | License | Modify | Runtime | Source |", "|---|---|---|---|---|---|"]
    for row in rows:
        thumb = Path(row["thumbnail"]).relative_to(INDEX).as_posix()
        rights = " | ".join({True: "yes", False: "no", None: "?"}[row["rights"].get(k)] for k in RIGHTS)
        lines.append(f"| ![]({thumb}) | [{label(row['name'])}](../{quote(row['path'])}) "
                     f"| {label(row.get('license', '?'))} | {rights} |")
    return "\n".join(lines) + "\n"


def refresh(roots):
    paths = sorted(set(files(roots)))
    for directory in INDEX, THUMBS:
        if directory.is_symlink():
            raise ValueError(f"unexpected symlink at {directory}")
        directory.mkdir(exist_ok=True)
    ignore = INDEX / ".gitignore"
    if not ignore.exists() and not ignore.is_symlink():
        with ignore.open("x", encoding="utf-8") as file:
            file.write("*\n")
    rows, generated, failures = [], 0, 0
    for path in paths:
        try:
            row = entry(path)
            target, created = thumbnail(path, row["sha256"])
            generated += created
            rows.append({**row, "thumbnail": target.as_posix()})
        except (OSError, ValueError, KeyError, TypeError, subprocess.TimeoutExpired, Image.DecompressionBombError) as exc:
            print(f"{path}: {exc}", file=sys.stderr)
            failures += 1
    with TemporaryDirectory(dir=INDEX) as tmp:
        output = {"index.json": json.dumps(rows, ensure_ascii=False, indent=2) + "\n", "catalog.md": catalog(rows)}
        for name, content in output.items():
            temp = Path(tmp) / name
            temp.write_text(content, "utf-8")
            temp.replace(INDEX / name)
    live = {Path(r["thumbnail"]) for r in rows}
    for old in THUMBS.glob("*.png"):
        if old not in live and re.fullmatch("(model|image)-[0-9a-f]{64}", old.stem):
            old.unlink()
    print(f"{len(rows)} indexed, {generated} new thumbnails, {failures} failed")
    return int(bool(failures))


def find(words, allowed):
    if INDEX.is_symlink() or (INDEX / "index.json").is_symlink():
        raise ValueError("expected a local index")
    rows = json.loads((INDEX / "index.json").read_text("utf-8"))
    matches = []
    for row in rows:
        terms = [row["name"], row["path"], *(item for key in LISTS for item in row.get(key, []))]
        if not all(any(w.casefold() in term.casefold() for term in terms) for w in words):
            continue
        if not all(row["rights"].get(key) is True for key in allowed):
            continue
        path = Path(row["path"])
        if path.is_absolute() or ".." in path.parts or {**entry(path), "thumbnail": row["thumbnail"]} != row:
            raise ValueError(f"stale entry for {path}, refresh the index")
        matches.append(row)
    print(json.dumps(matches, ensure_ascii=False, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    update = commands.add_parser("refresh", help="replace the catalog with the complete set of roots")
    update.add_argument("roots", type=Path, nargs="+")
    search = commands.add_parser("find", help="print matching entries as JSON")
    search.add_argument("words", nargs="*")
    search.add_argument("--allow", choices=RIGHTS, action="append", default=[])
    args = parser.parse_args()
    try:
        if args.command == "refresh":
            return refresh(args.roots)
        find(args.words, args.allow)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    raise SystemExit(main())
