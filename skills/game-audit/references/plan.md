# Game improvement plan

Open with game, draft date, source audit link, scope, total and counts for HAVE, PARTIAL, MISSING and N/A. State how the plan fits existing design and plans, and who resolves conflicts. Use numbers where available. Keep this order.

1. **What the audit says, in five lines.** Compare strengths and weaknesses. Cite the surprise at `file:line`. List real bugs, quality gaps and safety-net gaps separately.
2. **Rules every item follows.** Give frame budget in ms, design standards, owner priorities, commit and text rules. Each feature switch must restore prior output when off. Measure runtime costs per benchmark path. Require matched before and after images for looks, frame steps or numbers for feel.
3. **Left out on purpose.** Give a reason per excluded term. Choose among incompatible alternatives. Map every remaining PARTIAL or MISSING term to work that builds, tunes or adapts it.
4. **Lanes.** Assign distinct files and scope to parallel lanes.
5. **Phases.** Start all lanes with phase 0 for bugs and missing measurements. Name each phase, lane and duration. Use the table below per phase.
6. **Order and timing.** Show work by week and lane, estimate and confidence.
7. **Decisions for the owner.** Include only questions the owner must resolve.

| id | terms | work | switch | check | size |
|---|---|---|---|---|---|

Keep published phase IDs stable, e.g. `P0.1`. Link vocabulary terms to a player outcome, one subsystem, location (`file:line` if known), cost and rollback. Name the switch or mark `opt-in until reviewed`, `debug only` or `bug fix`. Specify a test, threshold, matched capture or playtest measure that could disprove success. Size S up to two days, M up to one or two weeks, L longer. Split work beyond L.
