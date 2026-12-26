#!/usr/bin/env python3
"""Local decision and tracking helper for time-boxed focused trials.

Pure stdlib, deterministic, in-session only: never spawns processes, never
executes stored commands, and never modifies or rolls back project files.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import re
import statistics
import sys
import tempfile

STATE_VERSION = 1
DEFAULT_STATE = ".ambitious/trial.json"

UNIT_SECONDS = {
    "ms": 0.001,
    "s": 1.0, "sec": 1.0, "secs": 1.0, "second": 1.0, "seconds": 1.0,
    "m": 60.0, "min": 60.0, "mins": 60.0, "minute": 60.0, "minutes": 60.0,
    "h": 3600.0, "hr": 3600.0, "hrs": 3600.0, "hour": 3600.0, "hours": 3600.0,
    "d": 86400.0, "day": 86400.0, "days": 86400.0,
}

PASS_TOKENS = {"pass", "ok", "true", "1"}
FAIL_TOKENS = {"fail", "false", "0"}
IDENT_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")


def _single_line(value: str, field: str, allow_empty: bool = False) -> str:
    if not isinstance(value, str):
        raise ValueError(f"{field} must be text")
    if any(ch in value for ch in ("\n", "\r", "\x00")):
        raise ValueError(f"{field} must be a single line")
    cleaned = value.strip()
    if not cleaned and not allow_empty:
        raise ValueError(f"{field} must be non-empty")
    return cleaned


def _finite(value: float, field: str) -> float:
    if not math.isfinite(value):
        raise ValueError(f"{field} must be a finite number")
    return float(value)


def parse_duration(raw: str, allow_zero: bool = False) -> float:
    m = re.fullmatch(r"\s*([0-9]+(?:\.[0-9]+)?)\s*([a-zA-Z]+)\s*", raw or "")
    if not m:
        raise ValueError(f"invalid duration {raw!r}; examples: 2h, 20m, 90s")
    amount = float(m.group(1))
    unit = m.group(2).lower()
    if unit not in UNIT_SECONDS:
        raise ValueError(f"unknown duration unit {unit!r} in {raw!r}")
    secs = amount * UNIT_SECONDS[unit]
    if not math.isfinite(secs):
        raise ValueError(f"invalid duration {raw!r}")
    if allow_zero:
        if secs < 0:
            raise ValueError(f"duration must be >= 0, got {raw!r}")
    elif secs <= 0:
        raise ValueError(f"duration must be > 0, got {raw!r}")
    return secs


def fmt_duration(seconds: float) -> str:
    sign = "-" if seconds < 0 else ""
    s = abs(seconds)
    if s < 60.0:
        return f"{sign}{s:.0f}s" if s >= 10 or s == int(s) else f"{sign}{s:.1f}s"
    if s < 3600.0:
        return f"{sign}{s / 60.0:.1f}m"
    return f"{sign}{s / 3600.0:.2f}h"


def parse_timestamp(raw: str | None) -> float:
    if raw is None:
        return datetime.now(timezone.utc).timestamp()
    text = _single_line(raw, "now")
    if re.fullmatch(r"[0-9]+(?:\.[0-9]+)?", text):
        return _finite(float(text), "now")
    iso = text[:-1] + "+00:00" if text.endswith(("Z", "z")) else text
    try:
        dt = datetime.fromisoformat(iso)
    except ValueError as exc:
        raise ValueError(f"invalid timestamp {raw!r}; use ISO-8601 or epoch seconds") from exc
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.timestamp()


def fmt_timestamp(epoch: float) -> str:
    return datetime.fromtimestamp(epoch, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_bool_map(items: list[str] | None, field: str) -> dict[str, bool]:
    out: dict[str, bool] = {}
    for item in items or []:
        text = _single_line(item, field)
        if "=" not in text:
            raise ValueError(f"{field} entry {item!r} must be NAME=pass|fail")
        name, val = text.split("=", 1)
        name = name.strip()
        val_norm = val.strip().lower()
        if not IDENT_RE.fullmatch(name):
            raise ValueError(f"invalid {field} name {name!r}")
        if name in out:
            raise ValueError(f"duplicate {field} {name!r}")
        if val_norm in PASS_TOKENS:
            out[name] = True
        elif val_norm in FAIL_TOKENS:
            out[name] = False
        else:
            raise ValueError(f"invalid {field} value {val!r}; expected pass or fail")
    return out


def validate_names(names: list[str], field: str) -> list[str]:
    seen: list[str] = []
    for raw in names:
        name = _single_line(raw, field)
        if not IDENT_RE.fullmatch(name):
            raise ValueError(f"invalid {field} name {name!r}")
        if name in seen:
            raise ValueError(f"duplicate {field} {name!r}")
        seen.append(name)
    return seen


def norm_rel_path(raw: str) -> str:
    text = _single_line(raw, "path").replace("\\", "/")
    if not text or text.startswith("/") or re.match(r"^[A-Za-z]:", text):
        raise ValueError(f"path {raw!r} must be project-relative")
    parts: list[str] = []
    for part in text.split("/"):
        if part in ("", "."):
            continue
        if part == "..":
            raise ValueError(f"path {raw!r} must not traverse above project root")
        parts.append(part)
    if not parts:
        raise ValueError(f"path {raw!r} must name a specific file or subdirectory, not repo root")
    return "/".join(parts)


def paths_overlap(a: str, b: str) -> bool:
    pa, pb = a.split("/"), b.split("/")
    n = min(len(pa), len(pb))
    return pa[:n] == pb[:n]


def path_within(touched: str, owned: str) -> bool:
    pt, po = touched.split("/"), owned.split("/")
    return len(pt) >= len(po) and pt[:len(po)] == po


def load_state(path: Path) -> dict:
    if path.is_symlink():
        raise ValueError(f"refusing to follow symlink state file {path}")
    if not path.is_file():
        raise ValueError(f"state file {path} not found; run init first")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"cannot read state file {path}: {exc}") from exc
    if not isinstance(data, dict) or data.get("version") != STATE_VERSION:
        raise ValueError(f"unsupported or corrupt state file {path}")
    for change in data.get("hardenings", []):
        if "after_review" not in change:
            # Older logs cannot establish order on a tied timestamp. Require a fresh review.
            change["after_review"] = sum(r["recorded_at"] <= change["recorded_at"] for r in data["reviews"])
            change["after_trial"] = sum(t["recorded_at"] <= change["recorded_at"] for t in data["trials"])
    return data


def save_state(path: Path, state: dict) -> None:
    if path.is_symlink():
        raise ValueError(f"refusing to write through symlink {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(state, indent=2, ensure_ascii=False) + "\n"
    fd, tmp_name = tempfile.mkstemp(prefix=".trial-", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(payload)
        os.replace(tmp_name, path)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def get_entry(state: dict, entry_id: str) -> dict | None:
    if entry_id == "baseline":
        return state.get("baseline")
    for trial in state.get("trials", []):
        if trial["id"] == entry_id:
            return trial
    return None


def meets_target(score: float, target: float | None, direction: str, guards_ok: bool) -> bool:
    if target is None or not guards_ok:
        return False
    return score >= target if direction == "higher" else score <= target


def same_hypothesis_streak(trials: list[dict]) -> int:
    if not trials:
        return 0
    latest = trials[-1]
    if latest["verdict"] == "keep":
        return 0
    key = latest["hypothesis"].strip().casefold()
    streak = 0
    for trial in reversed(trials):
        if trial["verdict"] == "keep":
            break
        if trial["hypothesis"].strip().casefold() == key:
            streak += 1
        else:
            break
    return streak


def lineage(state: dict, entry_id: str):
    # Every trial starts from the last kept build. Discarded branches contribute nothing.
    yield state["baseline"]
    if entry_id == "baseline":
        return
    for trial in state["trials"]:
        if trial["verdict"] == "keep" or trial["id"] == entry_id:
            yield trial
        if trial["id"] == entry_id:
            return


def contributors(state: dict, entry_id: str) -> set[str]:
    return {
        maker.casefold() for build in lineage(state, entry_id)
        for maker in [build["author"], *build["integrates"]]
    }


def review_status(state: dict, entry_id: str) -> dict:
    ancestors = {entry["id"] for entry in lineage(state, entry_id)}
    makers = contributors(state, entry_id)
    required = set(state.get("required_checks", []))
    added_after = {
        name: change["after_review"]
        for change in state.get("hardenings", []) for name in change["added_checks"]
    }
    results = {}
    reviewers = {}
    for number, review in enumerate(state["reviews"], 1):
        if review["trial_id"] not in ancestors:
            continue
        failures = {name for name, passed in review["checks"].items() if not passed}
        if review["verdict"] != "pass" and not failures:
            # Older logs allowed unnamed findings. Use the review ID for a specific retest.
            failures.add(review["id"])
        required.update(failures)
        reviewer = review["reviewer"].casefold()
        if review["trial_id"] == entry_id and reviewer not in makers:
            if review["verdict"] == "pass":
                reviewers[reviewer] = number
                for name in review["checks"]:
                    if number > added_after.get(name, 0):
                        results[name] = "pass"
                    else:
                        results.pop(name, None)
            else:
                reviewers.pop(reviewer, None)
                results.update(dict.fromkeys(failures, review["verdict"]))

    failed = sorted(name for name, verdict in results.items() if verdict != "pass")
    missing = sorted(required - results.keys())
    pending = [
        w["worker"] for w in state["workers"]
        if w["role"] == "reviewer" and w["status"] != "discarded"
        and reviewers.get(w["worker"].casefold(), 0) <= w.get("assigned_after_review", 0)
    ]
    verdict = None
    if failed:
        verdict = "fail" if "fail" in results.values() else "needs_fix"
    elif results and not missing and not pending:
        verdict = "pass"
    return {
        "reviewed_pass": verdict == "pass",
        "review_verdict": verdict,
        "failed_checks": failed,
        "missing_checks": missing,
        "missing_reviewers": pending,
    }


def remaining_budget(state: dict, now: float) -> float | None:
    if state["clockless"] or state["budget_seconds"] is None:
        return None
    return state["budget_seconds"] - max(0.0, now - state["session_started_at"])


def at_trial_cap(state: dict) -> bool:
    return state["max_trials"] is not None and len(state["trials"]) >= state["max_trials"]


def needs_trial_before_hardening(state: dict, remaining: float | None) -> bool:
    changes = state.get("hardenings", [])
    return (
        remaining is None and state["max_trials"] is not None
        and bool(changes) and changes[-1]["after_trial"] == len(state["trials"])
    )


def require_sustain_bound(
    sustain: bool, budget: float | None, clockless: bool, max_trials: int | None
) -> None:
    if sustain and not ((budget is not None and not clockless) or max_trials is not None):
        raise ValueError("--sustain requires a wall-clock --budget or --max-trials")


def load_for_update(args: argparse.Namespace) -> tuple[dict, float]:
    state = load_state(Path(args.state))
    now = parse_timestamp(args.now)
    if now < state.get("updated_at", state["session_started_at"]):
        raise ValueError("timestamp precedes the last update")
    remaining = remaining_budget(state, now)
    if args.cmd not in ("resume", "collect") and remaining is not None and remaining <= 0:
        raise ValueError("budget exhausted, use report or resume with an authorized budget")
    expand_work = args.cmd == "harden" or (args.cmd == "assign" and args.role == "implementer")
    new_trial = args.cmd == "record" or expand_work
    if new_trial and at_trial_cap(state):
        raise ValueError("trial cap reached, use report or resume with an authorized higher --max-trials")
    if args.cmd == "harden" and needs_trial_before_hardening(state, remaining):
        raise ValueError("with only a trial cap, record a candidate before hardening again")
    if expand_work:
        decision = compute_decision(state, now)
        if remaining is not None and decision["time"]["remaining_explore_seconds"] <= 0:
            raise ValueError("delivery reserve reached, collect and review existing work")
        best = decision["best"]
        if (args.cmd == "harden" and decision["sustain"] and state["require_review"]
                and best and best["target_met"] and not best["reviewed_pass"]):
            raise ValueError("complete independent review of the current best before hardening")
    state["updated_at"] = now
    return state, now


def compute_decision(state: dict, now_epoch: float, next_duration: float | None = None) -> dict:
    budget = state.get("budget_seconds")
    clockless = bool(state.get("clockless"))
    configured_reserve = state.get("reserve_seconds") or 0.0
    durations = [t["duration_seconds"] for t in state["trials"] if t.get("duration_seconds") is not None]
    observed_turnaround = statistics.median(durations) if durations else None

    elapsed = None
    remaining_total = remaining_budget(state, now_epoch)
    effective_reserve = configured_reserve
    est_next_trial = next_duration if next_duration is not None else (observed_turnaround or 0.0)
    remaining_explore = None
    budget_exhausted = False
    enter_reserve = False

    if remaining_total is not None:
        elapsed = budget - remaining_total
        if observed_turnaround is not None:
            effective_reserve = max(configured_reserve, observed_turnaround)
        remaining_explore = remaining_total - effective_reserve
        budget_exhausted = remaining_total <= 0.0
        enter_reserve = (not budget_exhausted) and (
            remaining_explore <= 0.0 or (est_next_trial > 0.0 and remaining_explore < est_next_trial)
        )

    active_workers = [w["worker"] for w in state["workers"] if w["status"] == "active"]
    active_implementers = [
        w["worker"] for w in state["workers"]
        if w["role"] == "implementer" and w["status"] == "active"
    ]
    unintegrated = [
        w["worker"] for w in state["workers"]
        if w["role"] == "implementer" and w["status"] == "completed" and not w.get("integrated_in")
    ]

    best_id = state.get("best_id")
    best_entry = get_entry(state, best_id) if best_id else None
    target_met = bool(
        best_entry and meets_target(best_entry["score"], state.get("target"), state["direction"], best_entry["guards_ok"])
    )
    review = review_status(state, best_id) if best_id else {}
    review_failed = bool(review.get("failed_checks"))
    requires_review = bool(
        (state["require_review"] and (best_id != "baseline" or target_met))
        or review.get("missing_checks") or review.get("missing_reviewers")
    )
    needs_fresh_review = requires_review and not review.get("review_verdict")

    sustain = bool(state.get("sustain", False))
    stagnant = state["stagnant_trials"]
    stagnated = stagnant >= state["max_stagnant"]
    streak = same_hypothesis_streak(state["trials"][-stagnant:]) if stagnant else 0
    trial_cap_hit = at_trial_cap(state)

    # Build disclosures for any stop/delivery right now.
    disclosures: list[str] = []
    if clockless and budget is not None:
        disclosures.append(f"clock_unavailable: stated {fmt_duration(budget)} budget was not enforced by wall clock")
    if best_entry is None:
        disclosures.append("baseline_missing")
    else:
        if best_id == "baseline":
            disclosures.append("no_improvement_over_baseline")
        if not best_entry["guards_ok"]:
            disclosures.append("best_candidate_has_failing_guards")
        if state.get("target") is not None and not target_met:
            disclosures.append(f"target_not_met: best={best_entry['score']} vs target={state['target']}")
        if review_failed:
            disclosures.append(f"independent_review_failed: {best_id} ({', '.join(review['failed_checks'])})")
        elif needs_fresh_review:
            disclosures.append(f"independent_review_missing: {best_id} not independently verified")
        if review["missing_checks"]:
            disclosures.append("missing_review_checks: " + ", ".join(review["missing_checks"]))
        if review["missing_reviewers"]:
            disclosures.append("missing_reviewers: " + ", ".join(review["missing_reviewers"]))
    if active_workers:
        disclosures.append(f"active_workers_unfinished: {', '.join(active_workers)}")
    if unintegrated:
        disclosures.append(f"unintegrated_workers: {', '.join(unintegrated)}")

    closing = None
    if trial_cap_hit:
        closing = "stop_trial_cap", f"trial cap ({state['max_trials']}) reached"
    elif enter_reserve:
        closing = "stop_reserve_reached", "next trial would consume delivery reserve"
    elif (not sustain) and stagnated:
        closing = "stop_stagnant", f"stopped after {stagnant} consecutive non-improving trials"
    if (not sustain) and target_met and not review_failed and not unintegrated and not (trial_cap_hit and active_workers):
        closing = "stop_target_met", f"target met on {best_id}"

    if budget_exhausted:
        action, reason = "stop_budget_exhausted", "wall-clock budget exhausted, report unfinished checks"
    elif best_entry is None:
        action, reason = "record_baseline", "measure and record baseline before evaluating candidates"
    elif unintegrated and not trial_cap_hit:
        action, reason = "integrate_and_verify", f"combine and test collected slice(s): {', '.join(unintegrated)}"
    elif closing and active_implementers and not trial_cap_hit:
        action, reason = "collect_workers", "collect outstanding implementer results before final review and delivery"
    elif closing and needs_fresh_review and best_entry["guards_ok"]:
        action, reason = "run_independent_review", f"{closing[1]}, complete independent checks on {best_id}"
    elif closing and active_workers and not trial_cap_hit:
        action, reason = "collect_workers", "collect outstanding worker results before delivery"
    elif closing:
        action, reason = closing
    elif review_failed:
        action, reason = "fix_review_findings", f"address failed checks on {best_id}: {', '.join(review['failed_checks'])}"
    elif sustain and needs_fresh_review and best_entry["guards_ok"] and (target_met or stagnated):
        trigger = f"target met on {best_id}" if target_met else f"stagnated for {stagnant} trials"
        action, reason = "run_independent_review", f"{trigger}, complete independent checks on {best_id} before continuing"
    elif streak >= 2:
        action, reason = "switch_hypothesis", f"hypothesis failed {streak} times in a row, test a different mechanism"
    elif sustain and stagnated:
        action, reason = (
            "switch_hypothesis",
            f"stagnated for {stagnant} consecutive non-improving trials, pivot mechanism or add a discriminating test",
        )
    elif sustain and target_met and needs_trial_before_hardening(state, remaining_total):
        action, reason = "continue_trial", "record the next candidate against the harder requirements"
    elif sustain and target_met:
        if state["require_review"]:
            reason = (
                f"target met and verified on {best_id}, add a harder check or tighten target with harden, "
                "or push metric further while explore time remains"
            )
        else:
            reason = (
                f"target met on {best_id}, tighten target with harden or push metric further while explore time remains"
            )
        action = "expand_hard_cases"
    else:
        action, reason = "continue_trial", "run the next cheapest distinguishing trial"

    return {
        "action": action,
        "reason": reason,
        "stop": action.startswith("stop_"),
        "sustain": sustain,
        "session": state["session"],
        "trials_count": len(state["trials"]),
        "best": None if best_entry is None else {
            "id": best_id,
            "score": best_entry["score"],
            "ref": best_entry.get("ref", ""),
            "guards_ok": best_entry["guards_ok"],
            "target_met": target_met,
            **review,
        },
        "time": {
            "now": fmt_timestamp(now_epoch),
            "clockless": clockless,
            "budget_seconds": budget,
            "elapsed_seconds": None if elapsed is None else round(elapsed, 2),
            "remaining_total_seconds": None if remaining_total is None else round(remaining_total, 2),
            "configured_reserve_seconds": round(configured_reserve, 2) if budget is not None else None,
            "observed_turnaround_seconds": None if observed_turnaround is None else round(observed_turnaround, 2),
            "effective_reserve_seconds": round(effective_reserve, 2) if budget is not None and not clockless else None,
            "est_next_trial_seconds": round(est_next_trial, 2) if est_next_trial else None,
            "remaining_explore_seconds": None if remaining_explore is None else round(remaining_explore, 2),
        },
        "stagnation": {
            "stagnant_trials": stagnant,
            "max_stagnant": state["max_stagnant"],
            "same_hypothesis_streak": streak,
        },
        "workers": {
            "active": active_workers,
            "unintegrated": unintegrated,
        },
        "disclosures": disclosures,
    }


def _emit(payload: dict, as_json: bool, lines: list[str]) -> None:
    if as_json:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    else:
        print("\n".join(lines))


def cmd_init(args: argparse.Namespace) -> None:
    path = Path(args.state)
    if (path.exists() or path.is_symlink()) and not args.force:
        raise ValueError(f"{path} already exists; use report/decide/resume to reuse progress, or pass --force")
    goal = _single_line(args.goal, "goal")
    metric = _single_line(args.metric, "metric")
    target = _finite(args.target, "target") if args.target is not None else None
    min_delta = _finite(args.min_delta, "min_delta")
    if min_delta < 0:
        raise ValueError("min_delta must be >= 0")
    guards = validate_names(args.guards, "guard")
    checks = validate_names(args.review_checks, "review check")
    if checks and args.no_review:
        raise ValueError("--no-review conflicts with required --review-checks")
    if args.max_stagnant < 1:
        raise ValueError("max_stagnant must be >= 1")
    if args.max_trials is not None and args.max_trials < 1:
        raise ValueError("max_trials must be >= 1")

    budget = parse_duration(args.budget) if args.budget else None
    require_sustain_bound(bool(args.sustain), budget, bool(args.clockless), args.max_trials)
    if args.reserve is not None:
        reserve = parse_duration(args.reserve, allow_zero=True)
        if budget is None:
            raise ValueError("--reserve requires --budget")
        if reserve >= budget:
            raise ValueError("--reserve must be strictly smaller than --budget")
    else:
        reserve = round(budget * 0.2, 2) if budget is not None else 0.0

    now_epoch = parse_timestamp(args.now)
    state = {
        "version": STATE_VERSION,
        "goal": goal,
        "metric": metric,
        "direction": args.direction,
        "target": target,
        "min_delta": min_delta,
        "required_guards": guards,
        "required_checks": checks,
        "budget_seconds": budget,
        "reserve_seconds": reserve,
        "clockless": bool(args.clockless),
        "sustain": bool(args.sustain),
        "max_stagnant": args.max_stagnant,
        "max_trials": args.max_trials,
        "require_review": not args.no_review,
        "session": 1,
        "created_at": now_epoch,
        "session_started_at": now_epoch,
        "baseline": None,
        "best_id": None,
        "stagnant_trials": 0,
        "trials": [],
        "workers": [],
        "reviews": [],
        "hardenings": [],
    }
    save_state(path, state)
    decision = compute_decision(state, now_epoch)
    lines = [
        f"Initialized focused trial in {path}",
        f"Goal: {goal}",
        f"Metric: {metric} ({args.direction}" + (f", target={target}" if target is not None else "") + ")",
    ]
    if state["sustain"]:
        lines.append("Mode: sustain (continue exploring and hardening until reserve/cap/deadline)")
    lines.append(f"Next: {decision['action']} — {decision['reason']}")
    _emit({"state_file": str(path), "decision": decision}, args.json, lines)


def _check_required_guards(state: dict, guards: dict[str, bool]) -> None:
    missing = [g for g in state["required_guards"] if g not in guards]
    if missing:
        raise ValueError(f"missing required guard(s): {', '.join(missing)}")


def identity(raw: str, field: str) -> str:
    value = _single_line(raw, field)
    if not IDENT_RE.fullmatch(value):
        raise ValueError(f"invalid {field} id {value!r}")
    return value


def cmd_baseline(args: argparse.Namespace) -> None:
    path = Path(args.state)
    state, now_epoch = load_for_update(args)
    if state["baseline"] is not None:
        if not args.force:
            raise ValueError("baseline already recorded; pass --force only before recording trials")
        if state["trials"] or state["reviews"]:
            raise ValueError("cannot overwrite baseline after trials or reviews have been recorded")
    score = _finite(args.score, "score")
    guards = parse_bool_map(args.guard, "guard")
    _check_required_guards(state, guards)
    evidence = _single_line(args.evidence, "evidence")
    ref = _single_line(args.ref, "ref", allow_empty=True)
    note = _single_line(args.note, "note", allow_empty=True)

    guards_ok = all(guards.values())
    state["baseline"] = {
        "id": "baseline",
        "score": score,
        "guards": guards,
        "guards_ok": guards_ok,
        "evidence": evidence,
        "ref": ref,
        "note": note,
        "author": identity(args.author, "author"),
        "integrates": [],
        "recorded_at": now_epoch,
    }
    state["best_id"] = "baseline"
    save_state(path, state)
    decision = compute_decision(state, now_epoch)
    _emit(
        {"baseline": state["baseline"], "decision": decision},
        args.json,
        [
            f"Recorded baseline: {state['metric']}={score}, guards_ok={guards_ok}" + (f", ref={ref}" if ref else ""),
            f"Next: {decision['action']} — {decision['reason']}",
        ],
    )


def cmd_record(args: argparse.Namespace) -> None:
    path = Path(args.state)
    state, now_epoch = load_for_update(args)
    if state["baseline"] is None:
        raise ValueError("record baseline first before recording candidate trials")

    hypothesis = _single_line(args.hypothesis, "hypothesis")
    score = _finite(args.score, "score")
    guards = parse_bool_map(args.guard, "guard")
    _check_required_guards(state, guards)
    evidence = _single_line(args.evidence, "evidence")
    ref = _single_line(args.ref, "ref", allow_empty=True)
    author = identity(args.author, "author")
    note = _single_line(args.note, "note", allow_empty=True)
    duration = parse_duration(args.duration) if args.duration else None

    integrates: list[str] = []
    worker_index = {w["worker"]: w for w in state["workers"]}
    for wid in args.integrates or []:
        wid = _single_line(wid, "integrates")
        if wid in integrates:
            raise ValueError(f"duplicate worker {wid!r} in --integrates")
        worker = worker_index.get(wid)
        if worker is None:
            raise ValueError(f"unknown worker {wid!r} in --integrates")
        if worker["role"] != "implementer":
            raise ValueError(f"worker {wid!r} is role {worker['role']!r}, not implementer")
        if worker["status"] != "completed":
            raise ValueError(f"worker {wid!r} is {worker['status']!r}; collect it as completed before integrating")
        if worker.get("integrated_in"):
            raise ValueError(f"worker {wid!r} was already integrated in {worker['integrated_in']}")
        integrates.append(wid)

    trial_id = f"T-{len(state['trials']) + 1:03d}"
    failed_guards = sorted(k for k, ok in guards.items() if not ok)
    guards_ok = not failed_guards
    best_entry = get_entry(state, state["best_id"])
    assert best_entry is not None
    sign = 1 if state["direction"] == "higher" else -1
    candidate_score, best_score = score * sign, best_entry["score"] * sign

    if not guards_ok:
        verdict, verdict_reason = "discard", f"guard_failed ({', '.join(failed_guards)})"
    elif not best_entry["guards_ok"]:
        verdict, verdict_reason = "keep", "guards_restored"
    elif candidate_score > best_score and candidate_score >= best_score + state["min_delta"]:
        verdict, verdict_reason = "keep", "improved"
    elif candidate_score >= best_score and review_status(state, state["best_id"])["failed_checks"]:
        verdict, verdict_reason = "keep", "review_repair_pending"
    else:
        verdict, verdict_reason = "discard", "no_improvement"

    trial = {
        "id": trial_id,
        "session": state["session"],
        "hypothesis": hypothesis,
        "score": score,
        "guards": guards,
        "guards_ok": guards_ok,
        "failed_guards": failed_guards,
        "verdict": verdict,
        "verdict_reason": verdict_reason,
        "evidence": evidence,
        "ref": ref,
        "author": author,
        "integrates": integrates,
        "duration_seconds": duration,
        "note": note,
        "recorded_at": now_epoch,
    }
    state["trials"].append(trial)
    for wid in integrates:
        worker_index[wid]["integrated_in"] = trial_id

    if verdict == "keep":
        state["best_id"] = trial_id
        state["stagnant_trials"] = 0
    else:
        state["stagnant_trials"] += 1

    save_state(path, state)
    decision = compute_decision(state, now_epoch)
    best = decision["best"]
    _emit(
        {"trial": trial, "decision": decision},
        args.json,
        [
            f"{trial_id}: {verdict.upper()} ({verdict_reason}) | {state['metric']}={score}",
            f"Best retained: {best['id']} (score={best['score']}" + (f", ref={best['ref']}" if best["ref"] else "") + ")",
            f"Next: {decision['action']} — {decision['reason']}",
        ],
    )


def cmd_assign(args: argparse.Namespace) -> None:
    path = Path(args.state)
    state, now_epoch = load_for_update(args)
    worker = identity(args.worker, "worker")
    if any(w["worker"].casefold() == worker.casefold() for w in state["workers"]):
        raise ValueError(f"worker {worker!r} already exists")
    hypothesis = _single_line(args.hypothesis, "hypothesis", allow_empty=True)

    owns = list(dict.fromkeys(norm_rel_path(p) for p in args.owns))
    if args.role == "implementer" and not owns:
        raise ValueError("implementer assignment requires non-empty --owns paths")
    if args.role == "reviewer" and owns:
        raise ValueError("reviewer assignment must not claim --owns write paths")

    if args.role == "reviewer" and state["best_id"] and worker.casefold() in contributors(state, state["best_id"]):
        raise ValueError(f"reviewer {worker!r} contributed to the current best")

    conflicts: list[str] = []
    for active in state["workers"]:
        if active["status"] != "active":
            continue
        for req_p in owns:
            for held_p in active["owns"]:
                if paths_overlap(req_p, held_p):
                    conflicts.append(f"{req_p} overlaps {active['worker']}:{held_p}")
    if conflicts:
        raise ValueError("overlapping write ownership: " + "; ".join(conflicts))

    entry = {
        "worker": worker,
        "role": args.role,
        "owns": owns,
        "hypothesis": hypothesis,
        "status": "active",
        "assigned_at": now_epoch,
        "collected_at": None,
        "evidence": "",
        "touched": [],
        "scope_violations": [],
        "ref": "",
        "summary": "",
        "integrated_in": None,
    }
    if args.role == "reviewer":
        entry["assigned_after_review"] = len(state["reviews"])
    state["workers"].append(entry)
    save_state(path, state)
    _emit(
        {"worker": entry},
        args.json,
        [
            f"Assigned {worker} ({args.role})" + (f" owns: {', '.join(owns)}" if owns else " (read-only)"),
        ],
    )


def cmd_collect(args: argparse.Namespace) -> None:
    path = Path(args.state)
    state, now_epoch = load_for_update(args)
    worker_id = _single_line(args.worker, "worker")
    target = next((w for w in state["workers"] if w["worker"] == worker_id), None)
    if target is None:
        raise ValueError(f"unknown worker {worker_id!r}")
    if target["status"] != "active":
        raise ValueError(f"worker {worker_id!r} is already {target['status']!r}")

    evidence = _single_line(args.evidence, "evidence", allow_empty=(args.status != "completed"))
    ref = _single_line(args.ref, "ref", allow_empty=True)
    summary = _single_line(args.summary, "summary", allow_empty=True)
    touched = [norm_rel_path(p) for p in (args.touched or [])]

    violations = [p for p in touched if not any(path_within(p, owned) for owned in target["owns"])]
    if violations and args.status == "completed":
        raise ValueError(
            f"worker {worker_id!r} touched path(s) outside assigned ownership: {', '.join(violations)}"
        )

    target["status"] = args.status
    target["collected_at"] = now_epoch
    target["evidence"] = evidence
    target["touched"] = touched
    target["scope_violations"] = violations
    target["ref"] = ref
    target["summary"] = summary
    save_state(path, state)
    decision = compute_decision(state, now_epoch)
    _emit(
        {"worker": target, "decision": decision},
        args.json,
        [
            f"Collected {worker_id}: {args.status}" + (f" (scope violations: {', '.join(violations)})" if violations else ""),
            f"Next: {decision['action']} — {decision['reason']}",
        ],
    )


def cmd_review(args: argparse.Namespace) -> None:
    path = Path(args.state)
    state, now_epoch = load_for_update(args)
    trial_id = _single_line(args.trial, "trial") if args.trial else state.get("best_id")
    if not trial_id:
        raise ValueError("no baseline or candidate trial to review yet")
    entry = get_entry(state, trial_id)
    if entry is None:
        raise ValueError(f"trial {trial_id!r} not found")

    reviewer = identity(args.reviewer, "reviewer")
    if reviewer.casefold() in contributors(state, trial_id):
        raise ValueError(f"reviewer {reviewer!r} is not independent of {trial_id} author/workers")

    checks = parse_bool_map(args.check, "check")
    failed_checks = sorted(k for k, ok in checks.items() if not ok)
    if args.verdict == "pass":
        if failed_checks:
            raise ValueError(f"cannot record pass review with failing check(s): {', '.join(failed_checks)}")
        if not entry["guards_ok"]:
            raise ValueError(f"cannot record pass review for {trial_id} while required guards fail")
    elif not failed_checks:
        raise ValueError("a fail or needs_fix verdict must name at least one failing --check")

    evidence = _single_line(args.evidence, "evidence")
    note = _single_line(args.note, "note", allow_empty=True)

    review = {
        "id": f"R-{len(state['reviews']) + 1:03d}",
        "trial_id": trial_id,
        "reviewer": reviewer,
        "verdict": args.verdict,
        "checks": checks,
        "evidence": evidence,
        "note": note,
        "recorded_at": now_epoch,
    }
    state["reviews"].append(review)
    save_state(path, state)
    decision = compute_decision(state, now_epoch)
    _emit(
        {"review": review, "decision": decision},
        args.json,
        [
            f"Recorded {review['id']} by {reviewer} on {trial_id}: {args.verdict.upper()}",
            f"Next: {decision['action']} — {decision['reason']}",
        ],
    )


def cmd_harden(args: argparse.Namespace) -> None:
    path = Path(args.state)
    state, now_epoch = load_for_update(args)
    checks = validate_names(args.check, "review check")
    if not checks and args.target is None:
        raise ValueError("harden requires at least one --check or a stricter --target")
    if checks and not state["require_review"]:
        raise ValueError("cannot add review checks when --no-review is active")

    existing = set(state.get("required_checks", []))
    already = [name for name in checks if name in existing]
    if already:
        raise ValueError(f"review check(s) already required: {', '.join(already)}")

    previous_target = state.get("target")
    new_target = previous_target
    if args.target is not None:
        new_target = _finite(args.target, "target")
        sign = 1 if state["direction"] == "higher" else -1
        if previous_target is not None and new_target * sign <= previous_target * sign:
            raise ValueError(
                f"new target ({new_target}) must be strictly stricter than current target ({previous_target})"
            )
        best_id = state.get("best_id")
        best_entry = get_entry(state, best_id) if best_id else None
        if best_entry is not None and best_entry["guards_ok"] and new_target * sign <= best_entry["score"] * sign:
            raise ValueError(
                f"new target ({new_target}) must improve on current best ({best_entry['score']})"
            )

    note = _single_line(args.note, "note", allow_empty=True)
    state.setdefault("required_checks", []).extend(checks)
    if args.target is not None:
        state["target"] = new_target

    hardenings = state.setdefault("hardenings", [])
    record = {
        "id": f"H-{len(hardenings) + 1:03d}",
        "session": state["session"],
        "after_trial": len(state["trials"]),
        "after_review": len(state["reviews"]),
        "added_checks": checks,
        "previous_target": previous_target,
        "target": state.get("target"),
        "note": note,
        "recorded_at": now_epoch,
    }
    hardenings.append(record)
    save_state(path, state)
    decision = compute_decision(state, now_epoch)
    parts: list[str] = []
    if checks:
        parts.append(f"added check(s): {', '.join(checks)}")
    if args.target is not None:
        parts.append(f"target={new_target}")
    _emit(
        {"hardening": record, "decision": decision},
        args.json,
        [
            f"Hardened trial ({record['id']}): " + "; ".join(parts),
            f"Next: {decision['action']} — {decision['reason']}",
        ],
    )


def cmd_resume(args: argparse.Namespace) -> None:
    path = Path(args.state)
    state, now_epoch = load_for_update(args)
    if args.clockless and args.with_clock:
        raise ValueError("cannot combine --clockless and --with-clock")
    if args.sustain and args.no_sustain:
        raise ValueError("cannot combine --sustain and --no-sustain")

    new_budget = parse_duration(args.budget) if args.budget is not None else state["budget_seconds"]
    new_reserve = state["reserve_seconds"]
    if args.budget is not None and args.reserve is None:
        new_reserve = round(new_budget * 0.2, 2)
    if args.reserve is not None:
        new_reserve = parse_duration(args.reserve, allow_zero=True)
        if new_budget is None:
            raise ValueError("--reserve requires a budget")
        if new_reserve >= new_budget:
            raise ValueError("--reserve must be strictly smaller than budget")

    new_max_stagnant = state["max_stagnant"]
    if args.max_stagnant is not None:
        if args.max_stagnant < 1:
            raise ValueError("max_stagnant must be >= 1")
        new_max_stagnant = args.max_stagnant

    new_max_trials = state["max_trials"]
    if args.max_trials is not None:
        if args.max_trials <= len(state["trials"]):
            raise ValueError(f"max_trials ({args.max_trials}) must exceed completed trials ({len(state['trials'])})")
        new_max_trials = args.max_trials

    new_clockless = True if args.clockless else (False if args.with_clock else state["clockless"])
    new_sustain = True if args.sustain else (False if args.no_sustain else bool(state.get("sustain", False)))
    require_sustain_bound(new_sustain, new_budget, new_clockless, new_max_trials)

    if args.budget is not None:
        state["budget_seconds"] = new_budget
        state["session_started_at"] = now_epoch
    state["reserve_seconds"] = new_reserve
    state["max_stagnant"] = new_max_stagnant
    state["max_trials"] = new_max_trials
    state["clockless"] = new_clockless
    state["sustain"] = new_sustain

    state["session"] += 1
    state["stagnant_trials"] = 0
    if args.note:
        state.setdefault("notes", []).append({
            "session": state["session"],
            "recorded_at": now_epoch,
            "note": _single_line(args.note, "note"),
        })
    save_state(path, state)
    decision = compute_decision(state, now_epoch)
    _emit(
        {"session": state["session"], "decision": decision},
        args.json,
        [
            f"Resumed session {state['session']} reusing {len(state['trials'])} trial(s), best={state['best_id']}",
            f"Next: {decision['action']} — {decision['reason']}",
        ],
    )


def cmd_decide(args: argparse.Namespace) -> None:
    path = Path(args.state)
    state = load_state(path)
    now_epoch = parse_timestamp(args.now)
    next_dur = parse_duration(args.next_duration) if args.next_duration else None
    decision = compute_decision(state, now_epoch, next_dur)

    t = decision["time"]
    lines = [
        f"Action: {decision['action']} (stop={decision['stop']})",
        f"Reason: {decision['reason']}",
    ]
    if decision["sustain"]:
        lines.append("Mode: sustain")
    if decision["best"]:
        b = decision["best"]
        lines.append(
            f"Best: {b['id']} ({state['metric']}={b['score']}, guards_ok={b['guards_ok']}, "
            f"reviewed_pass={b['reviewed_pass']}" + (f", ref={b['ref']}" if b["ref"] else "") + ")"
        )
    if t["budget_seconds"] is not None:
        if t["clockless"]:
            lines.append(f"Time: clockless (stated budget {fmt_duration(t['budget_seconds'])})")
        else:
            lines.append(
                f"Time: remaining={fmt_duration(t['remaining_total_seconds'])}, "
                f"effective_reserve={fmt_duration(t['effective_reserve_seconds'])}, "
                f"explore_left={fmt_duration(t['remaining_explore_seconds'])}"
            )
    if decision["disclosures"]:
        lines.append("Disclosures: " + "; ".join(decision["disclosures"]))
    _emit(decision, args.json, lines)


def cmd_report(args: argparse.Namespace) -> None:
    path = Path(args.state)
    state = load_state(path)
    now_epoch = parse_timestamp(args.now)
    next_dur = parse_duration(args.next_duration) if args.next_duration else None
    decision = compute_decision(state, now_epoch, next_dur)

    if args.json:
        print(json.dumps({"state": state, "decision": decision}, indent=2, ensure_ascii=False))
        return

    lines = [
        f"# Focused Trial Report (session {state['session']})",
        "",
        f"- **Goal:** {state['goal']}",
        f"- **Metric:** `{state['metric']}` ({state['direction']}"
        + (f", target={state['target']}" if state["target"] is not None else "") + ")",
        f"- **Decision:** `{decision['action']}` — {decision['reason']}",
    ]
    if decision["sustain"]:
        lines.append("- **Mode:** sustain (continue exploring and hardening until delivery reserve/cap/deadline)")
    t = decision["time"]
    if t["budget_seconds"] is not None:
        if t["clockless"]:
            lines.append(f"- **Budget:** {fmt_duration(t['budget_seconds'])} (clockless — not wall-clock enforced)")
        else:
            lines.append(
                f"- **Budget:** {fmt_duration(t['budget_seconds'])} | "
                f"remaining `{fmt_duration(t['remaining_total_seconds'])}` | "
                f"effective reserve `{fmt_duration(t['effective_reserve_seconds'])}` | "
                f"explore left `{fmt_duration(t['remaining_explore_seconds'])}`"
            )

    base = state["baseline"]
    best = get_entry(state, state["best_id"]) if state["best_id"] else None
    if base:
        lines.append(
            f"- **Baseline:** {base['score']} (guards_ok={base['guards_ok']}"
            + (f", ref=`{base['ref']}`" if base["ref"] else "") + f") — {base['evidence']}"
        )
    if best:
        delta = best["score"] - base["score"] if base else 0.0
        lines.append(
            f"- **Best retained:** `{best['id']}` = {best['score']} (delta={delta:+g}, guards_ok={best['guards_ok']}"
            + (f", ref=`{best['ref']}`" if best["ref"] else "") + f") — {best['evidence']}"
        )

    if state["trials"]:
        lines.extend([
            "",
            "## Trials",
            "",
            "| ID | Verdict | Score | Guards | Duration | Hypothesis | Evidence |",
            "|---|---|---:|---|---|---|---|",
        ])
        for tr in state["trials"]:
            dur = fmt_duration(tr["duration_seconds"]) if tr["duration_seconds"] is not None else "-"
            g = "ok" if tr["guards_ok"] else "fail:" + ",".join(tr["failed_guards"])
            lines.append(
                f"| {tr['id']} | {tr['verdict']} ({tr['verdict_reason']}) | {tr['score']} | {g} | {dur} | {tr['hypothesis']} | {tr['evidence']} |"
            )

    if state["workers"]:
        lines.extend([
            "",
            "## Workers",
            "",
            "| Worker | Role | Status | Owns | Integrated | Evidence |",
            "|---|---|---|---|---|---|",
        ])
        for w in state["workers"]:
            owns = ", ".join(w["owns"]) if w["owns"] else "(read-only)"
            integ = w.get("integrated_in") or ("pending" if w["role"] == "implementer" and w["status"] == "completed" else "-")
            lines.append(f"| {w['worker']} | {w['role']} | {w['status']} | `{owns}` | {integ} | {w['evidence'] or '-'} |")

    if state["reviews"]:
        lines.extend([
            "",
            "## Independent Reviews",
            "",
            "| ID | Trial | Reviewer | Verdict | Checks | Evidence |",
            "|---|---|---|---|---|---|",
        ])
        for r in state["reviews"]:
            checks = ", ".join(f"{k}={'pass' if passed else 'fail'}" for k, passed in r["checks"].items())
            lines.append(f"| {r['id']} | {r['trial_id']} | {r['reviewer']} | {r['verdict']} | {checks} | {r['evidence']} |")

    if state.get("hardenings"):
        lines.extend([
            "",
            "## Hardening",
            "",
            "| ID | Session | Added Checks | Target | Note |",
            "|---|---:|---|---:|---|",
        ])
        for h in state["hardenings"]:
            added = ", ".join(h["added_checks"]) if h["added_checks"] else "-"
            tgt = "-" if h["target"] is None else str(h["target"])
            lines.append(f"| {h['id']} | {h['session']} | {added} | {tgt} | {h['note'] or '-'} |")

    if decision["disclosures"]:
        lines.extend(["", "## Disclosures", ""])
        for item in decision["disclosures"]:
            lines.append(f"- {item}")

    print("\n".join(lines))


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)

    def add_common(sp: argparse.ArgumentParser, with_now: bool = True) -> None:
        sp.add_argument("--state", default=DEFAULT_STATE, help=f"Trial JSON state path (default: {DEFAULT_STATE})")
        if with_now:
            sp.add_argument("--now", help="Optional ISO-8601 timestamp or epoch seconds (default: current UTC)")
        sp.add_argument("--json", action="store_true", help="Emit structured JSON output")

    i = sub.add_parser("init", help="Initialize a new focused trial state file.")
    add_common(i)
    i.add_argument("--goal", required=True, help="Player-visible objective for this trial")
    i.add_argument("--metric", required=True, help="Primary discriminator name")
    i.add_argument("--direction", required=True, choices=["higher", "lower"], help="Whether higher or lower score is better")
    i.add_argument("--target", type=float, help="Optional score threshold to stop early once reached with guards passing")
    i.add_argument("--min-delta", type=float, default=0.0, help="Minimum score gain required to replace current best (default: 0)")
    i.add_argument("--guards", nargs="*", default=[], help="Required invariant names that must hold on every kept trial")
    i.add_argument("--review-checks", nargs="+", default=[], help="Required independent checks on the retained build")
    i.add_argument("--budget", help="Optional total time budget (e.g. 2h, 90m)")
    i.add_argument("--reserve", help="Delivery/integration reserve (default: 20%% of budget)")
    i.add_argument("--max-stagnant", type=int, default=3, help="Consecutive non-improving trials before stopping (default: 3)")
    i.add_argument("--max-trials", type=int, help="Cap candidate trials. Without a running clock, harden once per trial.")
    i.add_argument("--no-review", action="store_true", help="Do not require an independent review before clean delivery")
    i.add_argument("--clockless", action="store_true", help="Record stated budget without wall-clock enforcement (always disclosed)")
    i.add_argument(
        "--sustain",
        action="store_true",
        help="Keep exploring, pivoting on stagnation, and hardening after target is met until reserve/cap/deadline",
    )
    i.add_argument("--force", action="store_true", help="Overwrite an existing state file")
    i.set_defaults(func=cmd_init)

    b = sub.add_parser("baseline", help="Record the measured baseline before testing candidates.")
    add_common(b)
    b.add_argument("--score", type=float, required=True, help="Baseline value for the primary metric")
    b.add_argument("--guard", action="append", default=[], metavar="NAME=pass|fail", help="Guard observation (repeatable)")
    b.add_argument("--evidence", required=True, help="Capture path, route, or command summary proving the baseline")
    b.add_argument("--ref", default="", help="Optional commit, tag, or snapshot label")
    b.add_argument("--author", default="integrator", help="Author identity for independence checks (default: integrator)")
    b.add_argument("--note", default="", help="Optional observation note")
    b.add_argument("--force", action="store_true", help="Replace baseline before any trial is recorded")
    b.set_defaults(func=cmd_baseline)

    r = sub.add_parser("record", help="Record a combined-build trial and evaluate keep/discard.")
    add_common(r)
    r.add_argument("--hypothesis", required=True, help="Mechanism tested in this trial")
    r.add_argument("--score", type=float, required=True, help="Measured value for the primary metric")
    r.add_argument("--guard", action="append", default=[], metavar="NAME=pass|fail", help="Guard observation (repeatable)")
    r.add_argument("--evidence", required=True, help="Matched evidence from running the combined build")
    r.add_argument("--ref", default="", help="Optional commit, branch, or build label")
    r.add_argument("--author", default="integrator", help="Author identity for independence checks (default: integrator)")
    r.add_argument("--duration", help="Observed turnaround duration for this trial (e.g. 12m)")
    r.add_argument("--integrates", nargs="*", default=[], help="Completed implementer worker ID(s) combined in this build")
    r.add_argument("--note", default="", help="Optional observation note")
    r.set_defaults(func=cmd_record)

    a = sub.add_parser("assign", help="Register a worker slice with non-overlapping write ownership.")
    add_common(a)
    a.add_argument("--worker", required=True, help="Unique worker slice identifier")
    a.add_argument("--role", choices=["implementer", "reviewer"], default="implementer")
    a.add_argument("--owns", nargs="*", default=[], help="Project-relative files/dirs owned for writing (implementer only)")
    a.add_argument("--hypothesis", default="", help="Optional slice hypothesis")
    a.set_defaults(func=cmd_assign)

    c = sub.add_parser("collect", help="Collect worker evidence, verify write boundaries, and release ownership.")
    add_common(c)
    c.add_argument("--worker", required=True, help="Active worker identifier")
    c.add_argument("--status", required=True, choices=["completed", "blocked", "discarded"])
    c.add_argument("--evidence", default="", help="Evidence returned by the worker (required for completed)")
    c.add_argument("--touched", nargs="*", default=[], help="Project-relative files modified by this worker")
    c.add_argument("--ref", default="", help="Optional commit, patch, or branch reference")
    c.add_argument("--summary", default="", help="Optional short summary")
    c.set_defaults(func=cmd_collect)

    rv = sub.add_parser("review", help="Record an independent review of a candidate trial.")
    add_common(rv)
    rv.add_argument("--reviewer", required=True, help="Independent reviewer identity (must differ from author/workers)")
    rv.add_argument("--trial", help="Trial ID to review (default: current best)")
    rv.add_argument("--verdict", required=True, choices=["pass", "fail", "needs_fix"])
    rv.add_argument("--check", action="append", required=True, metavar="NAME=pass|fail", help="Review check result (repeatable)")
    rv.add_argument("--evidence", required=True, help="Observed evidence from held-out view/route/replay")
    rv.add_argument("--note", default="", help="Optional findings or defect owner")
    rv.set_defaults(func=cmd_review)

    hd = sub.add_parser("harden", help="Add new required independent review checks and/or tighten the target bar.")
    add_common(hd)
    hd.add_argument("--check", action="extend", nargs="+", default=[], help="Required checks to verify in a new review")
    hd.add_argument("--target", type=float, help="Strictly stricter target that also improves on the current best")
    hd.add_argument("--note", default="", help="Why this hard case or stricter bar matters")
    hd.set_defaults(func=cmd_harden)

    rs = sub.add_parser("resume", help="Reset stagnation and keep the existing deadline unless --budget is supplied.")
    add_common(rs)
    rs.add_argument("--budget", help="Optional new time budget for this resumed session")
    rs.add_argument("--reserve", help="Optional new delivery reserve")
    rs.add_argument("--max-stagnant", type=int, help="Optional updated stagnation threshold")
    rs.add_argument("--max-trials", type=int, help="Optional updated total trial cap")
    rs.add_argument("--clockless", action="store_true", help="Switch to clockless mode")
    rs.add_argument("--with-clock", action="store_true", help="Switch to wall-clock mode")
    rs.add_argument("--sustain", action="store_true", help="Enable sustained exploration mode")
    rs.add_argument("--no-sustain", action="store_true", help="Return to standard stop-on-target/stagnation mode")
    rs.add_argument("--note", default="", help="Optional resumption note")
    rs.set_defaults(func=cmd_resume)

    d = sub.add_parser("decide", help="Compute the deterministic next action from time, reserve, stagnation, and review state.")
    add_common(d)
    d.add_argument("--next-duration", help="Optional estimated duration of the next planned trial")
    d.set_defaults(func=cmd_decide)

    rp = sub.add_parser("report", help="Render a Markdown or JSON summary for resumption or final delivery.")
    add_common(rp)
    rp.add_argument("--next-duration", help="Optional estimated duration of the next planned trial")
    rp.set_defaults(func=cmd_report)

    return p


def main(argv: list[str] | None = None) -> None:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        args.func(args)
    except ValueError as exc:
        sys.exit(f"Error: {exc}")


if __name__ == "__main__":
    main()
