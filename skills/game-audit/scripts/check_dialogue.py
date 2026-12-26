#!/usr/bin/env python3
"""Validate an audio-dialogue-quest scene manifest and optional runtime event trace."""
import argparse
from collections import deque
import json
import math
from pathlib import Path
import sys
import wave


def _string_list(value):
    return isinstance(value, list) and all(isinstance(item, str) and item.strip() for item in value)


def _check_audio_asset(rel_path, assets_root, label, errors, audio_info):
    if not isinstance(rel_path, str) or not rel_path.strip():
        errors.append(f"{label}: audio path must be a non-empty string")
        return
    asset = (assets_root / rel_path).resolve()
    if Path(rel_path).is_absolute() or assets_root not in asset.parents:
        errors.append(f"{label}: use a relative path inside the audio root")
        return
    if not asset.is_file():
        errors.append(f"{label}: missing audio asset {rel_path!r}")
        return
    size = asset.stat().st_size
    if size <= 0:
        errors.append(f"{label}: empty audio asset {rel_path!r}")
        return
    info = {"path": rel_path, "bytes": size}
    if asset.suffix.lower() == ".wav":
        try:
            with wave.open(str(asset), "rb") as wav:
                frames = wav.getnframes()
                rate = wav.getframerate()
                if frames <= 0 or rate <= 0:
                    errors.append(f"{label}: invalid wav duration in {rel_path!r}")
                    return
                wav.setpos(frames - 1)
                if len(wav.readframes(1)) != wav.getnchannels() * wav.getsampwidth():
                    errors.append(f"{label}: truncated WAV payload")
                    return
                info["duration_ms"] = round(frames * 1000.0 / rate, 1)
                info["channels"] = wav.getnchannels()
                info["sample_rate"] = rate
        except (wave.Error, EOFError, OSError) as exc:
            errors.append(f"{label}: unreadable wav {rel_path!r} ({exc})")
            return
    audio_info[label] = info


def validate_scene(scene, assets_root):
    errors = []
    warnings = []
    audio_info = {}

    if not isinstance(scene, dict):
        return ["scene manifest must be a JSON object"], warnings, {}

    # 1. Trigger
    trigger = scene.get("trigger")
    if not isinstance(trigger, dict) or not all(
        isinstance(trigger.get(key), str) and trigger[key].strip() for key in ("id", "kind")
    ):
        errors.append("trigger: requires non-empty 'id' and 'kind'")
    elif not _string_list(trigger.get("requires", [])):
        errors.append("trigger.requires: expected a list of non-empty strings")

    # 2. Ambience
    ambience = scene.get("ambience")
    if not isinstance(ambience, dict):
        errors.append("ambience: missing object")
    else:
        _check_audio_asset(ambience.get("bed"), assets_root, "ambience.bed", errors, audio_info)
        duck_db = ambience.get("duck_db")
        if type(duck_db) not in (int, float) or not math.isfinite(duck_db) or duck_db >= 0:
            errors.append("ambience.duck_db: must be a negative number (dB attenuation during speech)")
        crossfade = ambience.get("crossfade_ms")
        if type(crossfade) not in (int, float) or not math.isfinite(crossfade) or crossfade <= 0:
            errors.append("ambience.crossfade_ms: must be > 0")

    # 3. Quest definition
    quest = scene.get("quest")
    outcomes = set()
    initial_state = None
    if not isinstance(quest, dict) or not isinstance(quest.get("id"), str) or not quest["id"].strip():
        errors.append("quest: requires non-empty 'id'")
    else:
        initial_state = quest.get("initial")
        if not isinstance(initial_state, str) or not initial_state.strip():
            errors.append("quest.initial: must be a non-empty string")
        raw_outcomes = quest.get("outcomes")
        if not isinstance(raw_outcomes, list) or not raw_outcomes or not all(isinstance(x, str) and x.strip() for x in raw_outcomes):
            errors.append("quest.outcomes: must be a non-empty list of state names")
        else:
            outcomes = set(raw_outcomes)

    # 4. Nodes, dialogue, subtitles, voice assets, feedback, branches
    nodes = scene.get("nodes")
    start = scene.get("start")
    if not isinstance(nodes, dict) or not nodes:
        errors.append("nodes: must be a non-empty object")
        return errors, warnings, {"audio": audio_info}
    if not isinstance(start, str) or start not in nodes:
        errors.append(f"start: node {start!r} not found in nodes")
        return errors, warnings, {"audio": audio_info}

    # A choice can set state that a later node overrides. Count only final states.
    seen, reachable, reached_outcomes = set(), set(), set()
    queue = deque([(start, initial_state)])
    while queue:
        nid, incoming = queue.popleft()
        node = nodes[nid]
        reachable.add(nid)
        if not isinstance(node, dict):
            errors.append(f"node {nid!r}: must be an object")
            continue
        state = node.get("quest_state", incoming)
        if (nid, state) in seen:
            continue
        seen.add((nid, state))
        if node.get("end") is True:
            if state in outcomes:
                reached_outcomes.add(state)
            else:
                errors.append(f"node {nid!r}: no declared outcome at end ({state!r})")
            continue
        for edge in node.get("choices", [node]):
            if isinstance(edge, dict) and edge.get("next") in nodes:
                queue.append((edge["next"], edge.get("quest_state", state)))

    unreachable = sorted(set(nodes) - reachable)
    if unreachable:
        errors.append(f"nodes: unreachable from start {start!r}: {unreachable}")

    terminal_nodes = set()
    edges = {nid: [] for nid in reachable}

    for nid in sorted(reachable):
        node = nodes[nid]
        if not isinstance(node, dict):
            continue
        if not isinstance(node.get("speaker"), str) or not node["speaker"].strip():
            errors.append(f"node {nid!r}: missing non-empty 'speaker'")
        if not isinstance(node.get("subtitle"), str) or not node["subtitle"].strip():
            errors.append(f"node {nid!r}: missing non-empty 'subtitle'")

        if "voice" not in node:
            errors.append(f"node {nid!r}: specify voice or explicit null")
        voice = node.get("voice")
        if voice is not None:
            _check_audio_asset(voice, assets_root, f"node.{nid}.voice", errors, audio_info)
        else:
            warnings.append(f"node {nid!r}: unvoiced (subtitle-only fallback)")

        feedback = node.get("feedback")
        if not isinstance(feedback, list) or not feedback or not all(isinstance(f, str) and f.strip() for f in feedback):
            errors.append(f"node {nid!r}: requires non-empty 'feedback' list")

        qstate = node.get("quest_state")
        if qstate is not None:
            if qstate not in outcomes and qstate != initial_state:
                errors.append(f"node {nid!r}: unknown quest_state {qstate!r}")

        is_end = node.get("end") is True
        if sum((is_end, "choices" in node, "next" in node)) > 1:
            errors.append(f"node {nid!r}: specify exactly one of end, next or choices")
        choices = node.get("choices")
        nxt = node.get("next")
        if is_end:
            terminal_nodes.add(nid)
            continue

        if choices is not None:
            if not isinstance(choices, list) or not choices:
                errors.append(f"node {nid!r}: 'choices' must be a non-empty list")
                continue
            signatures = []
            seen_choice_ids = set()
            for idx, ch in enumerate(choices):
                if not isinstance(ch, dict):
                    errors.append(f"node {nid!r} choice[{idx}]: must be an object")
                    continue
                cid = ch.get("id")
                if not isinstance(cid, str) or not cid.strip():
                    errors.append(f"node {nid!r} choice[{idx}]: missing non-empty 'id'")
                elif cid in seen_choice_ids:
                    errors.append(f"node {nid!r}: duplicate choice id {cid!r}")
                else:
                    seen_choice_ids.add(cid)
                target = ch.get("next")
                if not isinstance(target, str) or target not in nodes:
                    errors.append(f"node {nid!r} choice {cid!r}: invalid next node {target!r}")
                else:
                    edges[nid].append(target)
                cq = ch.get("quest_state")
                if cq is not None:
                    if cq not in outcomes and cq != initial_state:
                        errors.append(f"node {nid!r} choice {cid!r}: unknown quest_state {cq!r}")
                if not _string_list(ch.get("requires", [])):
                    errors.append(f"node {nid!r} choice {cid!r}: requires must be a list of non-empty strings")
                effects = ch.get("effects", [])
                if not _string_list(effects):
                    errors.append(f"node {nid!r} choice {cid!r}: effects must be a list of non-empty strings")
                else:
                    signatures.append((target, cq, tuple(effects)))
            if len(signatures) >= 2 and len(set(signatures)) == 1:
                errors.append(f"node {nid!r}: all choices collapse to identical outcome (fake branch)")
        elif isinstance(nxt, str):
            if nxt not in nodes:
                errors.append(f"node {nid!r}: invalid next node {nxt!r}")
            else:
                edges[nid].append(nxt)
        else:
            errors.append(f"node {nid!r}: non-terminal node has neither 'choices' nor 'next'")

    # Check every reachable node can eventually reach an end node
    can_finish = set(terminal_nodes)
    changed = True
    while changed:
        changed = False
        for nid, targets in edges.items():
            if nid not in can_finish and any(t in can_finish for t in targets):
                can_finish.add(nid)
                changed = True
    trapped = sorted(reachable - can_finish)
    if trapped:
        errors.append(f"nodes: no path to any terminal node from {trapped}")

    # 5. Interrupt, failure, and recovery
    interrupt = scene.get("interrupt")
    if not isinstance(interrupt, dict):
        errors.append("interrupt: missing recovery specification")
    else:
        events = interrupt.get("events")
        if not isinstance(events, list) or not events or not all(isinstance(e, str) and e.strip() for e in events):
            errors.append("interrupt.events: must be a non-empty list")
        if interrupt.get("release_lock") is not True:
            errors.append("interrupt.release_lock: must be true to prevent input soft-lock")
        if interrupt.get("restore_ambience") is not True:
            errors.append("interrupt.restore_ambience: must be true to prevent stuck ducking")
        resume_node = interrupt.get("resume_node")
        failure_state = interrupt.get("failure_state")
        if resume_node is not None and resume_node not in nodes:
            errors.append(f"interrupt.resume_node: unknown node {resume_node!r}")
        if failure_state is not None:
            if failure_state not in outcomes:
                errors.append(f"interrupt.failure_state: unknown quest outcome {failure_state!r}")
            elif failure_state in outcomes:
                reached_outcomes.add(failure_state)
        if resume_node is None and failure_state is None:
            errors.append("interrupt: must define 'resume_node' or 'failure_state'")

    missing_outcomes = sorted(outcomes - reached_outcomes)
    if missing_outcomes:
        errors.append(f"quest.outcomes: unreachable outcomes {missing_outcomes}")

    stats = {
        "scene": scene.get("scene"),
        "nodes": len(nodes),
        "reachable_nodes": len(reachable),
        "terminal_nodes": len(terminal_nodes),
        "quest_outcomes_covered": sorted(reached_outcomes),
        "audio": audio_info,
    }
    return errors, warnings, stats


def load_trace(path):
    raw = path.read_text(encoding="utf-8").strip()
    if not raw:
        raise ValueError("trace file is empty")
    if raw.startswith("["):
        data = json.loads(raw)
        if not isinstance(data, list):
            raise ValueError("JSON trace must be a list of events")
        return data
    events = []
    for idx, line in enumerate(raw.splitlines(), 1):
        line = line.strip()
        if not line:
            continue
        obj = json.loads(line)
        if not isinstance(obj, dict):
            raise ValueError(f"trace line {idx}: expected JSON object")
        events.append(obj)
    return events


def validate_trace(scene, events):
    """Replay one encounter. State changes are reported after entering the target node."""
    if not events:
        return ["trace: no events recorded"], {}

    nodes = scene["nodes"]
    interrupt = scene["interrupt"]
    errors, visited, states = [], [], []
    expected = scene["quest"]["initial"]
    effects = []
    checkpoint = None
    current = None
    last_t = -1
    feedback = interruptions = resumes = reloads = 0
    ducked = interrupted = released = False
    pending_choice = None
    seen_feedback = False
    committed = False

    for i, ev in enumerate(events):
        if not isinstance(ev, dict):
            errors.append(f"trace[{i}]: event must be an object")
            continue
        t, kind = ev.get("t_ms"), ev.get("event")
        label = f"trace[{i}] {kind}"
        if type(t) not in (int, float) or not math.isfinite(t) or t < 0 or t < last_t:
            errors.append(f"{label}: invalid or decreasing timestamp")
        else:
            last_t = t
        if i == 0 and kind != "trigger":
            errors.append("trace: first event must be the scene trigger")
        if committed and kind not in ("lock_released", "ambience_restore", "feedback"):
            errors.append(f"{label}: encounter already ended")
            continue
        if interrupted and kind not in ("lock_released", "ambience_restore", "resume", "quest_state"):
            errors.append(f"{label}: interaction is interrupted")
            continue
        if kind == "trigger":
            if i or ev.get("id") != scene["trigger"]["id"]:
                errors.append(f"{label}: expected a single matching trigger")
        elif kind == "ambience_duck":
            ducked = True
            if ev.get("db", scene["ambience"]["duck_db"]) != scene["ambience"]["duck_db"]:
                errors.append(f"{label}: attenuation differs from scene")
        elif kind == "ambience_restore":
            ducked = False
        elif kind == "node":
            nid = ev.get("id")
            if not isinstance(nid, str) or nid not in nodes:
                errors.append(f"{label}: unknown node {nid!r}")
                continue
            if current is None:
                if nid != scene["start"]:
                    errors.append(f"{label}: wrong entry node")
            else:
                prior = nodes[current]
                if prior.get("choices"):
                    edges = [ch for ch in prior["choices"] if ch["next"] == nid and
                             (pending_choice is None or ch["id"] == pending_choice)]
                    if len(edges) != 1:
                        errors.append(f"{label}: impossible or ambiguous choice from {current} to {nid}")
                    else:
                        expected = edges[0].get("quest_state", expected)
                        effects.extend(edges[0].get("effects", []))
                elif prior.get("next") != nid:
                    errors.append(f"{label}: impossible transition {current} to {nid}")
            current = nid
            pending_choice = None
            if nodes[nid]["voice"] and not ducked:
                errors.append(f"{label}: voiced node {nid!r} needs ambience_duck before playback")
            expected = nodes[nid].get("quest_state", expected)
            if nid == interrupt.get("resume_node"):
                checkpoint = expected, effects.copy()
            visited.append(nid)
            seen_feedback = False
        elif kind == "choice":
            cid = ev.get("id")
            if pending_choice or not current or not any(
                ch["id"] == cid for ch in nodes[current].get("choices", [])
            ):
                errors.append(f"{label}: unavailable choice {cid!r}")
            pending_choice = cid
        elif kind == "feedback":
            if not current or ev.get("kind") not in nodes[current]["feedback"]:
                errors.append(f"{label}: feedback not declared at {current}")
            else:
                feedback += 1
                seen_feedback = True
        elif kind == "interrupt":
            if not current or ev.get("kind") not in interrupt["events"]:
                errors.append(f"{label}: invalid interrupt")
            interrupted, released = True, False
            pending_choice = None
            interruptions += 1
        elif kind == "reload":
            if not current or nodes[current].get("end") or pending_choice:
                errors.append(f"{label}: expected an active line before reload")
            interrupted, released, ducked = True, True, False
            reloads += 1
        elif kind == "lock_released":
            released = True
        elif kind == "resume":
            dest = interrupt.get("resume_node")
            if not interrupted or not dest or ev.get("node") != dest:
                errors.append(f"{label}: unexpected resume target")
                continue
            if not released:
                errors.append(f"{label}: resumed before lock_released")
            if ducked:
                errors.append(f"{label}: resumed before ambience_restore")
            interrupted = False
            current = dest
            visited.append(dest)
            seen_feedback = False
            if checkpoint:
                expected, prior_effects = checkpoint
                effects = prior_effects.copy()
            expected = nodes[dest].get("quest_state", expected)
            checkpoint = expected, effects.copy()
            resumes += 1
        elif kind == "quest_state":
            if interrupted and not released:
                errors.append(f"{label}: release input with lock_released before committing failure")
            if interrupted and ducked:
                errors.append(f"{label}: emit ambience_restore before committing failure")
            state = ev.get("state")
            required = interrupt.get("failure_state") if interrupted else expected
            if not required or state != required:
                errors.append(f"{label}: expected {required!r}, got {state!r}")
            required_effects = [] if interrupted else effects
            if "effects" in ev and ev["effects"] != required_effects:
                errors.append(f"{label}: expected effects {required_effects!r}, got {ev['effects']!r}")
            committed = interrupted or bool(current and nodes[current].get("end"))
            states.append(state)
        else:
            errors.append(f"{label}: unknown event")

    if interrupted:
        if not released:
            errors.append("trace: interrupted without lock_released")
        expected = interrupt.get("failure_state")
        if not expected:
            errors.append("trace: missing resume")
    elif not current or not nodes[current].get("end"):
        errors.append("trace: encounter did not reach a terminal node")
    if not visited or not feedback or (not interrupted and not seen_feedback):
        errors.append("trace: missing node or final engine feedback")
    if ducked:
        errors.append("trace: ambience remained ducked at end of trace")
    if not committed or not states or states[-1] != expected or expected not in scene["quest"]["outcomes"]:
        errors.append("trace: missing matching final quest_state")
    return errors, {"events": len(events), "visited_nodes": visited, "feedback_events": feedback,
                    "interrupts": interruptions, "reloads": reloads, "resumes": resumes, "quest_states": states}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scene", type=Path, help="Path to scene JSON manifest")
    parser.add_argument("--trace", type=Path, help="Optional runtime event trace (JSONL or JSON array)")
    parser.add_argument("--assets-root", type=Path, help="Base directory for relative audio paths (default: scene directory)")
    parser.add_argument("--json", action="store_true", help="Output machine-readable JSON")
    args = parser.parse_args()

    try:
        scene = json.loads(args.scene.read_text(encoding="utf-8"))
        assets_root = (args.assets_root or args.scene.parent).resolve()
        errors, warnings, stats = validate_scene(scene, assets_root)
        trace_stats = None
        if args.trace and not errors:
            events = load_trace(args.trace)
            trace_errors, trace_stats = validate_trace(scene, events)
            errors.extend(trace_errors)
    except (ValueError, TypeError, OSError, OverflowError) as exc:
        errors, warnings, stats, trace_stats = [f"invalid scene or trace: {exc}"], [], {}, None

    ok = not errors
    report = {"ok": ok, "stats": stats, "warnings": warnings, "errors": errors}
    if trace_stats is not None:
        report["trace"] = trace_stats

    if args.json:
        print(json.dumps(report, indent=2))
    else:
        status = "PASS" if ok else "FAIL"
        print(f"[{status}] scene={stats.get('scene') or args.scene.name} "
              f"nodes={stats.get('reachable_nodes', 0)}/{stats.get('nodes', 0)} "
              f"outcomes={len(stats.get('quest_outcomes_covered', []))}")
        if trace_stats:
            print(f"trace: events={trace_stats['events']} visited={len(trace_stats['visited_nodes'])} "
                  f"feedback={trace_stats['feedback_events']} interrupts={trace_stats['interrupts']} "
                  f"quest_states={trace_stats['quest_states']}")
        for w in warnings:
            print(f"WARN: {w}")
        for e in errors:
            print(f"ERROR: {e}")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
