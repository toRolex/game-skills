#!/usr/bin/env python3
"""Validate an audit and report its totals. Use --full or --sections for coverage."""
import argparse
import json
from pathlib import Path
import re

BUCKETS = ["HAVE", "PARTIAL", "MISSING", "N/A"]
STATUS = re.compile(r"HAVE(?: \(OFF\))?|(?:PARTIAL|MISSING)(?: \+ BUG)?|N/A")


def tally(text):
    counts = dict.fromkeys(BUCKETS, 0)
    bugs = off = 0
    sections = {}
    terms = {}
    section = "(none)"
    table = False
    for number, line in enumerate(text.splitlines(), 1):
        stripped = line.strip()
        if not stripped.startswith("|"):
            table = False
            if stripped.startswith("## "):
                section = stripped[3:].strip()
            continue
        cells = [c.strip() for c in re.split(r"(?<!\\)\|", stripped[1:-1] if stripped.endswith("|") else stripped[1:])]
        if [c.lower() for c in cells[:2]] == ["term", "status"]:
            table = True
            continue
        if not table or set(cells[0]) <= set("-: "):
            continue
        if len(cells) != 4 or not all(cells):
            raise ValueError(f"line {number}: expected term, status, evidence and opportunity")
        term = cells[0].strip("*`").strip().casefold()
        status = cells[1].strip("*").upper()
        if not STATUS.fullmatch(status):
            raise ValueError(f"line {number}: unrecognized status {cells[1]!r}")
        if term in terms:
            raise ValueError(f"line {number}: duplicate term {cells[0]!r}")
        terms[term] = section.casefold()
        bucket = status.split()[0]
        counts[bucket] += 1
        sections.setdefault(section, dict.fromkeys(BUCKETS, 0))[bucket] += 1
        bugs += status.endswith("+ BUG")
        off += status.endswith("(OFF)")
    if not terms:
        raise ValueError("no audit rows found")
    return counts, bugs, off, sections, terms


def totals_md(counts, bugs, off, sections):
    total = sum(counts.values())
    out = ["## Totals", "", "| status | terms |", "|---|---|"]
    out.append(f"| HAVE (of which {off} behind a switch that is off) | {counts['HAVE']} |")
    out.append(f"| PARTIAL | {counts['PARTIAL']} |")
    out.append(f"| MISSING | {counts['MISSING']} |")
    out.append(f"| N/A for this game | {counts['N/A']} |")
    out.append(f"| **total** | **{total}** |")
    out += ["", f"Bugs found while auditing: {bugs}.", "", "| section | HAVE | PARTIAL | MISSING | N/A |", "|---|---|---|---|---|"]
    for name, c in sections.items():
        out.append(f"| {name} | {c['HAVE']} | {c['PARTIAL']} | {c['MISSING']} | {c['N/A']} |")
    return "\n".join(out) + "\n"


def check_coverage(terms, headings):
    glossary = Path(__file__).resolve().parents[1] / "references/vocabulary.md"
    expected = {}
    names = set()
    for line in glossary.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            section = line[3:].strip().casefold()
            names.add(section)
        elif line.startswith("- **"):
            expected[line.split("**")[1].casefold()] = section
    if headings:
        selected = {name.strip().casefold() for name in headings}
        if selected - names:
            raise ValueError(f"unknown sections: {sorted(selected - names)}")
        expected = {key: name for key, name in expected.items() if name in selected}
    if expected != terms:
        missing = sorted(expected.keys() - terms.keys())
        extra = sorted(terms.keys() - expected.keys())
        misplaced = sorted(k for k in terms.keys() & expected.keys() if terms[k] != expected[k])
        raise ValueError(f"missing: {missing}; unexpected: {extra}; wrong sections: {misplaced}")

    for section in dict.fromkeys(expected.values()):
        ordered = [key for key, value in expected.items() if value == section]
        actual = [key for key, value in terms.items() if value == section]
        if actual != ordered:
            raise ValueError(f"{section}: put terms in vocabulary.md order")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--write", action="store_true")
    scope = parser.add_mutually_exclusive_group()
    scope.add_argument("--full", action="store_true")
    scope.add_argument("--sections", nargs="+", metavar="HEADING")
    args = parser.parse_args()
    try:
        text = args.path.read_text(encoding="utf-8")
        counts, bugs, off, sections, terms = tally(text)
        if args.full or args.sections:
            check_coverage(terms, args.sections)
    except (ValueError, OSError) as error:
        parser.error(str(error))
    total = len(terms)
    summary = totals_md(counts, bugs, off, sections)
    if args.write:
        # Own the generated tables only. Later headings and handwritten notes survive.
        headings = list(re.finditer(r"(?im)^## Totals[ \t]*$", text))
        if len(headings) > 1:
            parser.error("multiple Totals sections")
        if headings:
            header = headings[0]
            old = re.compile(
                r"\n\n\| status \| terms \|\n(?:\|.*\n)+\n"
                r"Bugs found while auditing: \d+\.\n\n\| section \|.*\n(?:\|.*(?:\n|$))+"
            ).match(text, header.end())
            tail = text[old.end() if old else header.end():]
            updated = text[:header.start()] + summary + tail
        else:
            updated = text.rstrip("\n") + "\n\n" + summary
        args.path.write_text(updated, encoding="utf-8")
    if args.json:
        print(json.dumps({"counts": counts, "total": total, "bugs": bugs,
                          "have_off": off, "sections": sections}, indent=2))
    else:
        print(summary)


if __name__ == "__main__":
    main()
