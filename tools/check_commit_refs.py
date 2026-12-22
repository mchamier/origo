"""Check the Refs trailer of a commit message (stdlib plus origo's own loader).

Usage: check_commit_refs.py <message-file>

Run by .githooks/commit-msg. A commit that stages spec/, docs/design/, src/ or tests/ needs
``Refs:`` lines that name IDs of the spec or IDs the commit removes.
"""

from __future__ import annotations

import re
import subprocess
import sys
from collections.abc import Iterable, Sequence
from pathlib import Path

from origo.model import ID_PATTERN

REPO = Path(__file__).resolve().parents[1]
ID = re.compile(ID_PATTERN)
REMOVED = re.compile(r"^-\s*(?:-\s+)?id:\s*(\S+)")
GUARDED = ("spec/", "docs/design/", "src/", "tests/")
WATCHED = ("spec/", "docs/design/")  # where a removed ID can come from


def refs_from_message(message: str) -> list[str]:
    """The IDs of every line that starts with ``Refs:``, in order."""
    found: list[str] = []
    for line in message.splitlines():
        if line.startswith("Refs:"):
            found.extend(item.strip() for item in line[len("Refs:") :].split(",") if item.strip())
    return found


def removed_ids(diff: str) -> set[str]:
    """The IDs of the removed ``id:`` lines of a diff."""
    return {m.group(1) for line in diff.splitlines() if (m := REMOVED.match(line))}


def needs_refs(staged: Iterable[str]) -> bool:
    """True when a staged path lies in spec/, docs/design/, src/ or tests/."""
    return any(path.startswith(GUARDED) for path in staged)


def _continued(message: str) -> bool:
    lines = message.splitlines()
    return any(
        lines[i].startswith("Refs:") and lines[i + 1][:1].isspace() for i in range(len(lines) - 1)
    )


def check_refs(message: str, staged: list[str], known: set[str], removed: set[str]) -> list[str]:
    """Error lines for a message; empty when it is fine."""
    if not needs_refs(staged):
        return []
    refs = refs_from_message(message)
    if not refs:
        return ["missing Refs: trailer"]
    errors = ["continued Refs: line; repeat the Refs: key"] if _continued(message) else []
    problems = (_ref_problem(ref, known, removed) for ref in refs)
    return errors + [p for p in problems if p is not None]


def _ref_problem(ref: str, known: set[str], removed: set[str]) -> str | None:
    if not ID.match(ref):
        return f"malformed ID in Refs: {ref}"
    if ref not in known and ref not in removed:
        return f"unknown ID in Refs: {ref}"
    return None


def known_ids(spec_dir: Path) -> set[str]:
    """Every ID the spec in ``spec_dir`` defines, sections included."""
    from origo.store import load_spec

    spec, _ = load_spec(spec_dir)
    return {oid for oid, _, _ in spec.occurrences()}


def _git(*args: str) -> str:
    done = subprocess.run(["git", *args], cwd=REPO, capture_output=True, text=True, check=True)
    return done.stdout


def staged_paths() -> list[str]:
    """The staged paths, a rename counted as a removal and an addition."""
    return _git("diff", "--cached", "--no-renames", "--name-only").splitlines()


def removed_in_index() -> set[str]:
    """The IDs the staged changes remove from spec/ and docs/design/."""
    return removed_ids(_git("diff", "--cached", "--no-renames", "-U0", "--", *WATCHED))


def main(argv: Sequence[str]) -> int:
    """Check the message file git passes to the commit-msg hook."""
    if len(argv) != 1:
        print("usage: check_commit_refs.py <message-file>", file=sys.stderr)
        return 2
    staged = staged_paths()
    if not needs_refs(staged):
        return 0
    known = known_ids(REPO / "spec")
    removed = removed_in_index()
    message = Path(argv[0]).read_text(encoding="utf-8")
    errors = check_refs(message, staged, known, removed)
    for error in errors:
        print(f"commit-msg: {error}", file=sys.stderr)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
