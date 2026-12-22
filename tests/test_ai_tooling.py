import json
import os
import re
import subprocess
import sys

import pytest
from support.ai import frontmatter, oversized_plan_docs, plan_docs_missing_model
from support.specs import REPO, own_spec_ids

SKILLS = sorted((REPO / ".claude/skills").glob("*/SKILL.md"))
AGENTS = sorted((REPO / ".claude/agents").glob("*.md"))


def test_skill_frontmatter():
    names = {p.parent.name for p in SKILLS}
    assert names >= {
        "origo-spec",
        "origo-decide",
        "origo-architect",
        "origo-design",
        "origo-name",
        "origo-approve",
        "origo-review",
        "origo-implement",
        "origo-trace",
        "origo-commit",
        "origo-merge",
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
        assert path.exists(), path
        assert frontmatter(path).get("disable-model-invocation") == "true", path


def test_every_skill_and_agent_has_spec_links():
    for p in SKILLS + AGENTS:
        lines = re.findall(r"^Spec links:.*$", p.read_text(encoding="utf-8"), re.M)
        assert len(lines) == 1 and re.match(r"Spec links: \S", lines[0]), p


def test_claude_md_indexes_skills_and_agents():
    text = (REPO / "CLAUDE.md").read_text(encoding="utf-8")
    listed = set(re.findall(r"^\| `([a-z0-9-]+)` \|", text, re.M))
    assert listed == {p.parent.name for p in SKILLS} | {p.stem for p in AGENTS}


def test_hooks_in_claude_md_exist():
    text = (REPO / "CLAUDE.md").read_text(encoding="utf-8")
    hooks = text.split("\n## Hooks\n", 1)[1].split("\n## ", 1)[0]
    paths = re.findall(r"^\| `([^`]+)` \|", hooks, re.M)
    assert paths
    for path in paths:
        assert (REPO / path).is_file(), path


def test_hook_scripts_in_settings_exist():
    settings = json.loads((REPO / ".claude/settings.json").read_text(encoding="utf-8"))
    for path in re.findall(r'\$CLAUDE_PROJECT_DIR/([^"\\]+)', json.dumps(settings)):
        assert (REPO / path).is_file(), path


@pytest.mark.parametrize(
    "layout, expected",
    [
        ({}, ["Active plan: none in docs/plans", "Spec: not created yet"]),
        (
            {
                "origo/docs/plans/2026-01-01-x-plan.md": "- [x] a\n- [ ] Task 2: b\n",
                "origo/spec/questions.yaml": "- status: open\n",
                "origo/spec/roles.yaml": "- status: proposed_by_ai\n- status: proposed_by_ai\n",
            },
            [
                "Active plan: 2026-01-01-x-plan.md — next: Task 2: b",
                "Spec: 2 objects awaiting approval (/origo-approve), 1 open questions",
            ],
        ),
        (
            {
                "origo/docs/plans/2026-02-01-y-plan.md": "**Status:** done\n- [ ] z\n",
                "origo/docs/plans/2026-01-01-x-plan.md": "- [ ] Set `**Status:** done`\n",
            },
            [
                "Active plan: 2026-01-01-x-plan.md — next: Set `**Status:** done`",
                "Spec: not created yet",
            ],
        ),
        (
            {
                "origo/docs/plans/2026-03-01-z-plan.md": "**Status:** superseded\n- [ ] old\n",
                "origo/docs/plans/2026-01-01-x-plan.md": "- [ ] next\n",
            },
            ["Active plan: 2026-01-01-x-plan.md — next: next", "Spec: not created yet"],
        ),
        (
            {"origo/docs/plans/2026-04-01-w-plan.md": "- [x] a\n- [x] b\n"},
            [
                "Active plan: 2026-04-01-w-plan.md — next: no unchecked step",
                "Spec: not created yet",
            ],
        ),
        (
            {
                "origo/docs/plans/2026-02-01-y-plan.md": "- [ ] y1\n",
                "origo/docs/plans/2026-01-01-x-plan.md": "- [x] a\n",
            },
            [
                "Active plan: 2026-02-01-y-plan.md — next: y1",
                "Active plan: 2026-01-01-x-plan.md — next: no unchecked step",
                "Spec: not created yet",
            ],
        ),
        (
            {
                "origo/docs/plans/2026-01-01-x-plan.md": "- [ ] t1\n",
                "origo/docs/plans/2026-01-01-x/task-1.md": "- [ ] step\n",
            },
            ["Active plan: 2026-01-01-x-plan.md — next: t1", "Spec: not created yet"],
        ),
        (
            {
                "origo/spec/vision.md": "## V\n\n<!-- origo\nid: VISION_X\nkind: outcome\n"
                "status: proposed_by_ai\n-->\nText.\n",
                "origo/spec/CLAUDE.md": "```yaml\nstatus: proposed_by_ai\n```\n",
                "origo/spec/stories/STORY_A.yaml": "- status: proposed_by_ai\n",
            },
            [
                "Active plan: none in docs/plans",
                "Spec: 2 objects awaiting approval (/origo-approve), 0 open questions",
            ],
        ),
        (
            {
                "origo/spec/roles.yaml": "- status: proposed_by_ai\n",
                "origo/docs/design/architecture.yaml": "- status: proposed_by_ai\n"
                "- status: approved\n",
                "origo/docs/design/ARCH_A.yaml": "- status: proposed_by_ai\n",
            },
            [
                "Active plan: none in docs/plans",
                "Spec: 3 objects awaiting approval (/origo-approve), 0 open questions",
            ],
        ),
        (
            {
                "origo/spec/roles.yaml": "- status: approved\n",
                "origo/docs/design/ARCH_A.yaml": "- status: proposed_by_ai\n",
                "origo/docs/design/notes.yaml": "- status: proposed_by_ai\n",
                "origo/docs/design/old/ARCH_B.yaml": "- status: proposed_by_ai\n",
            },
            [
                "Active plan: none in docs/plans",
                "Spec: 1 objects awaiting approval (/origo-approve), 0 open questions",
            ],
        ),
        (
            {"origo/docs/design/architecture.yaml": "- status: proposed_by_ai\n"},
            ["Active plan: none in docs/plans", "Spec: not created yet"],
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


def test_new_plans_stay_small():
    assert oversized_plan_docs(REPO / "docs/plans") == []


def test_plan_size_cap_exempts_older_plans(tmp_path):
    sizes = {
        "2026-11-02-old-plan.md": 20_000,
        "2026-11-14-new-plan.md": 10_241,
        "2026-11-14-new/task-1.md": 10_241,
        "2026-11-14-new/task-2.md": 10_240,
        "2026-11-14-new-design.md": 15_000,
    }
    for rel, size in sizes.items():
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / rel).write_text("x" * size, encoding="utf-8")
    assert oversized_plan_docs(tmp_path) == [
        "2026-11-14-new-plan.md",
        "2026-11-14-new/task-1.md",
    ]


# FEAT, GOAL, NONGOAL stay, so a stale mention of a removed ID fails the existence test.
ID_TOKEN = (
    r"\b(?:VISION|GOAL|NONGOAL|ROLE|FEAT|STORY|SCREEN|REQ|TEST|OQ|ARCH|DESIGN)_[A-Z0-9_]*[A-Z0-9]\b"
)


def test_ids_in_ai_files_exist_in_spec():
    files = [
        REPO / "CLAUDE.md",
        *REPO.glob("*/CLAUDE.md"),
        *REPO.glob("src/origo/CLAUDE.md"),
        *SKILLS,
        *AGENTS,
    ]
    mentioned = {i for f in files for i in re.findall(ID_TOKEN, f.read_text(encoding="utf-8"))}
    assert mentioned
    assert {i for i in mentioned if not i.endswith("_EXAMPLE")} <= own_spec_ids()


def test_id_token_pattern_extracts_whole_ids():
    text = "See VISION_OUT_X, STORY_A and FEAT_C, not REQ_… or STORY_<ID>."
    assert re.findall(ID_TOKEN, text) == ["VISION_OUT_X", "STORY_A", "FEAT_C"]


def test_new_plans_name_model_and_effort():
    assert plan_docs_missing_model(REPO / "docs/plans") == []


def test_model_lines_rule(tmp_path):
    files = {
        "2026-12-01-old-plan.md": "- [ ] Task 1: a\n",
        "2026-12-09-new-plan.md": (
            "- [ ] Task 1: a — model: Sonnet, effort: high\n- [x] Task 2: b\n"
        ),
        "2026-12-09-new/task-1.md": "# T\n\nModel: Opus. Effort: xhigh.\n",
        "2026-12-09-new/task-2.md": "# T\n\nModel: Sonnet.\n",
    }
    for rel, text in files.items():
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / rel).write_text(text, encoding="utf-8")
    assert plan_docs_missing_model(tmp_path) == [
        "2026-12-09-new-plan.md",
        "2026-12-09-new/task-2.md",
    ]


def test_plan_checks_pass_without_plans_dir(tmp_path):
    assert oversized_plan_docs(tmp_path / "none") == []
    assert plan_docs_missing_model(tmp_path / "none") == []


def test_plans_are_not_tracked():
    out = subprocess.run(
        ["git", "ls-files", "docs/plans"], cwd=REPO, capture_output=True, text=True
    )
    assert out.returncode == 0 and out.stdout == ""


NAMING_STEPS = (
    ".claude/skills/origo-spec/SKILL.md",
    ".claude/skills/origo-decide/SKILL.md",
    ".claude/skills/origo-architect/SKILL.md",
    ".claude/skills/origo-design/SKILL.md",
    ".claude/skills/origo-interview/SKILL.md",
    ".claude/skills/origo-implement/SKILL.md",
    ".claude/skills/origo-review/SKILL.md",
    ".claude/agents/spec-reviewer.md",
    "spec/CLAUDE.md",
)


def test_naming_steps_point_to_origo_name():
    def read(path):
        return (REPO / path).read_text(encoding="utf-8")

    missing = [p for p in NAMING_STEPS if "origo-name" not in read(p)]
    assert missing == []
    rules = read("CLAUDE.md").split("\n## Ground rules\n", 1)[1].split("\n## ", 1)[0]
    assert "origo-name" in rules and "one decision per question" in rules
    assert "one decision per question" in read(".claude/skills/origo-decide/SKILL.md")
    assert "one question per decision" in read(".claude/skills/origo-review/SKILL.md")
    reviewer = read(".claude/agents/spec-reviewer.md")
    assert "**wording**" in reviewer and "|duplication|wording" in reviewer
