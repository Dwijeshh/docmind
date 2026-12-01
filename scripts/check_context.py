#!/usr/bin/env python3
"""Check the per-directory CONTEXT.md convention.

  python scripts/check_context.py              # every tracked directory must have CONTEXT.md
  python scripts/check_context.py --base REF   # also require CONTEXT.md to change whenever
                                               # files in a directory changed since REF
"""
from __future__ import annotations
import argparse, subprocess, sys
from pathlib import PurePosixPath

CONTEXT = "CONTEXT.md"

def git(*args):
    out = subprocess.run(["git", *args], check=True, capture_output=True, text=True).stdout
    return [l for l in out.splitlines() if l]

def directories(files):
    dirs = {"."}
    for f in files:
        for p in PurePosixPath(f).parents:
            dirs.add(str(p))
    return dirs

def ctx(d):
    return CONTEXT if d == "." else f"{d}/{CONTEXT}"

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base")
    args = ap.parse_args()
    tracked = set(git("ls-files"))
    errors = [f"missing {ctx(d)}" for d in sorted(directories(sorted(tracked))) if ctx(d) not in tracked]
    if args.base:
        changed = git("diff", "--name-only", f"{args.base}...HEAD")
        cs = set(changed)
        needs = {str(PurePosixPath(f).parent) for f in changed if PurePosixPath(f).name != CONTEXT}
        for d in sorted(needs):
            if ctx(d) not in cs:
                errors.append(f"files changed in '{d}' but {ctx(d)} was not updated")
    if errors:
        print("CONTEXT.md check failed:")
        for e in errors:
            print(f"  - {e}")
        return 1
    print("CONTEXT.md check passed.")
    return 0

if __name__ == "__main__":
    sys.exit(main())
