import json
import os
import re
import subprocess
import sys

import pytest
from support.ai import frontmatter
from support.specs import REPO

SKILLS = sorted((REPO / ".claude/skills").glob("*/SKILL.md"))
AGENTS = sorted((REPO / ".claude/agents").glob("*.md"))


def test_skill_frontmatter():
    names = {p.parent.name for p in SKILLS}
    assert names >= {
        "origo-spec",
        "origo-decide",
        "origo-approve",
        "origo-implement",
        "origo-trace",
    }
    for p in SKILLS:
        fm = frontmatter(p)
        assert fm["name"] == p.parent.name and fm["description"].startswith("Use when"), p


def test_agent_frontmatter():
    for p in AGENTS:
        fm = frontmatter(p)
        assert fm["name"] == p.stem and fm["description"] and fm["tools"], p
        assert fm["model"] in {"opus", "sonnet", "haiku", "inherit"}, p


def test_user_only_skills():
    for name in ("origo-approve", "origo-interview"):
        path = REPO / ".claude/skills" / name / "SKILL.md"
        if path.exists():
            assert frontmatter(path).get("disable-model-invocation") == "true"


def test_every_skill_and_agent_has_spec_links():
    for p in SKILLS + AGENTS:
        assert re.search(r"^Spec links: \S", p.read_text(encoding="utf-8"), re.M), p


def test_claude_md_indexes_skills_and_agents():
    text = (REPO / "CLAUDE.md").read_text(encoding="utf-8")
    listed = set(re.findall(r"^\| `([a-z0-9-]+)` \|", text, re.M))
    assert listed == {p.parent.name for p in SKILLS} | {p.stem for p in AGENTS}


def test_hook_scripts_in_settings_exist():
    settings = json.loads((REPO / ".claude/settings.json").read_text(encoding="utf-8"))
    for path in re.findall(r'\$CLAUDE_PROJECT_DIR/([^"\\]+)', json.dumps(settings)):
        assert (REPO / path).is_file(), path


@pytest.mark.parametrize(
    "layout, expected",
    [
        ({}, ["Active plan: none in ../plans/origo", "Spec: not created yet"]),
        (
            {
                "plans/origo/2026-01-01-x-plan.md": "- [x] a\n- [ ] Task 2: b\n",
                "origo/spec/questions.yaml": "- status: open\n",
                "origo/spec/roles.yaml": "- status: proposed_by_ai\n- status: proposed_by_ai\n",
            },
            [
                "Active plan: 2026-01-01-x-plan.md — next: Task 2: b",
                "Spec: 2 objects awaiting approval (/origo-approve), 1 open questions",
            ],
        ),
    ],
)
def test_session_context_hook(tmp_path, layout, expected):
    for rel, text in layout.items():
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / rel).write_text(text, encoding="utf-8")
    (tmp_path / "origo").mkdir(exist_ok=True)
    out = subprocess.run(
        [sys.executable, REPO / ".claude/hooks/session_context.py"],
        text=True,
        capture_output=True,
        env={**os.environ, "CLAUDE_PROJECT_DIR": str(tmp_path / "origo")},
    )
    assert out.returncode == 0 and out.stdout.splitlines()[1:] == expected
