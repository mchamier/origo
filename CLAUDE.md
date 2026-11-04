# origo

## What

origo is an AI spec framework. A non-technical author describes an app in conversation; origo turns it into a typed, linked, validated YAML spec that compiles to Sphinx-Needs and feeds coding agents per feature, with traceability and drift detection. origo is developed with origo: its own requirements, decisions and open questions live in its spec format.

## Where

- `spec/`: origo's own spec, the source of truth for what origo must do.
- `origo_goal.md`: original vision (Polish), historical source cited by `source` fields.
- `src/origo/`: the Python package (uv project, src layout).
- `tests/`: pytest tests.
- `../plans/origo/`: plans, in the workspace outside git. Plans reference spec IDs and are never the source of truth.

## Commands

- `make check`: lint, type check and tests; must pass before every commit.
- `make fmt`: format and auto-fix lint findings.
- `make lint`, `make typecheck`, `make test`: the individual gates.

## Ground rules

1. `spec/` is the source of truth for what origo must do. `origo_goal.md` is the historical source that `source` fields cite. Plans live in the workspace at `../plans/origo/` (outside git), reference spec IDs, and are never the source of truth.
2. Spec before code. Use `origo-spec` and `origo-decide`. Objects written by Claude are `proposed_by_ai`. Only Marcin approves, via `/origo-approve`.
3. Tests that prove a requirement carry `@pytest.mark.verifies("REQ_…")`. A requirement gets `implemented_by` in the same commit as its code (`origo-implement`).
4. Decisions are `open_question` objects with `resolution`, `alternatives`, `rationale` and `affects`.
5. Commits follow Conventional Commits, in English, one Kind per commit. A commit that touches spec, src or tests ends with `Refs: <IDs>` (enforced by the commit-msg hook once it lands), followed by the co-author trailer.
6. `make check` passes before every commit, and green is claimed only together with the command output.
7. Write the failing test first. Keep functions to about 40 lines or less, at most 4 local helpers, and nesting depth of at most 2.
8. Use no proprietary third-party IP. Stay local-only until `OQ_IP_CONTRACTS` is resolved.
9. Everything in the repo is in English.
10. When a command, layout, convention, skill, agent or hook changes, update CLAUDE.md and the affected skills in the same commit. `tests/test_ai_tooling.py` guards the index.
