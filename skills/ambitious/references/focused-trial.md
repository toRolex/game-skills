# Focused trial

Choose one route through the hardest uncertainty. Capture the build, controls, camera and replay from start through trigger, visible action, consequence and failure or cancel. Match these inputs across candidates. Save unseen cases for review. Test the full requested experience at delivery.

## Set the limits

One integrator owns the clock, outcome, combined replay and local `.ambitious/trial.json`. Run [trial.py](../scripts/trial.py) at the project root. Use actual observations, identities and limits. Add `--sustain` to `init` only for explicit sustained work. Each subcommand has `--help`.

```sh
T=.agents/skills/ambitious/scripts/trial.py
uv run --no-project python "$T" init --goal "Recover steering" --metric delay_ms --direction lower --target 200 --guards cancel --review-checks rear repeat --budget 2h --reserve 20m
uv run --no-project python "$T" baseline --score 420 --guard cancel=pass --author lead --ref base --evidence captures/base.mp4
uv run --no-project python "$T" decide --next-duration 25m --json
```

Name every mandatory independent test in `--review-checks`. Otherwise one check can suffice. Use `--no-review` only when permitted. If the clock is unreliable, use `--clockless` and disclose the unenforced deadline. Reserve `--now` for tests. Sustained work needs a running budget or `--max-trials`, mandatory without a clock.

## Decide before work and after each result

Read `decide --next-duration <estimate> --json`. The reserve defaults to 20% of budget and rises to at least the median recorded turnaround. If the next edit would consume it, check a genuinely smaller step or start delivery. At zero exploration time, collect, integrate, replay and review only. At the trial cap, review the retained build and disclose unintegrated work. At deadline, stop even reviews.

- On `continue_trial`, test one hypothesis on the retained build. Use `record` for the combined result with hypothesis, score, every guard, stable author, build ref, evidence and observed `--duration`. Inspect the verdict. Undo only your rejected edits and preserve user changes.
- On `switch_hypothesis`, change mechanism after two misses on the same idea. Normal stagnation closes after final review. Sustained work reviews an unverified best first, then pivots while time remains.
- On `run_independent_review`, give a read-only reviewer the goal, matched evidence and held-out cases without the maker's preference. Exclude baseline authors and all contributors to the retained lineage. Use stable identities. Log `review --trial <id> --reviewer <id> --verdict <verdict> --check <name>=<result> --evidence <capture>` with actual results. A named reviewer needs `assign --role reviewer --worker <id>`, collection and a separate passing review after assignment.
- On `fix_review_findings`, a repair is provisional even if all guards pass and the score holds. On each new best, independently rerun every declared check and every prior failure by name. Inspect `best.reviewed_pass` and `disclosures`. Missing runtime or required review leaves that branch unverified. Stop it and name the gap.
- On `expand_hard_cases` in sustained mode, use `harden --check <new_case>` or `harden --target <stricter>` beyond both target and best. Obtain fresh independent evidence even for a previously tested name. With only a trial cap, combine changes in one call and `record` a candidate before hardening again. Only `record` consumes the cap.

## Coordinate and recover

Work serially unless delegation is authorized. Keep shared files with the integrator. Reserve disjoint paths with `assign --worker <id> --owns <paths>`, then actually dispatch with build ref, observable outcome, scope, cutoff and required evidence. Track host task IDs and follow completion instructions yourself. The log cannot launch work, verify identities or restore files.

On `collect_workers`, compare real diffs and artifacts with assignments before `collect --worker <id> --status completed --touched <paths> --evidence <proof>`. Use `blocked` for obstacles and `discarded` for withdrawals. On `integrate_and_verify`, combine completed slices, replay the actual build and include `--integrates <ids>` in its record. Worker clips cannot establish integration.

After interruption or expiry, reconcile `report --json` with live tasks, files and evidence before repeating work. Collection remains available after expiry. Recheck `decide` against the original deadline. `resume` resets stagnation and retains history, checks, findings, mode and counts. Only with authorization change the window via `resume --budget <duration>`, switch via `--sustain` or `--no-sustain`, or raise the total `--max-trials`.
