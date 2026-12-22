---
name: origo-implement
description: Use when writing or changing origo's product code under src/origo/, a bug fix included, whether or not an approved design unit covers it, or when executing a plan task that does.
---
# Implement one approved design unit

## Goal

Turn one approved design unit into tested code that is marked back to it.

## Completion

- Every acceptance criterion and failure case of the unit, and those of its component's requirements that the task covers, has a passing test with `verifies` at its level.
- The code carries `origo: implements <unit>`.
- `uv run origo validate spec` gives no `marker-target`, `code-ahead-of-design` or `code-outside-component` finding on the new markers.
- `make check` output was pasted, and the commit's `Refs:` name the unit, its component and the requirements.

## Stop / Ask

- Stop when the design unit is not `approved`; offer `/origo-approve`.
- Stop when product code is to be written or changed that no approved unit covers: use `origo-design` for a unit, and `origo-architect` first when no component holds the code (OQ_CODE_THROUGH_DESIGN). A bug fix in `src/origo/` counts.
- Stop when the unit is ambiguous; use `origo-decide`.
- A change to tests alone (`tests/support/` included), `tools/`, hooks, skills, agents, the CLAUDE.md files (`src/origo/CLAUDE.md` included), build files, `spec/` or `docs/design/` never stops the work: the rule covers product code, the files git lists under `src/origo/` except `src/origo/CLAUDE.md` (OQ_CODE_THROUGH_DESIGN).

## Inspect

- `uv run origo show <DESIGN>`: the description, the failure cases, `implemented_in` and `verified_in`.
- `uv run origo context <story>`: the components, the components they use, the units, the code locations and the tests.
- `src/origo/CLAUDE.md` and `tests/CLAUDE.md`.

## Workflow

1. Run `origo-trace` on the unit.
2. Follow superpowers:test-driven-development. Write one failing test per acceptance criterion and per failure case, and see each one fail. Each test carries `verifies` at its level: a test of the unit's own functions verifies the unit, a test across components or through the CLI verifies the component, a test of a requirement's or a story's acceptance or failure case verifies that ID.
3. Write the minimal code per `src/origo/CLAUDE.md`, and name modules, functions, tests, fixtures, rule names, finding messages and commands per `origo-name`. Put a comment `origo: implements <unit>` at the code that implements the unit, at least once per file.
4. Code that a newly approved unit already describes gets its markers only, with no change of behaviour.
5. When code that an existing `implemented_by` path names moves or goes, update that path (REQ_RULE_IMPLEMENTED_BY_EXISTS).
6. Run `make check` (superpowers:verification-before-completion) and paste the output.
7. Commit per `origo-commit`, with `Refs:`.
8. Dispatch the `trace-auditor` agent with two or more units, or at a milestone close.

## Do not

- Implement a unit that is not `approved`.
- Add `implemented_by` to an object; new code gets none (OQ_RETIRE_IMPLEMENTED_BY).
- Add behaviour beyond the unit.
- Set `approved`; only Marcin does, via `/origo-approve`.
- Change a unit's meaning; that is `origo-design`, through `origo-spec`.

Spec links: OQ_CODE_THROUGH_DESIGN, OQ_RETIRE_IMPLEMENTED_BY, STORY_MARK_CODE, STORY_IMPLEMENT_STORY
