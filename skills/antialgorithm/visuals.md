# antialgorithm: visuals

Read this with [SKILL.md](SKILL.md) for posters, covers, promo images, layouts, icons, SVGs, and interfaces. All `SKILL.md` rules still apply.

## Look and method

- Reject the zero-instruction default look: default palette, layout, lighting, pose, or framing.
- Derive the look from the subject's material, place, time, and mood. Let one strong decision lead instead of mixing competing safe choices. Center, balance, and smooth only by choice, never by habit.
- Interfaces follow [Interfaces](#interfaces) below. When another skill or tool owns pixel art or block-model drawing, use this skill only for subject, palette, and composition.
- Replace AI finish, meaning smooth gradients, soft glow, exact geometry, identical tiles, uniform clean edges, even spacing, one default font, and uniform polish, with sparse, authentic marks from the seed or subject's method rather than a noise filter laid over clean art:
  - Print and paint: few inks, misregistration, uneven ink, broken edges, paper grain.
  - Screens and machines: pixel or dot grid, scan lines, bleed and bloom, faded bands, color banding, native machine font.
  - Camera and science: sensor noise, light falloff, focus or motion blur, instrument false color, camera crop.
  - Material and light: physical seams, joints, thickness, and material-accurate refraction, reflection, or glow.
- Keep naturally clean methods such as glossy renders, CAD drawings, and spreadsheet charts clean, letting lighting, grid, and native conventions identify them.
- Never add hand-drawn wobble to non-hand methods such as LED boards, x-rays, or 3D renders. Check at icon size to confirm the method reads instead of collapsing into flat vector art.

## Hand-made geometry and rough.py

For hand-made methods, put the hand into the geometry itself:

- Drift points slightly off exact lines and curves, vary stroke weight, and use blunt or overshooting ends.
- Vary spacing, length, and angle across repeated marks such as hatching, dots, stripes, and tiles.
- Offset shapes slightly from the grid, let fills misregister slightly from outlines, and place layout by eye instead of equal columns and gaps.
- Draw, cut, stamp, or edge-break letters with slight baseline and spacing drift instead of a rigid system font row.
- Inspect at full size. Plotted lines, computed curves, or typed text still read as machine-made despite added grain.

Generate repeated marks with a short script instead of hand-typing coordinates, and keep SVGs under about 200 KB. For hand-made SVG methods only, such as print, paint, cut paper, stamps, chalk, and ink, run `python3 scripts/rough.py in.svg out.svg [--amount 1.0] [--seed N]` relative to this skill folder as a starting pass. It roughens vector shapes and shakes text while keeping small text calmer, leaves `<pattern>` tiles exact, and skips elements with `data-rough="off"`.

## Legibility, type, and check.py

- Keep functional parts whole, clear, uncut, and uncovered: readable text, pressable targets, recognizable silhouettes, and key details. Restrict roughness to non-critical areas.
- Integrate type into the image instead of floating labels on top, allowing crop, crowding, or rotation when it serves the piece. Delete purely decorative shapes, glows, frames, or icons.
- Before showing an SVG, run `python3 scripts/check.py file.svg`, which needs `numpy`, `Pillow`, and either `rsvg-convert` or `cairosvg`. Fix every reported problem including edge clipping, overlap, low contrast, tiny text, and missing CJK fonts, rerun until clean, and inspect both `full.png` and `small.png` yourself. Inspect `<path>`-outlined letters and text overflowing its own box by eye because `check.py` misses them. For non-SVG formats or when no SVG renderer is installed, render full and icon sizes and run the same checks by eye.

## Interfaces

Reject the default UI shell: a top bar with search, bell, and avatar, a sidebar, a stat card row, a rounded panel grid, chips, progress bars, a table, and one accent on dark or white. Explore only layers left open in the brief, holding approved art direction, readability, and control behavior fixed.

1. Build the layout around the single question the user opens the screen to answer. Bring back cards, tables, or panels only when this case needs them.
2. Let the method's own physics carry state, such as light and dark, ink and paper, worn and new, or on and off, rather than arbitrary color swaps.
3. Pair poster-scale statements or markers with small exact data, using subject-derived colors with clear semantic meaning such as hour, zone, or state.

Keep working parts crisp: align data to its axis, keep labels inside bounds, keep buttons plain and pressable, keep small text legible, and keep roughness or silhouettes behind data.

When the subject is fixed and the look is open, roll a visual seed with `--keep` for fixed axes. Skip rolling if the look is approved, and pass `--no-log` for advice or read-only reviews.

Follow standing visual rules such as gray-only interfaces and name the rule when it produces a plain result. Lift a rule for one piece only when the user explicitly asks for what it forbids, and state that exception.

For interface SVGs, pass `--min-text 0.6` to `check.py` instead of the `1.2` poster default, and allow extra runtime when many `<text>` labels exist.
