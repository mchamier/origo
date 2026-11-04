# tests/ rules

pytest tests. `tests/` and `tools/` are on `pythonpath`, so tests import helpers as `from support.specs import REPO`.

## TDD

Write the failing test first, see it fail for the expected reason, then write the minimal code. Follow superpowers:test-driven-development.

## Markers

A test that proves a requirement carries `@pytest.mark.verifies("REQ_…")`. `--strict-markers` is on, so the marker is registered in `pyproject.toml`. Meta-tests (for example `test_ai_tooling.py`) are never marked.

## Helpers

- `support.specs.REPO`: the repository root as a `Path`.
- `support.ai.frontmatter(path)`: the flat key/value pairs of a skill or agent file's frontmatter.

Spec helpers and fixtures arrive with the spec tests; this file is extended in the same commit that adds them.

Spec links: OQ_TEST_LINKING
