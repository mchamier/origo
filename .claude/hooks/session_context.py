"""SessionStart hook: print the active plans, proposals awaiting approval and open questions.

Stdlib only. Always exits 0, whatever the state of the repository.
"""

import contextlib
import os
import re
import sys
from pathlib import Path

DONE = re.compile(r"^\*\*Status:\*\* (?:done|superseded)\b", re.M)
PROPOSED = re.compile(r"^\s*(?:-\s+)?status:\s*proposed_by_ai\s*$", re.M)
OPEN = re.compile(r"^\s*(?:-\s+)?status:\s*open\s*$", re.M)


def read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return ""


def plan_lines(root: Path) -> list[str]:
    try:
        plans = sorted((root / "docs" / "plans").glob("*-plan.md"), reverse=True)
    except OSError:
        plans = []
    lines = []
    for plan in plans:
        text = read(plan)
        if DONE.search(text):
            continue
        nxt = next((ln for ln in text.splitlines() if ln.startswith("- [ ]")), None)
        step = nxt[len("- [ ]") :].strip() if nxt else "no unchecked step"
        lines.append(f"Active plan: {plan.name} — next: {step}")
    return lines or ["Active plan: none in docs/plans"]


def spec_line(root: Path) -> str:
    spec = root / "spec"
    if not spec.is_dir():
        return "Spec: not created yet"
    design = root / "docs" / "design"
    files = [*spec.rglob("*.yaml"), *spec.rglob("*.yml"), spec / "vision.md"]
    files += [design / "architecture.yaml", *sorted(design.glob("ARCH_*.yaml"))]
    texts = [read(f) for f in files]
    proposed = sum(len(PROPOSED.findall(t)) for t in texts)
    opened = sum(len(OPEN.findall(t)) for t in texts)
    return f"Spec: {proposed} objects awaiting approval (/origo-approve), {opened} open questions"


def main() -> None:
    root = Path(os.environ.get("CLAUDE_PROJECT_DIR") or Path.cwd())
    print("origo context")
    for line in plan_lines(root):
        print(line)
    print(spec_line(root))


if __name__ == "__main__":
    with contextlib.suppress(Exception):  # a context hook must never break a session
        main()
    sys.exit(0)
