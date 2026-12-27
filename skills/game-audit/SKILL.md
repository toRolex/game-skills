---
name: game-audit
description: Compare pitches, plan playtests, interpret player feedback, audit gameplay against references and skill instructions, diagnose player complaints or missing physical interactions, design and mix game audio (拟音、环境声、配音、声音设计), or wire NPC dialogue, subtitles and quest outcomes. Use lookdev for a known visual mismatch.
---

# Game audit

For diagnosis and audits use only code, existing logs and evidence. During these read-only tasks do not build, launch, edit product files or touch saves. For requested production or fixes, use the relevant workflow below and verify the result in play. Check project rules, goals, design, play guide, tests and active build settings. Separate default play from debug, disabled and abandoned paths.

- For pitch scoring, independent review, owner playtests or choosing an improvement loop, use [review and playtest](references/playtest.md). Keep human observations separate from measured behavior.
- For sound design, sourcing, voice production or mixing, follow [sound design](references/sound-design.md). For dialogue logic, subtitles, interruptions or quest outcomes use [encounters](references/audio-dialogue.md). Combine them for voiced encounters. Standalone sounds need no quest manifest.
- For a question or symptom, narrow the [candidate mechanisms](references/symptoms.md) with the [vocabulary checks](references/vocabulary.md). Trace inputs and state changes. Rank causes with file and line, a disproof condition and a targeted test. Answer in chat unless asked for a report.
- For a full audit, cover every vocabulary section. With `--sections`, use only the named headings. Follow the [audit brief](references/auditor-brief.md) sequentially or split independent tracks when delegation is authorized.
- For `--plan-only <audit>`, leave the audit intact. Verify scope, totals, revision and high-impact citations. Flag stale evidence before planning.

For subjective complaints, compare two plausible choices from the same state before proposing content. Trace immediate, later and replay consequences. A street can look empty or fail to react. Check whether the player can perceive an NPC routine even if the schedule exists.

Stop at evidence for diagnosis. If asked to fix a problem, diagnose first, then implement separately within the existing interface. Carry the smallest falsifiable check into the fix. Bound a timed trial to that check. An audit never starts a bulk sweep.

## Reference audit

For a repeated defect, trace one failed sample through [source choice, pilot and handoff](../game/production.md#开工与扩量). Compare the actual loaded asset with the shared source and the dispatch brief. Report the earliest unsupported decision separately from visual scores.

For time-critical guidance, compare when a cue becomes readable with the last effective input. In a requested playtest, try acting only on the visible cue after a plausible delay (e.g. 300 ms), vary the starting state and record late or misleading hints. A scripted reaction tests the available window. Human comprehension needs separate evidence.

When asked whether production followed a method, use one row per relevant action or chapter. Judge three questions independently.

1. Does the skill cover the reference? Cite the source moment and the instruction that should trigger. Separate demonstrated methods from project additions.
2. Did the team follow that instruction? Trace the active input path to the loaded build and actual output. Identify skipped steps, stale evidence and unverified steps separately.
3. Does the result match the intended experience? Compare equivalent moments in play, including visible, audible and control differences. A substitute tool can achieve the same result.

For everyday actions, start at each state change in scope. Ask what the player sees and hears before, during and after it. Flag actions reduced to a message or a stat change when a bodily action was intended. Distinguish deliberate abstraction from missing feedback. Check interruption on both sides of the commit and the next action after reload.

Use the [evidence format](../game/production.md#实测回执). A missing rule goes to the skill owner. A missed step goes to the implementer. Missing evidence leaves that claim open.

## Vocabulary audit report

Use this format for vocabulary audits only. A reference comparison uses the three questions above.

Write a file only on request, at the agreed path or `docs/GAME-AUDIT.md`. Preserve user content. Record build, revision, scope, evidence limits and the actual loop. Flag deviations from intended play.

Copy each vocabulary `## Heading` and its terms in order. Fill all four cells per term, escaping pipes as `\|`.

```md
| term | status | evidence | opportunity |
| --- | --- | --- | --- |
```

Use `HAVE` for active, `HAVE (off)` for disabled, `PARTIAL` for incomplete wiring, `MISSING` for absent and `N/A` for inapplicable with a reason. Append ` + bug` only to `PARTIAL` or `MISSING`. Cite file and line or a config key. For absence list paths and spellings searched. Recheck headline and bug citations against source.

For report files run [tally.py](scripts/tally.py) from the receiving project.

```sh
uv run --no-project python .agents/skills/game-audit/scripts/tally.py docs/GAME-AUDIT.md --full --write
```

For a subset replace `--full` with `--sections "Game feel" Camera` using the requested names. Omitting both skips coverage. Omit `--write` to verify without updating totals.

For a requested roadmap, follow the [plan outline](references/plan.md). Save only on request. Return verified counts, key findings, open decisions and requested file paths. Judge quality independently of technique counts. Code alone cannot establish feel or looks.
