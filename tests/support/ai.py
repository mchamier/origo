"""Helpers for the AI-tooling meta-tests."""

from pathlib import Path


def frontmatter(path: Path) -> dict[str, str]:
    """Return the flat ``key: value`` pairs of a file's leading ``---`` block."""
    lines = path.read_text(encoding="utf-8").splitlines()
    if not lines or lines[0].strip() != "---":
        return {}
    result: dict[str, str] = {}
    for line in lines[1:]:
        if line.strip() == "---":
            break
        key, sep, value = line.partition(":")
        if sep:
            result[key.strip()] = value.strip()
    return result
