"""Collect the Refs IDs of a branch for its squash commit.

Usage: squash_refs.py <base> <branch>

Run on ``<branch>``, with origo installed. Prints the union of every ``Refs:``
line of the commits in ``<base>..<branch>``, ordered by kind and wrapped at 72
columns, and keeps only the IDs that .githooks/commit-msg accepts on the
squash: IDs in the spec at the branch's head and IDs the squash removes. The
IDs it leaves out are named on stderr.
"""

from __future__ import annotations

import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path

from check_commit_refs import ID, WATCHED, known_ids, refs_from_message, removed_ids

KIND_PREFIXES = ("DESIGN_", "ARCH_", "REQ_", "STORY_", "VISION_", "OQ_")
KEY = "Refs: "


def _kind(ref: str) -> int:
    for index, prefix in enumerate(KIND_PREFIXES):
        if ref.startswith(prefix):
            return index
    return len(KIND_PREFIXES)


def collect_refs(messages: list[str]) -> list[str]:
    """Return the unique Refs IDs, ordered by kind, then by first appearance."""
    seen = dict.fromkeys(ref for message in messages for ref in refs_from_message(message))
    return sorted(seen, key=_kind)


def accepted(refs: list[str], known: set[str], removed: set[str]) -> tuple[list[str], list[str]]:
    """Split the IDs into those the commit-msg check accepts and the rest, order kept."""
    kept = [r for r in refs if ID.match(r) and (r in known or r in removed)]
    return kept, [r for r in refs if r not in kept]


def format_refs(ids: list[str], width: int = 72) -> list[str]:
    """Wrap IDs into lines that each start with ``Refs: ``."""
    lines: list[str] = []
    current = ""
    for ref in ids:
        candidate = f"{current}, {ref}" if current else f"{KEY}{ref}"
        if current and len(candidate) > width:
            lines.append(current)
            current = f"{KEY}{ref}"
        else:
            current = candidate
    if current:
        lines.append(current)
    return lines


def _git(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", *args], check=False, capture_output=True, text=True)


def main(argv: Sequence[str]) -> int:
    """Print the wrapped, accepted Refs of ``<base>..<branch>``."""
    if len(argv) != 2:
        print("usage: squash_refs.py <base> <branch>", file=sys.stderr)
        return 2
    base, branch = argv
    head, tip = _git("rev-parse", "HEAD"), _git("rev-parse", branch)
    top = _git("rev-parse", "--show-toplevel")
    log = _git("log", "--topo-order", "--reverse", "--format=%B%x00", f"{base}..{branch}")
    diff = _git("diff", "--no-renames", "-U0", f"{base}...{branch}", "--", *WATCHED)
    failed = next((r for r in (head, tip, top, log, diff) if r.returncode != 0), None)
    if failed is not None:
        print(failed.stderr, end="", file=sys.stderr)
        return 1
    if head.stdout != tip.stdout:
        print(f"squash_refs: run on {branch}", file=sys.stderr)
        return 1
    known = known_ids(Path(top.stdout.strip()) / "spec")
    kept, left = accepted(collect_refs(log.stdout.split("\0")), known, removed_ids(diff.stdout))
    for line in format_refs(kept):
        print(line)
    if left:
        print(
            "squash_refs: left out, the commit-msg check would refuse them: " + ", ".join(left),
            file=sys.stderr,
        )
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
