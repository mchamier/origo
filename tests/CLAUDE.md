# tests/ rules

pytest tests. `tests/` and `tools/` are on `pythonpath`, so tests import helpers as `from support.specs import REPO`.

## TDD

Write the failing test first, see it fail for the expected reason, then write the minimal code. Follow superpowers:test-driven-development.

## Markers

A test that proves a requirement carries `@pytest.mark.verifies("REQ_…")`. `--strict-markers` is on, so the marker is registered in `pyproject.toml`. Meta-tests (for example `test_ai_tooling.py`) are never marked.

## Helpers

- `support.specs.REPO`: the repository root as a `Path`.
- `support.ai.frontmatter(path)`: the flat key/value pairs of a skill or agent file's frontmatter.
- `support.ai.oversized_plan_docs(plans_dir)`: the new plan documents (dated from 2026-11-13) over their size cap.
- `support.ai.plan_docs_missing_model(plans_dir)`: the new plan documents (dated from 2026-12-08) whose task lines or briefs name no model and effort.

- `support.specs.load(path)`: a YAML file as plain dicts and lists.
- `support.specs.object_files()`: the object files of the spec, `spec/*.yaml` except `project.yaml`, plus `spec/stories/*.yaml`.
- `support.specs.own_spec_items()`: every YAML object of origo's own spec as a raw dict.
- `support.specs.own_spec_ids()`: the IDs that `load_spec` reads from `spec/`, sections included.

- `make_spec` (fixture in `tests/conftest.py`): `make_spec(files, project=DEFAULT_PROJECT)` writes the files, keyed by path relative to `spec/` (`../docs/design/ARCH_A_EXAMPLE.yaml` writes into the design directory of the project), plus a `project.yaml` (none when `project` is None) under a fresh `tmp_path/project/spec` and returns that directory. Each call replaces the previous one, so a test may build several specs.
- `support.specs.DEFAULT_PROJECT`: the text of a valid `project.yaml`.
- `support.specs.arch(aid, satisfies, **changes)` and `design(did, part_of, **changes)`: one `arch` or `design` item as YAML text, built like `req`: title T, status approved, the link written as given (`"[REQ_A_EXAMPLE]"`, `"ARCH_A_EXAMPLE"`).
- the constants in `support.specs` for the design directory: the `make_spec` key of `docs/design/architecture.yaml`, and `DESIGNED`, which is `MINIMAL` plus one component (satisfying the req of `MINIMAL`) and one unit of it in its design file. `tests/test_query.py` keeps its own `DESIGNED` (two satisfied requirements, built on its query fixture).
- `support.specs.section(sid, kind="outcome")`: one `vision.md` section of seven lines, the heading, a blank line and a block ending in `-->`, with an empty body. Tests concatenate sections to build a `vision.md`.
- `support.specs.MINIMAL`: a small valid spec as a `make_spec` files dict: `vision.md` with one outcome section, `roles.yaml` with one role, and the story file of the first story, holding that story and one req under it. They load in that order.
  - Ruling: `MINIMAL` links nothing to its role, so the story has no actor. A test may replace `roles.yaml` without causing a link error.
  - Ruling: a test that starts from `MINIMAL` only adds to it, with new files or with objects and sections appended to its files. It never replaces `vision.md` or the story file, so the story keeps its `vision` target and the req keeps its parent. Every story it adds cites the outcome section of `MINIMAL`.

Spec links: OQ_TEST_LINKING
