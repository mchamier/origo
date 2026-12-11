"""List the tests that carry a ``verifies`` marker for a spec ID (stdlib only).

Usage: markers.py <ID>...

Prints ``<ID>: <path>::<test>`` for each test of the repository that names the ID in
``@pytest.mark.verifies(...)``, and ``<ID>: no test`` when none does.
"""

from __future__ import annotations

import ast
import sys
from collections.abc import Iterator, Sequence
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]


def _verifies_args(decorator: ast.expr) -> list[str]:
    if not isinstance(decorator, ast.Call) or getattr(decorator.func, "attr", "") != "verifies":
        return []
    return [
        arg.value
        for arg in decorator.args
        if isinstance(arg, ast.Constant) and isinstance(arg.value, str)
    ]


def _marked_ids(node: ast.FunctionDef | ast.AsyncFunctionDef) -> Iterator[str]:
    for decorator in node.decorator_list:
        yield from _verifies_args(decorator)


def _tests(body: Sequence[ast.stmt], prefix: str) -> Iterator[tuple[str, list[str]]]:
    for node in body:
        if isinstance(node, ast.ClassDef):
            yield from _tests(node.body, f"{prefix}{node.name}::")
            continue
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
            yield f"{prefix}{node.name}", list(_marked_ids(node))


def _parse(path: Path) -> ast.Module | None:
    try:
        return ast.parse(path.read_text(encoding="utf-8"))
    except (SyntaxError, UnicodeDecodeError):
        return None


def _verified_pairs(tests_dir: Path, root: Path) -> Iterator[tuple[str, str]]:
    """Each (ID, ``<path>::<test>``) pair of the test files under tests_dir."""
    for path in sorted(tests_dir.rglob("test_*.py")):
        tree = _parse(path)
        where = path.relative_to(root).as_posix()
        for name, ids in _tests(tree.body if tree else [], f"{where}::"):
            yield from ((oid, name) for oid in ids)


def collect_verified_ids(tests_dir: Path, root: Path) -> dict[str, list[str]]:
    """Map each spec ID to the sorted ``<path>::<test>`` entries that verify it."""
    found: dict[str, set[str]] = {}
    for oid, name in _verified_pairs(tests_dir, root):
        found.setdefault(oid, set()).add(name)
    return {oid: sorted(names) for oid, names in sorted(found.items())}


def main(argv: Sequence[str]) -> int:
    verified = collect_verified_ids(REPO / "tests", REPO)
    for oid in argv:
        for name in verified.get(oid) or ["no test"]:
            print(f"{oid}: {name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
