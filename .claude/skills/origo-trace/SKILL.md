---
name: origo-trace
description: Use when asked about the state, coverage or history of a spec ID or feature, or before changing an approved requirement.
---
# Trace a spec ID

## Goal

Show where one spec ID stands: its parents, children, code, tests, commits and questions.

## Completion

- The trace for each requested ID was printed in the shape below.

## Stop / Ask

- Stop when the ID does not exist; say so and suggest close matches.

## Inspect

- `spec/` for the object, its `parent` chain, its children and `open_question` objects that `affects` it
- `implemented_by` paths and the tests that carry `verifies` markers for the ID
- `git log --grep "Refs:.*<ID>"`

## Workflow

Read-only. This v0 version uses `grep` and `git log --grep "Refs:.*<ID>"`. Once `tools/markers.py` exists, find tests with `uv run python tools/markers.py <ID>` and findings with `uv run origo validate --format json`.

1. Locate the object with `grep -rn "id: <ID>" spec`.
2. Follow `parent` upwards and collect children with `grep -rn "parent: <ID>" spec`.
3. Check each `implemented_by` path exists, and find tests by their `verifies` marker.
4. List commits whose `Refs:` mention the ID.
5. List open questions whose `affects` names the ID.
6. Print:

```
REQ_EXAMPLE (req, approved) — spec/features/FEAT_EXAMPLE.yaml:12
  parent:    FEAT_EXAMPLE ← VISION_ORIGO
  children:  —
  code:      src/origo/x.py ✓
  tests:     tests/test_x.py::test_a
  commits:   abc1234 feat(x): …
  questions: OQ_EXAMPLE (open)
```

## Do not

- Edit any file.
- Guess a link that the spec does not state.

Spec links: STORY_SEE_CODE_AND_TESTS, STORY_BROWSE_SPEC
