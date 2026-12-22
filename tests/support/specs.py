"""Paths and raw-YAML readers for origo's own spec, shared by the tests."""

import os
import subprocess
from collections.abc import Callable
from pathlib import Path
from typing import Any

from ruamel.yaml import YAML

from origo.model import VERIFIES
from origo.store import is_design_file_name, load_spec

REPO = Path(__file__).resolve().parents[2]


def load(path: Path) -> Any:
    """Read a YAML file into plain dicts and lists."""
    return YAML(typ="safe").load(path.read_text(encoding="utf-8"))


def object_files(root: Path = REPO) -> list[Path]:
    """Object files under root: the spec's, then docs/design/architecture.yaml and design files."""
    top = sorted(p for p in (root / "spec").glob("*.yaml") if p.name != "project.yaml")
    files = top + sorted((root / "spec/stories").glob("*.yaml"))
    design = root / "docs/design"
    if (design / "architecture.yaml").is_file():
        files.append(design / "architecture.yaml")
    return files + sorted(p for p in design.glob("*.yaml") if is_design_file_name(p.name))


def own_spec_items(root: Path = REPO) -> list[dict[str, Any]]:
    """Every object of origo's own spec and design, as raw dicts."""
    return [item for path in object_files(root) for item in load(path) or []]


def own_spec_ids() -> set[str]:
    """The IDs that load_spec reads from origo's own spec, sections included."""
    spec, _ = load_spec(REPO / "spec")
    return {oid for oid, _, _ in spec.occurrences()}


def own_verified_ids() -> set[str]:
    """The IDs that origo's own `verifies` markers name, read by the scanner."""
    spec, _ = load_spec(REPO / "spec")
    return {m.target for m in spec.markers if m.verb == VERIFIES}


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


def arch(aid: str, satisfies: str, **changes: Any) -> str:
    base = {"id": aid, "type": "arch", "title": "T", "satisfies": satisfies, "status": "approved"}
    return _item(base | changes)


def design(did: str, part_of: str, **changes: Any) -> str:
    base = {"id": did, "type": "design", "title": "T", "part_of": part_of, "status": "approved"}
    return _item(base | changes)


ARCH_FILE = "../docs/design/architecture.yaml"
DESIGNED = {
    **MINIMAL,
    ARCH_FILE: arch("ARCH_A", "[REQ_A]"),
    "../docs/design/ARCH_A.yaml": design("DESIGN_A", "ARCH_A"),
}


def marker(verb: str, *ids: str) -> str:
    """The text of a code marker, built so that this source holds none the scan could read."""
    return f"origo{':'} {verb} {', '.join(ids)}"


def git(root: Path, *args: str, check: bool = True) -> str:
    """Stdout of git in root, with a fixed identity and none of the GIT_ variables a hook sets."""
    env = {name: value for name, value in os.environ.items() if not name.startswith("GIT_")}
    env |= {
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_CONFIG_NOSYSTEM": "1",
    }  # not the developer's config
    command = ["git", "-c", "user.name=t", "-c", "user.email=t@t", *args]
    done = subprocess.run(command, cwd=root, env=env, check=check, capture_output=True, text=True)
    return done.stdout


def git_init(root: Path) -> None:
    """Create root if needed and make it a repository on the branch main."""
    root.mkdir(parents=True, exist_ok=True)
    git(root, "init", "-q", "-b", "main")


def _lines(size: int, at: dict[int, str]) -> str:
    """A file of `size` lines that holds the given text at the given line numbers, else blank."""
    return "".join(f"{at.get(number, '')}\n" for number in range(1, size + 1))


def write_marked(make_spec: Callable[..., Path], more: bool = True) -> Path:
    """DESIGNED in a repository with src/a.py implementing DESIGN_A (line 3) and tests/test_a.py
    verifying REQ_A (line 5); with `more`, also DESIGN_A at line 9 of it and tests/test_b.py
    verifying ARCH_A (line 2). Returns the spec directory."""
    spec_dir = make_spec(DESIGNED)
    root = spec_dir.parent
    git_init(root)
    test_a = {1: "import pytest", 5: '@pytest.mark.verifies("REQ_A")', 6: "def test_a(): pass"}
    if more:
        test_a[9] = "# " + marker("verifies", "DESIGN_A")
    files = {
        "src/a.py": _lines(3, {3: "# " + marker("implements", "DESIGN_A")}),
        "tests/test_a.py": _lines(9 if more else 6, test_a),
    }
    if more:
        test_b = {1: "import pytest", 2: '@pytest.mark.verifies("ARCH_A")', 3: "def test_b(): pass"}
        files["tests/test_b.py"] = _lines(3, test_b)
    for name, text in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text, encoding="utf-8")
    return spec_dir
