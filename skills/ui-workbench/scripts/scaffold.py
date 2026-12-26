#!/usr/bin/env python3
"""Write the shell of a ui-workbench site.

One HTML file for 2 to 10 designs. Browse groups of up to four, compare any
two side by side or with a slider, and try one at a time. Every design
gets an interaction kit
(data-toggle, data-set, data-bind, data-busy, data-toast), with scenarios, linked
or separate clicks, and an audit for dead controls. Light and dark, each design
drawn at the app's window size, and a Pick panel. Each option gets an empty
render function to fill in by hand.
"""
import argparse
import base64
import html
import json
import random
import re
import sys
from datetime import date
from pathlib import Path

TEMPLATE = Path(__file__).with_name("template.html")
LICENSE = TEMPLATE.parent.parent / "LICENSE"
MIN_OPTIONS, MAX_OPTIONS = 2, 10
MAX_BASELINE_BYTES = 4 * 1024 * 1024
DEFAULT_SANS = 'ui-sans-serif, -apple-system, "SF Pro Text", system-ui, sans-serif'
DEFAULT_SUBTITLE = "Try the same action in each design, compare two, then pick one to build."
IMAGE_TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}
THEMES = {"both": ["dark", "light"], "dark": ["dark"], "light": ["light"]}


def fail(message):
    sys.exit(f"scaffold: {message}")


def parse_option(text):
    """`a|Short name|The idea in one sentence.`"""
    parts = [part.strip() for part in text.split("|")]
    if len(parts) != 3 or not all(parts):
        fail(f"--option must be 'id|name|idea', got {text!r}")
    option_id, name, idea = parts
    if not re.fullmatch(r"[a-z]", option_id):
        fail(f"option id must be one lower-case letter (a-z), got {option_id!r}")
    return {"id": option_id, "name": name, "idea": idea, "points": [], "cost": "", "traits": {}}


def parse_size(text):
    match = re.fullmatch(r"(\d{3,4})x(\d{3,4})", text.lower().replace("×", "x"))
    if not match or min(map(int, match.groups())) < 1:
        fail(f"--size must look like 1100x660, got {text!r}")
    return {"w": int(match[1]), "h": int(match[2])}


def slugify(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:48] or "demo"


def js_literal(value):
    """Keep script data inert even when labels contain HTML."""
    return json.dumps(value, indent=2, ensure_ascii=False).replace("<", "\\u003c")


def js_template_text(text):
    """Text safe inside a JS template literal that becomes HTML."""
    return html.escape(text).replace("\\", "\\\\").replace("`", "\\`").replace("${", "\\${")


def render_stub(option):
    letter = option["id"].upper()
    title = f"{letter} · {js_template_text(option['name'])}" if "name" in option else letter
    return (
        f"// Option {letter}\n"
        f"function render_{option['id']}() {{\n"
        f"  return `<div class=\"todo\" data-todo>{title}"
        f"<small>Draw this option in render_{option['id']}()</small></div>`;\n"
        f"}}"
    )


def read_image(path, flag):
    if not path.is_file():
        fail(f"{flag} {path} not found")
    mime = IMAGE_TYPES.get(path.suffix.lower())
    if mime is None:
        fail(f"{flag} must be one of {', '.join(IMAGE_TYPES)}, got {path.suffix}")
    data = path.read_bytes()
    if len(data) > MAX_BASELINE_BYTES:
        fail(f"{flag} is {len(data) // 1024} KB; keep it under {MAX_BASELINE_BYTES // 1024} KB (capture at 1x or crop)")
    return f"data:{mime};base64,{base64.b64encode(data).decode('ascii')}"


def baseline_js(images):
    """images: {"any" | "dark" | "light": Path}. Today shows the one for the current theme."""
    if not images:
        return ""
    flags = {"any": "--baseline", "dark": "--baseline-dark", "light": "--baseline-light"}
    uris = {key: read_image(path, flags[key]) for key, path in images.items()}
    return (
        "\n// Today: the current screen, captured before any design was drawn, per theme when there are two.\n"
        f"const BASELINE = {json.dumps(uris)};\n"
        "function render_today() {\n"
        "  const src = BASELINE[document.documentElement.dataset.theme] || BASELINE.any || Object.values(BASELINE)[0];\n"
        '  return `<img class="baseline" src="${src}" alt="Today: the current screen">`;\n'
        "}\n"
    )


def font_parts(font):
    if not font:
        return "", DEFAULT_SANS
    if not re.fullmatch(r"[A-Za-z0-9 ]{2,40}", font):
        fail(f"--font must be a Google Fonts family name, got {font!r}")
    family = font.strip().replace(" ", "+")
    link = (
        '<link rel="preconnect" href="https://fonts.googleapis.com">\n'
        '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>\n'
        f'<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family={family}:wght@400;500;600&display=swap">'
    )
    return link, f'"{font.strip()}", {DEFAULT_SANS}'


def build(args):
    options = [parse_option(text) for text in args.option]
    if not MIN_OPTIONS <= len(options) <= MAX_OPTIONS:
        fail(f"give {MIN_OPTIONS} to {MAX_OPTIONS} --option values, got {len(options)}")
    ids = [option["id"] for option in options]
    if len(set(ids)) != len(ids):
        fail(f"option ids repeat: {ids}")
    originals = []
    if args.blind:
        originals = options
        random.SystemRandom().shuffle(originals)
        options = [{"id": chr(ord("a") + i)} for i in range(len(originals))]
    elif args.recommend:
        if args.recommend not in ids:
            fail(f"--recommend {args.recommend!r} is not one of {ids}")
        for option in options:
            option["recommended"] = option["id"] == args.recommend

    # Spread the remainder across groups so no candidate is shown alone.
    groups = (len(options) + 3) // 4
    for i, option in enumerate(options):
        option["page"] = 1 + i * groups // len(options)

    scenes = {}
    for item in args.scene:
        name, _, path = item.partition("=")
        name = name.strip()
        if not name or not path or name in scenes:
            fail(f"--scene needs a unique 'name=path', got {item!r}")
        scenes[name] = read_image(Path(path), "--scene")

    images = {key: path for key, path in
              (("any", args.baseline), ("dark", args.baseline_dark), ("light", args.baseline_light)) if path}
    if args.blind:
        images.clear()
    all_options = list(options)
    if images:
        all_options.insert(0, {"id": "today", "name": "Today", "idea": "What ships now.",
                               "points": [], "cost": "Nothing to build.", "traits": {}})

    font_link, sans = font_parts(args.font)
    size = parse_size(args.size)
    if args.round < 1:
        fail(f"--round must be 1 or more, got {args.round}")
    demo_slug = slugify(args.out.stem) if re.search(r"[a-z0-9]", args.out.stem.lower()) else slugify(args.title)
    demo = {"title": args.title, "slug": None if args.blind else demo_slug, "size": size,
            "themes": THEMES[args.themes], "round": args.round, "date": date.today().isoformat(),
            "blind": args.blind, "groups": groups}
    render_map = ", ".join(f"{option['id']}: render_{option['id']}" for option in all_options)

    replacements = {
        "{{LICENSE}}": LICENSE.read_text(encoding="utf-8").strip(),
        "{{NAME}}": html.escape(args.title if args.blind else args.name or args.title),
        "{{TITLE}}": html.escape(args.title),
        "{{ROUND}}": str(args.round),
        "{{SUBTITLE}}": "Blind review · Try the same action in each design, then pick a code." if args.blind else html.escape(args.subtitle),
        "{{FONT_LINK}}": font_link,
        "{{SANS}}": sans,
        "{{W}}": str(size["w"]),
        "{{H}}": str(size["h"]),
        "{{DEMO_JSON}}": js_literal(demo),
        "{{OPTIONS_JSON}}": js_literal(all_options),
        "{{BASELINE_JS}}": baseline_js(images),
        "{{SCENES_JSON}}": js_literal(list(scenes.items())),
        "{{RENDERS}}": "\n\n".join(render_stub(option) for option in options),
        "{{RENDER_MAP}}": render_map,
    }
    page = TEMPLATE.read_text(encoding="utf-8")
    page = re.sub(r"\{\{[A-Z_]+\}\}", lambda m: replacements[m[0]], page)
    return page, options, originals


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", required=True, type=Path, help="the .html file to write")
    parser.add_argument("--title", required=True, help="the open question, as the page heading")
    parser.add_argument("--name", help="2 to 4 word page title for the browser tab (default: --title)")
    parser.add_argument("--subtitle", default=DEFAULT_SUBTITLE)
    parser.add_argument("--option", action="append", default=[], metavar="ID|NAME|IDEA",
                        help="one per option, 2 to 10, e.g. 'a|Sidebar swaps|The sidebar turns into the page list.'")
    parser.add_argument("--blind", action="store_true",
                        help="shuffle and print a private key for anonymous review, omitting recommendations and Today")
    parser.add_argument("--recommend", metavar="ID", help="the option you recommend")
    parser.add_argument("--size", default="1100x660", help="window size the options are drawn at")
    parser.add_argument("--themes", choices=sorted(THEMES), default="both")
    parser.add_argument("--font", help="Google Fonts family the project uses, e.g. Geist")
    parser.add_argument("--scene", action="append", default=[], metavar="NAME=PATH",
                        help="HUD-free gameplay still behind every prototype, repeat to compare lighting")
    parser.add_argument("--baseline", type=Path, help="screenshot of the screen today, shown first as 'Today'")
    parser.add_argument("--baseline-dark", type=Path, help="today in dark, when the project has both themes")
    parser.add_argument("--baseline-light", type=Path, help="today in light, when the project has both themes")
    parser.add_argument("--round", type=int, default=1, help="iteration number shown in the masthead")
    parser.add_argument("--force", action="store_true", help="overwrite an existing file")
    args = parser.parse_args()

    if args.out.suffix.lower() != ".html":
        fail("--out must end in .html")
    if args.out.exists() and not args.force:
        fail(f"{args.out} exists. Make a new round (<slug>-r2.html) or pass --force")

    page, options, originals = build(args)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(page, encoding="utf-8")

    stubs = ", ".join(f"render_{option['id']}()" for option in options)
    print(f"wrote {args.out} ({len(page) // 1024} KB, {len(options)} options)")
    if args.blind:
        print("Private key for the author only (keep this outside the review file)")
        for option, original in zip(options, originals):
            print(f"{option['id'].upper()} <- {original['id']} · {json.dumps(original['name'], ensure_ascii=False)}")
    else:
        print("Fill points, cost and traits in OPTIONS.")
    print(f"Draw {stubs} with project tokens and wire every control.")
    print("Open with ?audit=1 and play through every design in each group.")


if __name__ == "__main__":
    main()
