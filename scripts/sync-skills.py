"""Compare an installed Git index and working copy with committed shared skills."""
import argparse
from pathlib import Path
import subprocess
import sys

SOURCE = Path(__file__).resolve().parents[1]


def git(root, *args, data=None):
    return subprocess.run(["git", "-C", root, *args], input=data,
                          stdout=subprocess.PIPE, check=True).stdout


def files(root, *args):
    result = {}
    for row in git(root, *args).split(b"\0"):
        if row:
            meta, path = row.decode().split("\t", 1)
            mode, kind, oid = meta.split()
            result[path.split("/", 1)[1] if path.startswith(".agents/") else path] = (mode, oid if kind == "blob" else kind)
    return result


def tree(ref):
    return files(SOURCE, "ls-tree", "-rz", ref, "--", "skills")


def compare(project, expected):
    index = files(project, "ls-files", "-sz", "--", ".agents/skills")
    drift = [p for p in expected if index.get(p) != expected[p]]
    paths = [".agents/" + p for p in expected]
    local = git(project, "diff", "--name-only", "-z", "--", *paths).decode().split("\0")[:-1]
    print(f"{project}: {len(expected)} shared files, {len(drift)} index differences, "
          f"{len(local)} working changes", flush=True)
    for p in drift:
        print("  INDEX", p)
    for p in local:
        print("  LOCAL", p)
    return drift, local


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("project", type=Path)
    cli.add_argument("--stage-from", metavar="BASE", help="apply and stage only the shared delta")
    args = cli.parse_args()
    root = args.project.resolve()
    if git(root, "rev-parse", "--show-prefix").strip() or root == SOURCE:
        cli.error("use the receiving repository root")
    target = tree("HEAD")
    if args.stage_from:
        base = git(SOURCE, "rev-parse", "--verify", "--end-of-options",
                   args.stage_from + "^{commit}").decode().strip()
        old = tree(base)
        if not old or old.keys() - target.keys():
            cli.error("missing base or upstream removals; review manually")
        if compare(root, old)[0]:
            cli.error("installed index differs from BASE; reconcile first")
        patch = git(SOURCE, "diff", "--binary", "--no-renames", "--no-ext-diff",
                    "-U1", base, "HEAD", "--", "skills")
        if patch:
            apply = ("apply", "--directory=.agents", "--whitespace=nowarn")
            for flags in [("--cached", "--check"), ("--check",), (), ("--cached",)]:
                git(root, *apply, *flags, data=patch)
    drift, local = compare(root, target)
    return 1 if drift else 2 if local else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except subprocess.CalledProcessError:
        sys.exit(1)
