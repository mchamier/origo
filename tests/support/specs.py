"""Paths and raw-YAML readers for origo's own spec, shared by the tests."""

from pathlib import Path
from typing import Any

from ruamel.yaml import YAML

from origo.store import load_spec

REPO = Path(__file__).resolve().parents[2]


def load(path: Path) -> Any:
    """Read a YAML file into plain dicts and lists."""
    return YAML(typ="safe").load(path.read_text(encoding="utf-8"))


def object_files() -> list[Path]:
    """Object files of the spec: spec/*.yaml except project.yaml, plus spec/stories/*.yaml."""
    top = sorted(p for p in (REPO / "spec").glob("*.yaml") if p.name != "project.yaml")
    return top + sorted((REPO / "spec/stories").glob("*.yaml"))


def own_spec_items() -> list[dict[str, Any]]:
    """Every object of origo's own spec, as raw dicts."""
    return [item for path in object_files() for item in load(path) or []]


def own_spec_ids() -> set[str]:
    """The IDs that load_spec reads from origo's own spec, sections included."""
    spec, _ = load_spec(REPO / "spec")
    return {oid for oid, _, _ in spec.occurrences()}


DEFAULT_PROJECT = "name: demo\nschema_version: 0\nlanguage: en\n"


def section(sid: str, kind: str = "outcome") -> str:
    """One vision.md section of seven lines: heading, blank, a block, and an empty body."""
    return f"## {sid}\n\n<!-- origo\nid: {sid}\nkind: {kind}\nstatus: proposed_by_ai\n-->\n"


MINIMAL = {
    "vision.md": section("VISION_X"),
    "roles.yaml": "- id: ROLE_USER\n  type: role\n  title: User\n  status: approved\n",
    "stories/STORY_A.yaml": (
        "- id: STORY_A\n  type: story\n  title: A\n  vision: [VISION_X]\n  status: approved\n"
        "- id: REQ_A\n  type: req\n  title: A\n  parent: STORY_A\n  status: proposed_by_ai\n"
    ),
}


def _item(fields: dict[str, Any]) -> str:
    return "".join(
        ("- " if i == 0 else "  ") + f"{k}: {v}\n"
        for i, (k, v) in enumerate(fields.items())
        if v is not None
    )


def story(sid: str, **changes: Any) -> str:
    """Story B: the item with title T and vision VISION_X, changed as named (None drops a key)."""
    base = {"id": sid, "type": "story", "title": "T", "vision": "[VISION_X]", "status": "approved"}
    return _item(base | changes)


def req(sid: str, parent: str, **changes: Any) -> str:
    base = {"id": sid, "type": "req", "title": "T", "parent": parent, "status": "approved"}
    return _item(base | changes)
