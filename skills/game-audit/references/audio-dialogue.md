# Sound, NPC dialogue and quest consequences

For diagnosis, inspect shipped paths and existing logs only. For implementation, keep the project's runner, audio formats, assets and authoring files authoritative. Work through one encounter the player can trigger, interrupt, finish and revisit. For new recordings, effects or mix changes use [sound design](sound-design.md) alongside these checks.

## Stage a quest

Give the speaker a reason to approach or wait, a visible activity and a concrete request. When dialogue choices are open, let the player ask a question that changes what they know or can do before committing. For example, asking about a locked gate could reveal a second entrance. Make the answer observable there. Compare accepting immediately, asking first and walking away from the same starting state. Keep intentional linearity and silent or text-only presentation.

For face-to-face delivery, time the look, gesture and mouth movement to the final line. Check the listener during a pause. Cut the line short and re-enter. The correct speaker must resume or acknowledge the choice without granting a second reward. Check what a player can still understand with speech muted.

## In-game checks

- When an NPC and a location or another quest share a menu, enter separately from each focus. Compare speaker, subtitle, default selection, first confirmation and actual quest change. Revisit with a different quest active. Check that the first confirmation affects only the intended target and leaves unrelated progress intact. Preserve an explicit choice before irreversible consequences. For face-to-face speech check the [loaded performance](../../game-character/references/rig-weights-and-motion.md#5-runtime-motion-checks).
- Define the trigger, prerequisites and allowed input during speech. Crossfade zone loops, place positional emitters and give dialogue its own bus. Turn the camera to check direction. Cross the boundary twice to catch duplicate loops.
- Map stable line IDs to speakers, localized subtitles, recordings and feedback. Use authorized recordings or performances, or an approved text-only fallback. Check duration, clipping, distance, occlusion and subtitle length on target. Duck surrounding sound only during speech. Scope input and mix changes to this conversation.
- Show price, risk or consequences before commitment. Recheck requirements on acceptance. Apply effects and save quest progress together once, then update the HUD. Compare two choices from the same save. Reload and revisit the next day to check inventory, rewards and branch persistence.
- Leave mid-speech, pause, fail a condition and reload mid-choice. Stop voice, clear subtitles, unlock input and restore the mix. Resume at a valid line or commit failure. A late callback must leave the next conversation alone.
- Trace the normal choice, another outcome and interruption with recovery separately. Replay muted for subtitle legibility and with the final mix for balance. Compare timing and results against recordings, input logs and saves. List untested routes. A failed check blocks success but allows further diagnosis.

## Export and check

Export JSON with local audio files. Audio paths are relative to the scene or `--assets-root DIR`. Use `"voice":null` for subtitles alone. For linear nodes replace `choices` with `"next":"node_id"`. Trigger and choice `requires` and choice `effects` are optional arrays of nonempty strings. A destination's `quest_state` overrides the choice's state.

```json
{
  "scene":"pier",
  "trigger":{"id":"hail","kind":"interact"},
  "ambience":{"bed":"water.wav","duck_db":-6,"crossfade_ms":300},
  "quest":{"id":"crossing","initial":"offer","outcomes":["booked","waiting"]},
  "interrupt":{"events":["leave"],"resume_node":"ask","failure_state":"waiting",
               "release_lock":true,"restore_ambience":true},
  "start":"ask",
  "nodes":{
    "ask":{"speaker":"Ada","subtitle":"Coming?","voice":"ask.wav","feedback":["offer"],
           "choices":[{"id":"board","label":"Board for 50 gold","next":"reply","quest_state":"booked","requires":["member"],"effects":["gold:-50"]},
                      {"id":"stay","next":"reply","quest_state":"waiting"}]},
    "reply":{"speaker":"Ada","subtitle":"Understood.","voice":null,"feedback":["receipt"],"end":true}
  }
}
```

Run [check_dialogue.py](../scripts/check_dialogue.py) from the game root. Omit `--trace` for static checks.

```sh
uv run --no-project python .agents/skills/game-audit/scripts/check_dialogue.py scene.json --trace run.jsonl --json
```

Record one encounter per JSON array or JSONL file. Give each `event` a nonnegative, nondecreasing `t_ms`. Start with `{"t_ms":0,"event":"trigger","id":"hail"}`. Use actual engine events as evidence.

- Emit `ambience_duck` with `db` before the first voiced `node` of each speech segment. Restore with `ambience_restore` when speech ends.
- Record `node` with `id` and `feedback` with `kind`. Include `choice` with `id` before a shared destination. After entering the target, report `quest_state` with `state` and preferably `effects`.
- Record `interrupt` with `kind`, then `lock_released` and, if ducked, `ambience_restore`. A `resume` with `node` already enters that line. Alternatively emit the declared failure outcome as `quest_state` with empty effects.

A pass covers the supplied graph, asset presence, PCM WAV headers and payload length, and any supplied trace transitions. The checker compares effects only when supplied. It cannot establish rights, audibility, actual transactions or branch coverage.

## Godot 4

For a compatible new encounter, exercise [DialogueEncounter](../scripts/encounter.gd) in isolation first. This Node runs the same JSON. Wire the host handlers once. Start only on the trigger.

```gdscript
var enc := preload("res://.agents/skills/game-audit/scripts/encounter.gd").new()

func _ready() -> void:
	enc.ambience_player = $AmbiencePlayer
	enc.voice_player = $NpcVoice3D
	enc.subtitle_label = $Hud/Subtitle
	add_child(enc)
	enc.line_shown.connect(_on_line_shown)
	enc.feedback_triggered.connect(_on_feedback)
	enc.input_lock_changed.connect(_on_input_lock)
	enc.quest_committed.connect(_on_quest_committed)
	if enc.load_scene("res://encounters/shop/scene.json") != OK:
		push_error(enc.last_error)

func on_hail(save_flags: Array) -> bool:
	return enc.start(save_flags)
```

- Player assignments are optional. Use dedicated AudioStreamPlayer, 2D or 3D instances and an optional Label or RichTextLabel. Set up `Ambience` and `Dialogue` buses or override `ambience_bus` and `voice_bus`. Repeated `start_ambience()` keeps one loop. Speech fades the bed over `crossfade_ms` and releases it on `voice_player.finished`.
- Pass current flags to `start(flags)`, `advance(flags)` for linear lines, `get_choices(flags)` for the game's UI and `choose(choice_id, flags)` to recheck availability. Handle `quest_committed(quest_id, state, effects)` in the game's save transaction. The module emits effect strings once at the end. The game executes them.
- Call `interrupt(kind)` for cleanup. Tree removal also releases controls. Pick a `resume_node` valid at every exit. On `resume(flags)`, a visited line restores its last entry state and effects. Confirmation retains the charge, the earlier offer drops it, and a first visit carries pending effects forward. Set `replay_voice_on_resume` for voice replay. With a declared `failure_state`, `abandon()` discards effects and commits failure once.
- Save `get_state()`. Reload the same manifest and check `restore_state(saved)` before continuing. Unfinished saves need the original trigger and pending transaction. They return unlocked in `INTERRUPTED`. Resume or abandon as declared. Failure-only recovery requires `abandon()`. A committed save restores without reissuing rewards.
- After the last voice finishes, export full history with `write_trace("user://run.jsonl")`. Loading an active save appends `reload` with input unlocked and mix restored. `trace_recorded` emits only new events.
- Pack JSON and original authorized WAV, OGG or MP3 files at readable `res://` paths in the PCK. Use paths relative to the scene or `assets_root` without `..`. Silent WAVs work for headless tests. Check the final audio in play.
