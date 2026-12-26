#!/usr/bin/env python3
"""Check one independent scene review against a visual report and a gameplay trace."""
import argparse
import json
import math
from pathlib import Path
from statistics import median
import struct
import sys
import zlib

from visual_report import load_rgba, sha256


def read_object(path):
    if not path.is_file():
        raise ValueError(f"missing file {path}")
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"expected a JSON object in {path}")
    return data


def text(value, field):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"missing text for {field}")
    return value.strip()


def number(value, field, *, positive=False):
    if (type(value) not in (int, float) or not math.isfinite(value)
            or value < 0 or (positive and value == 0)):
        raise ValueError(f"invalid number for {field}")
    return value


def check_views(manifest, report, review):
    if report["failures"] != []:
        raise ValueError(f"visual report failed {report['failures']}")
    views = []
    for role, keys in (("visual", ("before", "after", "target")), ("reverse", ("before", "after"))):
        name = text(review[role]["pair"], role)
        matches = [pair for pair in report["pairs"] if pair["name"] == name]
        if len(matches) != 1 or matches[0]["issues"] != []:
            raise ValueError(f"need one clean report pair for {name}")
        pair = matches[0]
        size = None
        for key in keys:
            path = manifest.parent / text(pair[key], key)
            if not path.is_file() or sha256(path) != pair[key + "SHA256"]:
                raise ValueError(f"missing or changed image {path}")
            w, h, pixels = load_rgba(path)
            if not any(pixels[3::4]) or pixels.count(pixels[:4]) == w * h:
                raise ValueError(f"blank image {path}")
            if size and size != (w, h):
                raise ValueError(f"unmatched dimensions in {name}")
            size = (w, h)
            if key != "before":
                if (size, pixels) in views:
                    raise ValueError("target, player and reverse views must be distinct")
                views.append((size, pixels))


def check_trace(trace, args, repairs):
    if trace["device"] != text(args.device, "target device"):
        raise ValueError("trace does not match target device")
    route = text(trace["route"], "route")
    steps = trace["steps"]
    if not isinstance(steps, list) or not steps:
        raise ValueError("missing gameplay steps")
    previous = -1
    for step in steps:
        start = number(step["input_ms"], "input_ms")
        end = number(step["response_ms"], "response_ms")
        if start <= previous or end < start:
            raise ValueError("invalid input and response order")
        previous = start
        action = text(step["input"], "input")
        expected = text(step["expected"], "expected")
        observed = text(step["observed"], "observed")
        if observed != expected:
            repairs.append(f"{route} at {start} ms, {action} expected {expected}, got {observed}")

    budget = number(args.budget_ms, "budget_ms", positive=True)
    for key in ("rest_ms", "motion_ms"):
        samples = trace[key]
        if not isinstance(samples, list) or len(samples) < 2:
            raise ValueError(f"need raw frame times in {key}")
        times = sorted(number(t, key, positive=True) for t in samples)
        p95 = times[math.ceil(len(times) * .95) - 1]
        print(f"{key} n={len(times)} median={median(times):g} p95={p95} budget={budget}")
        if p95 > budget:
            repairs.append(f"{key} p95 exceeds budget")


def check(args):
    review = read_object(args.review)
    maker = text(args.maker, "maker").casefold()
    reviewer = text(review["agent"], "agent").casefold()
    if (review["independent"] is not True or reviewer == maker
            or reviewer.replace("_", "-") in {"self", "self-review", "maker", "unknown", "n/a"}):
        raise ValueError("need a separate independent agent review")
    report = read_object(args.manifest)
    trace = read_object(args.trace)
    for key, path in (("manifest", args.manifest), ("trace", args.trace)):
        if review[key + "_sha256"] != sha256(path):
            raise ValueError(f"review does not cover this {key}")
    if text(report["after"], "after") != text(trace["build"], "build"):
        raise ValueError("trace and report are from different builds")
    check_views(args.manifest, report, review)

    repairs = []
    score = number(review["score"], "score")
    scale = number(review["out_of"], "out_of", positive=True)
    minimum = 8 if args.eight_of_ten else args.minimum
    if score > scale or (args.eight_of_ten and scale != 10):
        raise ValueError("score or threshold incompatible with review scale")
    print(f"{review['visual']['pair']} score={score}/{scale} minimum={minimum}")
    if minimum is not None:
        if number(minimum, "minimum") > scale:
            raise ValueError("minimum exceeds review scale")
        if score < minimum:
            repairs.append(f"below {minimum}/{scale}, {text(review['visual']['observation'], 'visual')}")
    for gate in ("visual", "reverse", "play"):
        finding = review[gate]
        observation = text(finding["observation"], gate)
        if type(finding["pass"]) is not bool:
            raise ValueError(f"need a boolean verdict for {gate}")
        if not finding["pass"]:
            repairs.append(f"{gate} failed, {observation}")
    check_trace(trace, args, repairs)
    return repairs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path, help="visual_report.py manifest.json")
    parser.add_argument("trace", type=Path, help="gameplay and timing JSON")
    parser.add_argument("review", type=Path, help="independent agent's JSON")
    parser.add_argument("--maker", required=True, help="implementer's agent ID")
    parser.add_argument("--device", required=True, help="required device and backend")
    parser.add_argument("--budget-ms", type=float, required=True, help="project p95 frame budget")
    policy = parser.add_mutually_exclusive_group()
    policy.add_argument("--minimum", type=float, help="project score floor (default verdict only)")
    policy.add_argument("--chazm", dest="eight_of_ten", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    try:
        repairs = check(args)
    except (KeyError, TypeError, ValueError, OSError, OverflowError, struct.error, zlib.error) as exc:
        parser.error(f"incomplete evidence, {exc}")
    for issue in repairs:
        print(f"REPAIR {issue}", file=sys.stderr)
    if not repairs:
        print("PASS recorded scene checks")
    return int(bool(repairs))


if __name__ == "__main__":
    sys.exit(main())
