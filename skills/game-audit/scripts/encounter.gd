# Reusable Godot 4 runtime for audio-dialogue-quest scene manifests validated by check_dialogue.py.
class_name DialogueEncounter
extends Node

enum Phase { IDLE, ACTIVE, INTERRUPTED, COMMITTED }

signal encounter_started(scene_id: String, trigger_id: String)
signal line_shown(node_id: String, speaker: String, subtitle: String, choices: Array)
signal subtitle_changed(speaker: String, subtitle: String)
signal speech_finished(node_id: String)
signal feedback_triggered(kind: String, node_id: String)
signal input_lock_changed(locked: bool)
signal ambience_ducked(ducked: bool, target_db: float)
signal encounter_interrupted(kind: String)
signal encounter_resumed(node_id: String)
signal quest_committed(quest_id: String, state: String, effects: Array)
signal trace_recorded(entry: Dictionary)

@export var ambience_player: Node
@export var voice_player: Node
@export var subtitle_label: Node
@export var ambience_bus: StringName = &"Ambience"
@export var voice_bus: StringName = &"Dialogue"
@export var replay_voice_on_resume := true
@export var use_crossfade_tween := true

var phase: Phase = Phase.IDLE
var scene_id := ""
var quest_id := ""
var quest_state := ""
var current_node := ""
var input_locked := false
var is_ducked := false
var applied_effects: Array[String] = []
var last_error := ""

var _loaded := false
var _trigger_id := ""
var _trigger_requires: Array[String] = []
var _start_node := ""
var _initial_state := ""
var _outcomes: Array[String] = []
var _nodes: Dictionary = {}
var _interrupt_events: Array[String] = []
var _resume_node := ""
var _failure_state := ""
var _duck_db := -6.0
var _crossfade_sec := 0.3

var _bed_stream: AudioStream
var _voice_streams: Dictionary = {}
var _base_ambience_db := 0.0
var _ambience_base_captured := false
var _ambience_tween: Tween

var _voice_token := 0
var _active_voice_token := 0
var _voice_node_id := ""

var _pending_quest_state := ""
var _pending_effects: Array[String] = []
var _resume_checkpoint: Dictionary = {}
var _last_flags: Array = []

var _trace: Array[Dictionary] = []
var _origin_ms := 0
var _last_t_ms := 0


func _ready() -> void:
    _ensure_players()


func _exit_tree() -> void:
    _stop_voice_internal()
    stop_ambience()
    if phase == Phase.ACTIVE or phase == Phase.COMMITTED:
        _set_subtitle("", "")
    _set_input_locked(false, false)


func load_scene(scene_path: String, assets_root: String = "") -> Error:
    last_error = ""
    if not FileAccess.file_exists(scene_path):
        return _fail(ERR_FILE_NOT_FOUND, "scene manifest not found: %s" % scene_path)
    var parsed = JSON.parse_string(FileAccess.get_file_as_string(scene_path))
    if not parsed is Dictionary:
        return _fail(ERR_PARSE_ERROR, "scene manifest must be a JSON object")
    var root_dir := assets_root if not assets_root.is_empty() else scene_path.get_base_dir()
    return load_scene_dict(parsed, root_dir)


func load_scene_dict(data: Dictionary, assets_root: String) -> Error:
    last_error = ""
    _loaded = false
    _ensure_players()

    var trigger = data.get("trigger")
    if not trigger is Dictionary or not _non_empty_str(trigger.get("id")) or not _non_empty_str(trigger.get("kind")):
        return _fail(ERR_INVALID_DATA, "trigger requires non-empty id and kind")
    if not _string_list(trigger.get("requires", [])):
        return _fail(ERR_INVALID_DATA, "trigger.requires must be an array of non-empty strings")

    var ambience = data.get("ambience")
    if not ambience is Dictionary:
        return _fail(ERR_INVALID_DATA, "ambience section is required")
    var duck_val = ambience.get("duck_db")
    var fade_val = ambience.get("crossfade_ms")
    if not _is_finite_number(duck_val) or float(duck_val) >= 0.0:
        return _fail(ERR_INVALID_DATA, "ambience.duck_db must be negative")
    if not _is_finite_number(fade_val) or float(fade_val) <= 0.0:
        return _fail(ERR_INVALID_DATA, "ambience.crossfade_ms must be positive")

    var quest = data.get("quest")
    if not quest is Dictionary or not _non_empty_str(quest.get("id")) or not _non_empty_str(quest.get("initial")):
        return _fail(ERR_INVALID_DATA, "quest requires non-empty id and initial")
    var raw_outcomes = quest.get("outcomes")
    if not raw_outcomes is Array or raw_outcomes.is_empty():
        return _fail(ERR_INVALID_DATA, "quest.outcomes must be a non-empty array")
    var parsed_outcomes: Array[String] = []
    for item in raw_outcomes:
        if not _non_empty_str(item):
            return _fail(ERR_INVALID_DATA, "quest.outcomes entries must be non-empty strings")
        parsed_outcomes.append(item)

    var raw_nodes = data.get("nodes")
    var start_key = data.get("start")
    if not raw_nodes is Dictionary or raw_nodes.is_empty() or not _non_empty_str(start_key) or not raw_nodes.has(start_key):
        return _fail(ERR_INVALID_DATA, "nodes must contain start node")

    var intr = data.get("interrupt")
    if not intr is Dictionary:
        return _fail(ERR_INVALID_DATA, "interrupt section is required")
    var raw_events = intr.get("events")
    if not raw_events is Array or raw_events.is_empty():
        return _fail(ERR_INVALID_DATA, "interrupt.events must be non-empty")
    if intr.get("release_lock") != true or intr.get("restore_ambience") != true:
        return _fail(ERR_INVALID_DATA, "interrupt must set release_lock and restore_ambience to true")
    var parsed_events: Array[String] = []
    for ev in raw_events:
        if not _non_empty_str(ev):
            return _fail(ERR_INVALID_DATA, "interrupt.events entries must be non-empty strings")
        parsed_events.append(ev)

    var r_node := ""
    if intr.get("resume_node") != null:
        if not _non_empty_str(intr.get("resume_node")) or not raw_nodes.has(intr.get("resume_node")):
            return _fail(ERR_INVALID_DATA, "interrupt.resume_node must name an existing node")
        r_node = intr["resume_node"]
    var f_state := ""
    if intr.get("failure_state") != null:
        if not _non_empty_str(intr.get("failure_state")) or not parsed_outcomes.has(intr.get("failure_state")):
            return _fail(ERR_INVALID_DATA, "interrupt.failure_state must be a declared quest outcome")
        f_state = intr["failure_state"]
    if r_node.is_empty() and f_state.is_empty():
        return _fail(ERR_INVALID_DATA, "interrupt requires resume_node or failure_state")

    var bed := _load_audio(ambience.get("bed"), assets_root, true)
    if bed == null:
        return ERR_FILE_NOT_FOUND

    var loaded_voices: Dictionary = {}
    for nid in raw_nodes:
        var node = raw_nodes[nid]
        if not node is Dictionary:
            return _fail(ERR_INVALID_DATA, "node %s must be an object" % str(nid))
        if not _non_empty_str(node.get("speaker")) or not _non_empty_str(node.get("subtitle")):
            return _fail(ERR_INVALID_DATA, "node %s requires speaker and subtitle" % str(nid))
        if not node.has("voice"):
            return _fail(ERR_INVALID_DATA, "node %s must declare voice or null" % str(nid))
        var fb = node.get("feedback")
        if not fb is Array or fb.is_empty():
            return _fail(ERR_INVALID_DATA, "node %s requires non-empty feedback" % str(nid))
        var choices = node.get("choices", [])
        if not choices is Array:
            return _fail(ERR_INVALID_DATA, "node %s choices must be an array" % str(nid))
        for choice in choices:
            if not choice is Dictionary or not _string_list(choice.get("requires", [])):
                return _fail(ERR_INVALID_DATA, "node %s choice.requires must be an array of non-empty strings" % str(nid))
            if not _string_list(choice.get("effects", [])):
                return _fail(ERR_INVALID_DATA, "node %s choice.effects must be an array of non-empty strings" % str(nid))
        var vpath = node["voice"]
        if vpath != null:
            var vstream := _load_audio(vpath, assets_root, false)
            if vstream == null:
                return ERR_FILE_NOT_FOUND
            loaded_voices[nid] = vstream

    scene_id = str(data.get("scene", ""))
    _trigger_id = trigger["id"]
    _trigger_requires = _to_string_array(trigger.get("requires", []))
    _start_node = start_key
    quest_id = quest["id"]
    _initial_state = quest["initial"]
    _outcomes = parsed_outcomes
    _nodes = raw_nodes.duplicate(true)
    _interrupt_events = parsed_events
    _resume_node = r_node
    _failure_state = f_state
    _duck_db = float(duck_val)
    _crossfade_sec = float(fade_val) / 1000.0
    _bed_stream = bed
    _voice_streams = loaded_voices
    _ambience_base_captured = false
    _loaded = true

    reset()
    return OK


func reset() -> void:
    if _ambience_tween and _ambience_tween.is_valid():
        _ambience_tween.kill()
    _stop_voice_internal()
    if is_ducked and ambience_player:
        ambience_player.volume_db = _base_ambience_db
    is_ducked = false
    phase = Phase.IDLE
    current_node = ""
    quest_state = _initial_state
    _pending_quest_state = _initial_state
    _pending_effects.clear()
    _resume_checkpoint.clear()
    applied_effects.clear()
    _trace.clear()
    _origin_ms = 0
    _last_t_ms = 0
    _set_subtitle("", "")
    _set_input_locked(false, false)


func start_ambience() -> bool:
    if not _loaded or _bed_stream == null:
        return false
    _ensure_players()
    if ambience_player.stream == _bed_stream and ambience_player.playing:
        return true
    if not _ambience_base_captured:
        _base_ambience_db = ambience_player.volume_db
        _ambience_base_captured = true
    ambience_player.stream = _bed_stream
    ambience_player.volume_db = _base_ambience_db + (_duck_db if is_ducked else 0.0)
    ambience_player.play()
    return true


func stop_ambience() -> void:
    if _ambience_tween and _ambience_tween.is_valid():
        _ambience_tween.kill()
    if is_instance_valid(ambience_player):
        ambience_player.stop()
        if _ambience_base_captured:
            ambience_player.volume_db = _base_ambience_db
    if is_ducked:
        is_ducked = false
        if not _trace.is_empty():
            _record("ambience_restore")
        ambience_ducked.emit(false, _base_ambience_db)


func can_start(flags: Array = []) -> bool:
    return _loaded and phase == Phase.IDLE and _has_flags(_trigger_requires, flags)


func start(flags: Array = []) -> bool:
    if not can_start(flags):
        return false
    start_ambience()
    _origin_ms = Time.get_ticks_msec()
    _last_t_ms = 0
    _trace.clear()
    _pending_quest_state = _initial_state
    _pending_effects.clear()
    _last_flags = flags.duplicate()
    phase = Phase.ACTIVE
    _set_input_locked(true, false)
    _record("trigger", {"id": _trigger_id})
    encounter_started.emit(scene_id, _trigger_id)
    _enter_node(_start_node, false)
    return true


func get_choices(flags: Array = []) -> Array[Dictionary]:
    var out: Array[Dictionary] = []
    if phase != Phase.ACTIVE or not _nodes.has(current_node):
        return out
    var node: Dictionary = _nodes[current_node]
    var raw = node.get("choices")
    if not raw is Array:
        return out
    for ch in raw:
        if not ch is Dictionary:
            continue
        var reqs := _to_string_array(ch.get("requires", []))
        var cid := str(ch.get("id", ""))
        out.append({
            "id": cid,
            "label": str(ch.get("label", cid)),
            "next": str(ch.get("next", "")),
            "quest_state": ch.get("quest_state", null),
            "effects": _to_string_array(ch.get("effects", [])),
            "requires": reqs,
            "available": _has_flags(reqs, flags),
        })
    return out


func choose(choice_id: String, flags: Array = []) -> bool:
    if phase != Phase.ACTIVE or not _nodes.has(current_node):
        return false
    var node: Dictionary = _nodes[current_node]
    var raw = node.get("choices")
    if not raw is Array:
        return false
    var picked: Dictionary = {}
    for ch in raw:
        if ch is Dictionary and str(ch.get("id", "")) == choice_id:
            picked = ch
            break
    if picked.is_empty():
        return false
    if not _has_flags(_to_string_array(picked.get("requires", [])), flags):
        return false
    var target := str(picked.get("next", ""))
    if not _nodes.has(target):
        return false
    _record("choice", {"id": choice_id})
    _last_flags = flags.duplicate()
    if _non_empty_str(picked.get("quest_state")):
        _pending_quest_state = picked["quest_state"]
    for eff in _to_string_array(picked.get("effects", [])):
        _pending_effects.append(eff)
    _enter_node(target, false)
    return true


func advance(flags: Array = []) -> bool:
    if phase != Phase.ACTIVE or not _nodes.has(current_node):
        return false
    var node: Dictionary = _nodes[current_node]
    if node.get("end", false) == true or node.has("choices"):
        return false
    var target = node.get("next")
    if not _non_empty_str(target) or not _nodes.has(target):
        return false
    if not flags.is_empty():
        _last_flags = flags.duplicate()
    _enter_node(target, false)
    return true


func interrupt(kind: String) -> bool:
    if phase != Phase.ACTIVE or not _interrupt_events.has(kind):
        return false
    _stop_voice_internal()
    _set_subtitle("", "")
    phase = Phase.INTERRUPTED
    _record("interrupt", {"kind": kind})
    _set_input_locked(false, true)
    _set_ambience_ducked(false)
    encounter_interrupted.emit(kind)
    return true


func can_resume(flags: Array = []) -> bool:
    return phase == Phase.INTERRUPTED and not _resume_node.is_empty() and _has_flags(_trigger_requires, flags)


func resume(flags: Array = []) -> bool:
    if not can_resume(flags):
        return false
    start_ambience()
    if not _resume_checkpoint.is_empty():
        _pending_quest_state = _resume_checkpoint.state
        _pending_effects = _resume_checkpoint.effects.duplicate()
    _last_flags = flags.duplicate()
    phase = Phase.ACTIVE
    _set_input_locked(true, false)
    _record("resume", {"node": _resume_node})
    encounter_resumed.emit(_resume_node)
    _enter_node(_resume_node, true)
    return true


func abandon() -> bool:
    if phase != Phase.INTERRUPTED or _failure_state.is_empty():
        return false
    _commit(_failure_state, [])
    return true


func stop_voice() -> void:
    _stop_voice_internal()
    _set_ambience_ducked(false)


func record_feedback(kind: String) -> bool:
    if not _nodes.has(current_node):
        return false
    var fb: Array = _nodes[current_node].get("feedback", [])
    if not fb.has(kind):
        return false
    _record("feedback", {"kind": kind})
    feedback_triggered.emit(kind, current_node)
    return true


func get_trace() -> Array[Dictionary]:
    return _trace.duplicate(true)


func write_trace(path: String) -> Error:
    var file := FileAccess.open(path, FileAccess.WRITE)
    if file == null:
        return FileAccess.get_open_error()
    for entry in _trace:
        file.store_line(JSON.stringify(entry))
    file.close()
    return OK


func get_state() -> Dictionary:
    var saved := {
        "scene": scene_id,
        "quest_id": quest_id,
        "quest_state": quest_state,
        "phase": int(phase),
        "current_node": current_node,
        "applied_effects": applied_effects.duplicate(),
        "trace": get_trace(),
    }
    if phase == Phase.ACTIVE or phase == Phase.INTERRUPTED:
        saved.pending_quest_state = _resume_checkpoint.get("state", _pending_quest_state)
        saved.pending_effects = _resume_checkpoint.get("effects", _pending_effects).duplicate()
    return saved


func restore_state(saved: Dictionary) -> bool:
    if not _loaded or saved.get("scene") != scene_id or saved.get("quest_id") != quest_id:
        return false
    var raw_phase = saved.get("phase")
    if not _is_finite_number(raw_phase) or raw_phase != int(raw_phase):
        return false
    var saved_phase := int(raw_phase)
    if saved_phase not in Phase.values():
        return false
    var saved_quest = saved.get("quest_state")
    var pending = saved.get("pending_quest_state")
    var history = saved.get("trace", [])
    if not history is Array:
        return false
    for entry in history:
        if not entry is Dictionary or not _is_finite_number(entry.get("t_ms")):
            return false
    if saved_phase in [Phase.ACTIVE, Phase.INTERRUPTED]:
        if history.is_empty() or history[0].get("event") != "trigger" or history[0].get("id") != _trigger_id:
            return false
        if pending != _initial_state and not _outcomes.has(pending):
            return false
        if not _nodes.has(saved.get("current_node")) or not _string_list(saved.get("pending_effects")):
            return false
    if saved_phase == Phase.COMMITTED:
        if not _outcomes.has(saved_quest) or not _string_list(saved.get("applied_effects")):
            return false

    reset()
    _trace.assign(history.duplicate(true))
    if not _trace.is_empty():
        _last_t_ms = int(_trace.back().t_ms)
        _origin_ms = Time.get_ticks_msec() - _last_t_ms
    current_node = str(saved.get("current_node", ""))
    if saved_phase == Phase.COMMITTED:
        phase = Phase.COMMITTED
        quest_state = saved_quest
        applied_effects.assign(saved.applied_effects)
    elif saved_phase in [Phase.ACTIVE, Phase.INTERRUPTED]:
        phase = Phase.INTERRUPTED
        _pending_quest_state = pending
        _pending_effects.assign(saved.pending_effects)
        if saved_phase == Phase.ACTIVE:
            _record("reload")
    return true


func _enter_node(node_id: String, is_resume: bool) -> void:
    current_node = node_id
    var node: Dictionary = _nodes[node_id]
    if _non_empty_str(node.get("quest_state")):
        _pending_quest_state = node["quest_state"]
    # Rewinding to an earlier choice must also rewind its uncommitted consequences.
    if node_id == _resume_node:
        _resume_checkpoint = {"state": _pending_quest_state, "effects": _pending_effects.duplicate()}

    var vstream: AudioStream = _voice_streams.get(node_id, null)
    var should_speak := vstream != null and (not is_resume or replay_voice_on_resume)

    if not is_resume:
        if should_speak:
            _set_ambience_ducked(true)
        else:
            _stop_voice_internal()
            _set_ambience_ducked(false)
        _record("node", {"id": node_id})
    elif should_speak:
        _set_ambience_ducked(true)

    if should_speak:
        _play_voice(node_id, vstream)

    var speaker: String = node["speaker"]
    var subtitle: String = node["subtitle"]
    _set_subtitle(speaker, subtitle)

    var choices: Array = [] if node.get("end", false) == true else get_choices(_last_flags)
    line_shown.emit(node_id, speaker, subtitle, choices)

    for kind in node["feedback"]:
        _record("feedback", {"kind": kind})
        feedback_triggered.emit(kind, node_id)

    if node.get("end", false) == true:
        _commit(_pending_quest_state, _pending_effects)
        _set_input_locked(false, true)


func _commit(final_state: String, effects: Array) -> void:
    if phase == Phase.COMMITTED:
        return
    phase = Phase.COMMITTED
    quest_state = final_state
    applied_effects = _to_string_array(effects)
    _pending_effects.clear()
    _record("quest_state", {"state": final_state, "effects": applied_effects.duplicate()})
    quest_committed.emit(quest_id, final_state, applied_effects.duplicate())


func _ensure_players() -> void:
    if ambience_player == null:
        var amb := AudioStreamPlayer.new()
        amb.name = "AmbiencePlayer"
        add_child(amb)
        ambience_player = amb
    if voice_player == null:
        var vox := AudioStreamPlayer.new()
        vox.name = "VoicePlayer"
        add_child(vox)
        voice_player = vox
    if AudioServer.get_bus_index(ambience_bus) != -1:
        ambience_player.bus = ambience_bus
    if AudioServer.get_bus_index(voice_bus) != -1:
        voice_player.bus = voice_bus
    if not voice_player.finished.is_connected(_on_voice_finished):
        voice_player.finished.connect(_on_voice_finished)


func _play_voice(node_id: String, stream: AudioStream) -> void:
    _ensure_players()
    _voice_token += 1
    _active_voice_token = _voice_token
    _voice_node_id = node_id
    voice_player.stop()
    voice_player.stream = stream
    voice_player.play()


func _stop_voice_internal() -> void:
    _voice_token += 1
    _active_voice_token = 0
    _voice_node_id = ""
    if voice_player and is_instance_valid(voice_player):
        voice_player.stop()


func _on_voice_finished() -> void:
    if _active_voice_token == 0 or _active_voice_token != _voice_token:
        return
    var finished_node := _voice_node_id
    _active_voice_token = 0
    _voice_node_id = ""
    _set_ambience_ducked(false)
    speech_finished.emit(finished_node)


func _set_ambience_ducked(duck: bool) -> void:
    if duck == is_ducked:
        return
    is_ducked = duck
    var target_db := _base_ambience_db + (_duck_db if duck else 0.0)
    if _ambience_tween and _ambience_tween.is_valid():
        _ambience_tween.kill()
    if ambience_player and is_instance_valid(ambience_player):
        if use_crossfade_tween and is_inside_tree() and _crossfade_sec > 0.0:
            _ambience_tween = create_tween()
            _ambience_tween.tween_property(ambience_player, "volume_db", target_db, _crossfade_sec)
        else:
            ambience_player.volume_db = target_db
    if duck:
        _record("ambience_duck", {"db": _duck_db})
    else:
        _record("ambience_restore")
    ambience_ducked.emit(duck, target_db)


func _set_input_locked(locked: bool, record_release: bool) -> void:
    var changed := input_locked != locked
    input_locked = locked
    if not locked and record_release:
        _record("lock_released")
    if changed:
        input_lock_changed.emit(locked)


func _set_subtitle(speaker: String, subtitle: String) -> void:
    if subtitle_label and is_instance_valid(subtitle_label):
        if subtitle.is_empty():
            subtitle_label.text = ""
        elif speaker.is_empty():
            subtitle_label.text = subtitle
        else:
            subtitle_label.text = "%s: %s" % [speaker, subtitle]
    subtitle_changed.emit(speaker, subtitle)


func _record(event_name: String, extra: Dictionary = {}) -> void:
    var now := Time.get_ticks_msec() - _origin_ms
    if now < _last_t_ms:
        now = _last_t_ms
    _last_t_ms = now
    var entry := {"t_ms": now, "event": event_name}
    for key in extra:
        entry[key] = extra[key]
    _trace.append(entry)
    trace_recorded.emit(entry.duplicate(true))


func _load_audio(rel_path: Variant, assets_root: String, loop: bool) -> AudioStream:
    if not _non_empty_str(rel_path):
        _fail(ERR_INVALID_DATA, "audio path must be a non-empty string")
        return null
    var rel: String = rel_path
    if rel.is_absolute_path() or rel.begins_with("res://") or rel.begins_with("user://"):
        _fail(ERR_INVALID_DATA, "audio path must be relative: %s" % rel)
        return null
    for part in rel.replace("\\", "/").split("/"):
        if part == "..":
            _fail(ERR_INVALID_DATA, "audio path escapes assets root: %s" % rel)
            return null

    # Keep res:// intact so FileAccess can read assets mounted from a PCK.
    var full_path := assets_root.path_join(rel).simplify_path()
    if not FileAccess.file_exists(full_path):
        _fail(ERR_FILE_NOT_FOUND, "missing audio asset: %s" % rel)
        return null

    var ext := full_path.get_extension().to_lower()
    var stream: AudioStream = null
    if ext == "wav":
        var wav := AudioStreamWAV.load_from_file(full_path)
        if wav == null or wav.get_length() <= 0.0:
            _fail(ERR_FILE_CORRUPT, "unreadable wav asset: %s" % rel)
            return null
        if loop:
            wav.loop_mode = AudioStreamWAV.LOOP_FORWARD
            wav.loop_begin = 0
            wav.loop_end = int(round(wav.get_length() * float(wav.mix_rate)))
        stream = wav
    elif ext == "ogg":
        var ogg := AudioStreamOggVorbis.load_from_file(full_path)
        if ogg == null:
            _fail(ERR_FILE_CORRUPT, "unreadable ogg asset: %s" % rel)
            return null
        ogg.loop = loop
        stream = ogg
    elif ext == "mp3":
        var mp3 := AudioStreamMP3.load_from_file(full_path)
        if mp3 == null:
            _fail(ERR_FILE_CORRUPT, "unreadable mp3 asset: %s" % rel)
            return null
        mp3.loop = loop
        stream = mp3
    else:
        var res_candidate := assets_root.path_join(rel)
        if res_candidate.begins_with("res://") and ResourceLoader.exists(res_candidate):
            stream = ResourceLoader.load(res_candidate) as AudioStream
        if stream == null:
            _fail(ERR_FILE_UNRECOGNIZED, "unsupported audio format: %s" % rel)
            return null
    return stream


func _fail(code: Error, message: String) -> Error:
    last_error = message
    return code


static func _non_empty_str(value: Variant) -> bool:
    return value is String and not value.strip_edges().is_empty()


static func _is_finite_number(value: Variant) -> bool:
    return (value is int or value is float) and is_finite(float(value))


static func _string_list(value: Variant) -> bool:
    if not value is Array:
        return false
    for item in value:
        if not _non_empty_str(item):
            return false
    return true


static func _to_string_array(raw: Variant) -> Array[String]:
    var out: Array[String] = []
    if raw is Array:
        for item in raw:
            if item is String:
                out.append(item)
    return out


static func _has_flags(required: Array[String], flags: Array) -> bool:
    for req in required:
        if not flags.has(req):
            return false
    return true
