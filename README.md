# Game skills

Use [`game`](skills/game/SKILL.md) with any coding agent that supports Agent Skills. Describe what you want to change and what must stay the same. The agent selects the relevant skills.

> Use the game skill. The camera clips through the wall when I back through a doorway. Fix it without widening the door. Test both directions.

## Install in a game project

Open the project root and give your agent this prompt.

> Install all skills from https://github.com/toRolex/game-skills in this project. Copy each folder under `skills/` into `.agents/skills/`. Keep scripts, references, and licenses together. Preserve local edits. If you use a different project skills directory, link each shared skill there. Verify that `game` and each specialist appear in your skills list.

In Antigravity, type `/game`. In Codex, type `$game`. In other agents, select `game` by name. You can also call a specialist directly.

For a full game, follow the [production guide](skills/game/production.md) from the first player choice through a replay of the delivered build. For Three.js, procedural scenes, shaders or a standalone HTML file, see [browser games](skills/game/references/browser-game.md) and the [offline replay helper](skills/game/scripts/check-offline.mjs).

For [motion references](skills/game-character/references/motion-transfer.md#动作参考), reuse usable existing 3D or video references first. Import local footage offline with Python and `ffprobe` from the game root: `python3 .agents/skills/game-character/scripts/web_motion.py receive review/web-motion/reach-v1 clip.mp4`. Each take keeps its original file and probe report.

When no usable reference exists or the user asks to generate or extend a clip, the agent can pose endpoints and generate a motion reference through a configured `video-use` service (without switching to a paid cloud API on its own) or prepare a web handoff. The optional `video-use` skill handles credentials, submission, and recovery. If your agent installs it elsewhere, set `VIDEO_USE_CLI` to the absolute path of its `scripts/generate.mjs`. Run `python3 -I -m unittest discover -s tests -v` with that variable set to include the local service integration tests on macOS or Linux.

For multi-view assets, motion sequences, contact close-ups and effect timing, [generate review sheets](skills/game-lookdev-loop/references/review-sheets.md) from a GLB, stills or a video. Each PNG comes with a JSON record of the inputs and potential capture problems.

If you use pstack, you can ask `reframe` to explore the terminology first, then give the selected brief to `game` in a separate turn. `reframe` stops after rewriting. On its own, `game` looks up relevant terms while the design is open.

## Update an installed copy

Run these commands from a Git checkout of this repository. The source is committed HEAD. The first command is read-only. Use the second with the source commit previously installed in the game.

```sh
python3 scripts/sync-skills.py ../my-game
python3 scripts/sync-skills.py ../my-game --stage-from BASE
```

The updater checks the receiving index against BASE, checks the patch against both the index and working files, then stages the shared changes only. Review the staged diff and record the new source commit in the receiving commit message. Keep project-specific rules in project instructions or separate skills. Reconcile committed customizations or upstream removals manually. Unrelated skills stay in place.

Exit 0 means the shared files match. Exit 1 indicates an index mismatch or failure. Exit 2 means the index matches and working changes remain. Inspect every LOCAL path before accepting an update. A project can override the instructions the agent reads.

See the [Chaz M and Leo source audit](docs/research/chazm-leo.md) for the original demonstrations and project-specific checks.

## Pick a skill

| Skill | Example request |
| --- | --- |
| [`ambitious`](skills/ambitious/SKILL.md) | Spend an hour reducing camera jitter. Keep the best verified build. |
| [`antialgorithm`](skills/antialgorithm/SKILL.md) | Give me two ways to cross a flooded station with one hand crank. |
| [`game-research`](skills/game-research/SKILL.md) | Trace a Pinterest reference to its photographer, build a moodboard, or compare how similar games teach a rule. |
| [`game-art-direction`](skills/game-art-direction/SKILL.md) | Make the ticket booth the first thing players see in the fog. |
| [`game-architecture`](skills/game-architecture/SKILL.md) | Check whether the player can pass the sofa with the door open. |
| [`game-modeling`](skills/game-modeling/SKILL.md) | Verify that the suitcase lid pivots at the hinge after export. |
| [`game-character`](skills/game-character/SKILL.md) | Find the frames where the hand slips off the crank. |
| [`ui-workbench`](skills/ui-workbench/SKILL.md) | Compare three playable inventory layouts without revealing a favorite. |
| [`game-audit`](skills/game-audit/SKILL.md) | Trace why canceling a conversation leaves movement locked. |
| [`game-lookdev-loop`](skills/game-lookdev-loop/SKILL.md) | Match the reference at dusk and check reflections as the camera turns. |
| [`game-craft-sweep`](skills/game-craft-sweep/SKILL.md) | Implement coyote time and input buffering. Test them together. |

For a read-only lookup, use the [audit vocabulary](skills/game-audit/references/vocabulary.md) or the [craft catalog](skills/game-craft-sweep/catalog.md). Ask explicitly for a batch of changes to run `game-craft-sweep`.

## Credits

- [Ziwen's z-stack](https://github.com/duolahypercho/z-stack/tree/cee3a0ad6a46f6d26bdca74e11db9e72d2b56366/plugins/z-stack/skills) supplied the trial and audit workflows. Its scene, street, prop, character, and UI skills informed the production tools. [Ziwen’s audit vocabulary](https://x.com/ziwenxu_/status/2129076297951322265) cites [Poteto on learning new words](https://x.com/poteto/status/2128224903812006072). [Ziwen’s second list](https://x.com/ziwenxu_/status/2132028116604178724) inspired the craft sweep.
- [mankidev's antialgorithm](https://github.com/mankidev/antialgorithm) supplied the creative prompts and tools.
- [chazm](https://x.com/chazm_ball/status/2134099668636160373) inspired the scene comparisons and independent scoring. His [production video](https://www.youtube.com/watch?v=-0jN9buYPJE) informed the nine stages in the guide. [Leo](https://x.com/Leo_Elory/status/2134772387082010894) inspired the time limits for focused experiments.
- [Leo’s process images](https://x.com/Leo_Elory/status/2136960626761126137) inspired the review sheets. The implementation is original to this project. See the [ten-skill comparison](docs/research/threejs-skills.md) of Majid Manzarpour’s Three.js workflows and the [source study](docs/research/snow-and-surf.md) of SignalShinobi’s Powder Line and ammosu’s surf game. These are independent projects.

The adapted skills include the original MIT notices for [z-stack](skills/ambitious/LICENSE) and [antialgorithm](skills/antialgorithm/LICENSE).
