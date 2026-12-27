---
name: ui-workbench
description: Design or verify HUDs, menus, quick slots, equipment wheels, inventories, in-world displays and resume transitions. Compare 2–10 playable options over gameplay captures in one HTML file, optionally blind, or implement the selected UI in play.
---

# UI workbench

Frame one choice around a player action, such as healing during a chase without losing sight of the exit. Answer advice-only questions in chat. For a settled design or a local fix, go directly to [implementation](#carry-the-pick-into-the-game). For a flow-only comparison keep the approved look.

For equipment or continuing a save, use the matching [game scenarios](references/game-scenarios.md) even for a settled design. Preserve approved bindings and display policy. Test discovery with the ordinary HUD before showing instructions to the tester.

For open choices in layout, scene dressing or copy, apply [antialgorithm](../antialgorithm/SKILL.md) when available. Keep approved references, controls and legibility fixed.

## Fix the comparison

- Inspect the current screen, input mappings, and project design rules. Hold game tokens, copy, camera, resolution, UI scale, and pause rules fixed.
- For overlays, start every option from the same permitted gameplay capture with fixed camera and scale, comparing target occlusion on busy and quiet backgrounds. For an open visual direction, [generate matched concepts](references/visual-targets.md#make-matched-concepts) before building the playable options. Stop after the requested deliverable for concept-only work.
- Pick matching rows in [game scenarios](references/game-scenarios.md). Define entry, success, cancellation, and return to play with identical synthetic data across 2 to 4 scenarios, including one failure or interruption.
- Honor requested candidate counts and project rules. Vary structure, navigation, or player actions. Choose 3 to 5 criteria that can change the decision.

## Build the comparison

Run `scaffold.py` with Python's standard library from the receiving project, keeping demos outside game sources.

```bash
uv run --no-project python .agents/skills/ui-workbench/scripts/scaffold.py \
  --out docs/demos/heal.html --title "How do I heal during a chase?" --size 1920x1080 \
  --option "a|Quick slot|Use a pinned item directly." \
  --option "b|Belt|Choose an item from a compact strip." --recommend a
```

- Repeat `--option` for each alternative in the same file. Pass `--blind` at generation time for [blind review](#blind-review).
- In named comparisons, pass a sanitized capture of the current screen via `--baseline` or per-theme flags, and add HUD-free overlay frames via repeated `--scene "Day=day.png"`. Compare against Today only on a matching frame, label synthetic backgrounds or missing captures, and omit `--font` to prevent remote requests.
- Edit the generated HTML following its inline comments for tokens, `OPTIONS`, `state`, `SCENARIOS`, and the interaction kit. Scope custom CSS to prototypes, escape interpolated text with `esc()`, fill the same traits for every named option including Today, and wire buttons per [input checks](references/game-scenarios.md#inputs). Keep earlier rounds intact with `<slug>-r2.html` and `--round 2`.

## Blind review

For static concepts, use [matched anonymous images](references/visual-targets.md#make-matched-concepts) and score only what the stills show. The following checks apply to playable comparisons.

- Use a neutral filename, title, scene names, and scenario names. Keep the private mapping printed by `--blind` in the terminal outside the review file until all scores are recorded, implement each candidate under its assigned code such as `render_a()`, and never regenerate after mapping because regeneration reshuffles codes.
- Exclude names, identifying comments, tradeoffs, Today and recommendations. Inspect source, DOM and captures. Check there is no saved preference or default selection.
- Give independent reviewers only the neutral task, criteria, and playable HTML. Have them test every group, score each code, and return observations and a pick before reveal, then map scores back to original candidates.

## Test and present

Open the local HTML directly in a browser, using Playwright when available, test every supported theme, and inspect captures.

1. In `?view=all&audit=1`, verify scenario switches and Reset initialize all prototypes in both modes. Act inside one prototype and switch groups to confirm Linked shares state across options and Separate isolates it. Visit every group such as `?view=all&page=2&audit=1` and require an empty `window.uiWorkbench.audit()`, zero `.missing` placeholders or cells, and zero console errors. Because `audit()` checks wiring in the current DOM only, check every group and test behavior separately.
2. In One at a time, walk every option from entry to outcome, cancel, and Reset. Verify visible outcomes such as inventory, balance, or selection, fire hotkeys immediately after Reset and while typing, repeat a press during a pending `data-busy` action, and verify rejections show a reason without a toast or success state.
3. In Compare two with the slider on the same frame, including a cross-group pair such as `?view=compare&left=a&right=j` for 10 designs, verify Tab navigation across covered controls per [input checks](references/game-scenarios.md#inputs). Check 375 px width for horizontal page overflow. Verify native legibility at target viewport and device scale 1 via `?view=focus&option=a&capture=1&scene=Day`, which hides workbench chrome. Save group overviews and deciding states beside the HTML.

Link the HTML and captures, state the trial action, and list untested devices or scenarios. In named comparisons or after reveal, summarize cost and trade-offs and recommend one option with its drawback. Leave game code untouched until the owner or delegated authority selects a design.

## Carry the pick into the game

Summarize the pick and test cases in handoff, writing a decision file only when requested or required. Stop here for prototype-only requests. For implementation, [rebuild the selected UI from live state](references/visual-targets.md#rebuild-and-compare-in-engine), run [in-game checks](references/game-scenarios.md#in-game-checks), and report engine evidence separately from browser results.
