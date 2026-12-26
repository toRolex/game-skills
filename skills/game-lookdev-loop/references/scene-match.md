# Scene matching and independent review

## Establish one target before scaling

For a concept only, build the cheapest blockout (Blender or greybox) matching its silhouette and perspective. Mark unknown depths provisional and walk the space before detailing.

For an existing map, capture player-height frames of each zone and boundary crossing from the shared blockout. Record pose, FOV axis, landmarks, doorway clearance, and route. A plan view cannot replace player frames. Follow [calibration](target-synthesis.md) for photos or synthetic targets. Reject any target that moves a door, removes usable space, or contradicts an adjacent shot.

Finish one representative section end-to-end and verify it in the real build before scaling. Include a stop, close approach, and turn for free-roam games. Include a run past the demo segment, a failure, and a restart for fixed-track demos.

## Account for what creates the image

- Match horizon, scale, depth layers, silhouettes, and contacts before compensating with light. When close items fail while far ones hold, inspect bevels, geometry, texture scale, pivots, and nearest LOD.
- Search named project assets and thumbnails first. Use verified models for repeated props, a small parameterized family for background variation, and dedicated detail where players inspect or interact. Verify permission, units, and interaction state before import (consult `game-modeling` asset selection if installed).
- Reopen built assets and inspect them on the active engine path. When Blender looks right while gameplay fails, trace import units, tangent space, material assignment, shadow flags, exposure, streaming, and the actual shader (unlit paths bypass native lighting). Test the narrowest fix before replacing the renderer.
- For a time-boxed session, consult `../ambitious/references/focused-trial.md` if installed.

## Independent review

Use the project's scale and acceptance rules. Set a score threshold before tuning only if the project or user requests one.

When authorized, send an independent reviewer the target, anonymous matched captures, required interaction, route recording, and trace. Exclude the maker's rationale, preferred option, and prior scores. The reviewer opens the images, replays the route, and returns its own review file. Without a separate reviewer, label the result `self-review` and leave independent acceptance open.

Score each target separately. If the project needs a 10-point rubric, award up to 2 points each for landmark placement, depth and silhouette, ground contact, material response, and lighting (0 for contradiction, 1 for visible local gap, 2 for match). Name the strongest mismatch by region and one observation that would change the verdict. A high score cannot override a failed check.

| Evidence | Reject when |
| --- | --- |
| Target and real player view | Landmark, silhouette, material, or light direction breaks the chosen look |
| Held-out reverse angle, excluded from tuning | Missing back face, painted depth, repeated clutter, exposed seam, or implausible reflection |
| Continuous input and response | A cut hides a transition, passage is blocked, trigger fails, or control never returns |
| Same route on the target device | Cost exceeds the frame budget or works only on a substitute backend |

On rejection, fix the owning source and recapture the same route. Once a held-out view guides a repair, pick a fresh reverse view. Store each round separately and obtain a fresh independent review. At the deadline, keep the best verified result and report open checks.

## Check a scored target offline

Use this check for projects with scored targets and a p95 frame budget. Otherwise run the project's own checks and report directly. Run from the project root into a fresh `RUN` folder with a unique anonymous `--after` label. Put the aligned target in `--pair` field 4 and the reverse view in a second pair.

```sh
TOOLS=.agents/skills/game-lookdev-loop/scripts
uv run --no-project python "$TOOLS/visual_report.py" --out "${RUN:?Set RUN to the capture directory}/report" --title Gate --after r17 \
	--pair "gate|$RUN/base.png|$RUN/front.png|$RUN/target.png" \
	--pair "back|$RUN/back-base.png|$RUN/back.png"
```

Write engine events and post-warm-up frame times (capture off, same build, route, and device, project sampling rules) to `$RUN/trace.json`. Pre-define `expected` labels before play, use increasing `input_ms`, and include return of control.

```json
{"build":"r17","device":"Deck Vulkan","route":"gate to stairs","steps":[{"input_ms":500,"input":"use gate","response_ms":620,"expected":"open","observed":"open"},{"input_ms":1100,"input":"forward","response_ms":1200,"expected":"moving","observed":"moving"}],"rest_ms":[10,11,12],"motion_ms":[14,16,15]}
```

Have the reviewer run `sha256sum "$RUN/report/manifest.json" "$RUN/trace.json"`, write both digests into `$RUN/review.json`, and keep the raw response. Use distinct agent or session IDs even on the same model.

```json
{"agent":"judge-2","independent":true,"manifest_sha256":"<sha256>","trace_sha256":"<sha256>","score":8,"out_of":10,"visual":{"pair":"gate","pass":true,"observation":"Left lamp halo narrower and sill dry. Floating sill fails contact."},"reverse":{"pair":"back","pass":true,"observation":"Hinge plates meet jamb on return."},"play":{"pass":true,"observation":"Forward moves player onto stairs at 1200 ms."}}
```

Run once per target. For a required score, add `--minimum N` on the project's scale. For example, use `--minimum 8` for an agreed threshold of 8 out of 10.

```sh
uv run --no-project python "$TOOLS/scene_review.py" \
	"$RUN/report/manifest.json" "$RUN/trace.json" "$RUN/review.json" \
	--maker artist-1 --device "Deck Vulkan" --budget-ms 16.67
```

- **Exit 0.** All verdicts pass, every `observed` equals `expected`, and both nearest-rank p95 values fit the budget.
- **Exit 1.** Repair needed for a low score, veto, failed interaction, or over-budget p95.
- **Exit 2.** Incomplete or invalid evidence. Check paths, identities, hashes, build and device match, or missing `--with pillow` (match `visual_report.py`). Keep report image files on disk even when HTML embeds them.

Verify reviewer identity, target provenance, held-out angles, continuous playback, return of control, device and sample coverage against the session, replay and profiler.
