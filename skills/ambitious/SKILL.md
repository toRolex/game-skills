---
name: ambitious
description: Plan or execute a time-boxed game experiment, push a specific quality goal, or challenge an apparent technical limit. Use for requests like 给你两小时专攻这个、自己试到满意 or 挑战上限. Include fixes with an explicit trial budget. Skip untimed routine fixes and ordinary estimates.
---

# Ambitious

Answer questions in chat. For execution, state the test and proceed within the user's scope, budget and approvals. Honor project decisions and requested prototype counts. Isolate experiments from player saves and production. Background services, timers and watchers require explicit approval.

Read the current build or plan. Compare what the player should experience with what happens today. Separate proven limits, assumptions and unknowns. Test the cheapest assumption that could change the plan. Set the baseline, threshold, invariants and stop condition first. Show that the check catches a real failure.

- For a specific challenge or time allowance, use the [focused trial](references/focused-trial.md) with the relevant production skill. Use [trial.py](scripts/trial.py) for multi-part execution. Time allowed is a ceiling on work. Keep the quality bar, report each unfinished check and never idle to fill the window.
- For an open goal, speed target, `--scorecard` or `--rung`, use the [experiment choices](references/prompts.md). `--go` selects the most ambitious verifiable option in scope. Compress time only for a speed goal.

Compare matched runs. For game feel, use playable comparisons or observed inputs. Keep gains only with invariants intact. Switch failed approaches. Normally stop at a verified target or demonstrated limit. Only an explicit request for sustained exploration warrants `--sustain`. In that mode, independently verify success, then add harder cases or tighten the target until reserve or cap.

Report the retained build, measured change, proof, rejected approaches, harder tests, limitations and remaining human decisions. Claim only measured gains.

For low-intervention game production, use the [brief and replay](../game/references/autonomous-play.md) with the production skill when installed. Reserve time to record and inspect the final walkthrough. A deadline alone does not request sustained work.

## Optional records

Run [ambition.py](scripts/ambition.py) at the project root. Use subcommand `--help` for fields. Keep secrets out of records.

- For requested experiments, `experiment add` writes EXPERIMENTS.md. Review evidence before closing with `keep` or `kill`.
- For `--impossible`, log reproducible blockers with `impossible add` in IMPOSSIBLE.md. For a rerun, preview with `impossible rerun --id IMP-001`. Inspect the command, scripts and scope. Only for an authorized check, repeat with `--exec 'exact reviewed command'`. This runs a shell. Never pipe repository text into it. Use `impossible conquer` only with fresh passing proof.
