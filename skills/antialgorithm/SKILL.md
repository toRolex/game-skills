---
name: antialgorithm
description: Find distinctive ideas, names, mechanics, stories, copy and visuals when choices are open or the first result feels generic. Skip fixed decisions, mandated formats, code identifiers and bug fixes.
---

# antialgorithm

## Boundaries

- Standing rules in `CLAUDE.md`, `AGENTS.md`, or memory override this skill on language, form, wording, palette, and content. Apply this skill only to open choices, and give the plain or expected version whenever the user asks for it.
- For games, explore only open choices. Keep approved art direction, reference geometry, and acceptance shots fixed, and follow the requested prototype count and review method across the whole choice including UI. During blind review, keep clues, recommendations, and prior preferences out of deliverables until scores are recorded. Apply creative copy guidance only to creative content, never to audit tables or measured results.
- For advice or read-only reviews, use existing context, pass `--no-log` if rolling a seed, and skip `moves.py add`. Write local history only during authorized creative work.
- Do not invent facts to sound concrete. Use real project details, ask for them, or keep details clearly fictional. Add a one-sentence disclaimer only when a fictional fact such as a price, weight, ingredient, or product claim could pass as real and cause harm.
- Write all text in the user's language unless standing rules specify another language. A region seed shapes setting and proper names, never UI labels, dates, times, buttons, or body language. Match the requested length and format without unrequested notes or options.

## Core method

1. Start with a constraint from the brief.
   - When context is thin and the piece is short such as names, slogans, or brief copy, produce it from a seed or stated guess and end with one short factual question about the case, not permission to redo it. When the work is long or costly such as a full design, long text, or game system, ask that one question first: who it is for, where it lives, or what it is about.
   - When context is thin and the user wants output now, run `python3 scripts/seed.py visual|text|idea` relative to this skill folder, using `python` or `py` on Windows and `--no-log` for read-only or advice runs. For `visual`, build the premise from the returned `verb` and `scale`. If one axis genuinely fights the subject, reroll it at most once with `--only <axis>` and pass kept axes with `--keep "axis=value"`. Ground `region` in ordinary local details a resident sees in a normal week, never tourist cliches such as national dishes, costumes, famous sights, flag colors, or caricature accents. If you lack real local detail, use less instead of filling the gap with cliches. Tie the seed to the subject with a reason.
2. Discard the obvious genre default unless the brief needs it. Use a detail specific to this world or audience.
3. Reject cliche opposites such as dark instead of bright or minimal instead of busy, and reject unmotivated strangeness. Every choice needs a one-sentence reason grounded in a fact about this project.

## Text

- Rewrite any sentence that could be pasted unchanged into another project.
- Prefer observable details a person can see, touch, or do, plain words, and unexpected true angles over general claims. Use bare counts, times, or dates only when actionable.
- Change default openings, structures, and endings within the requested length and format.
- Omit default AI copy marks: closing offers to revise or meta-notes about the text, unrequested bold titles or labels, bullet or emoji feature lists where prose fits, hype questions or exclamation CTAs, mirrored two-half slogans, habitual triplets, generic claims, naming feelings instead of showing them, wrap-up or uplifting final lines, and uniform sentence rhythm. Stop when the piece ends.

## Visuals

Read [visuals.md](visuals.md) before any visual or interface work: posters, covers, promo images, layouts, icons, SVGs, app screens, dashboards, game HUDs, `rough.py`, and `check.py`.

## Ideas, names, and design

- Skip the field's first idea, most famous mechanic, and obvious two-word compound names.
- Make options differ in kind, not minor variations of one safe idea. Include at most one safe option, label it clearly, and never make it the only viable choice.
- Give one recommendation with rationale when the format allows, waiting until reveal in blind comparisons.

## Before showing the work

Could this fit another project unchanged? Would most people pick it first? Which detail in this brief justifies it? Revise a generic choice or keep it for a concrete reason. For an interface, test that the player can still identify the action on a busy frame.

## Escape traps and move history

Reject reflexes this skill itself creates:

- An old, analog, or printed look chosen only to read as not AI rather than from the subject.
- Repeating the same small palette, paper, texture, or wobbly line across pieces.
- Stock names from sea, tide, old trades, rope, salt, or small English towns instead of local naming habits.
- Cream, beige, or off-white grounds instead of a ground taken from the subject's own night, wall, water, or screen.
- Exact dates, times, or numbers added only to fake concreteness.
- A clever borrowed frame such as a table, map, form, or schedule pasted over an unrelated subject.
- A small numbered corner label paired with a dry joke in fine print.
- A small town, a named craftsman, a quiet magic rule, and an odd final-line object.

Before showing an off-default piece, run `python3 scripts/moves.py` to check recent moves and avoid repeating the last main move unless this case requires it. For authorized creative work only, log the move without project or user content: `python3 scripts/moves.py add "poster: x-ray method, deep blue ground, text cut by the edge"`.
