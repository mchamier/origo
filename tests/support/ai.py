"""Helpers for the AI-tooling meta-tests."""

import re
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


DATED = re.compile(r"\d{4}-\d{2}-\d{2}")


def oversized_plan_docs(plans_dir: Path, cutoff: str = "2026-11-13") -> list[str]:
    """Return the POSIX paths under ``plans_dir`` of new plan documents over their size cap.

    A file is new when its own name, or its parent directory's name, starts with a date
    at or after ``cutoff``. A design may have 15 360 bytes, any other file 10 240.
    """
    over = []
    for path in plans_dir.rglob("*.md"):
        rel = path.relative_to(plans_dir)
        match = DATED.match(rel.parts[0])
        if not match or match.group() < cutoff:
            continue
        cap = 15_360 if path.name.endswith("-design.md") else 10_240
        if path.stat().st_size > cap:
            over.append(rel.as_posix())
    return sorted(over)


def plan_docs_missing_model(plans_dir: Path, cutoff: str = "2026-12-08") -> list[str]:
    """Return the POSIX paths under ``plans_dir`` of new plan docs naming no model or effort.

    Dating is as in ``oversized_plan_docs``. Every checklist line of a ``*-plan.md`` index
    must contain ``model:`` and ``effort:``. Every brief (a ``.md`` file in a dated
    subdirectory) needs a line starting with ``Model:`` and one starting with ``Effort:``
    in its first 10 lines; one line that starts with ``Model:`` and also contains
    ``Effort:`` satisfies both.
    """
    bad = []
    for path in plans_dir.rglob("*.md"):
        rel = path.relative_to(plans_dir)
        match = DATED.match(rel.parts[0])
        if not match or match.group() < cutoff:
            continue
        lines = path.read_text(encoding="utf-8").splitlines()
        if len(rel.parts) > 1:
            head = lines[:10]
            ok = any(x.startswith("Model:") for x in head) and any(
                x.startswith("Effort:") or (x.startswith("Model:") and "Effort:" in x) for x in head
            )
        elif path.name.endswith("-plan.md"):
            tasks = [x for x in lines if x.startswith(("- [ ] ", "- [x] "))]
            ok = all("model:" in x and "effort:" in x for x in tasks)
        else:
            continue
        if not ok:
            bad.append(rel.as_posix())
    return sorted(bad)
