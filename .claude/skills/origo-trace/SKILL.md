---
name: origo-trace
description: Use when asked about the state, coverage or history of a spec ID or story, or before changing an approved requirement.
---
# Trace a spec ID

## Goal

Show where one spec ID stands: its parents, children, code, tests, commits and questions.

## Completion

- The trace for each requested ID was printed in the shape below.

## Stop / Ask

- Stop when the ID does not exist; say so. Before suggesting close matches, run `git log --grep "Refs:.*<ID>"` and `grep -rn "<ID>" spec` (it finds "Formerly <ID>." notes and decision records), and print the commits and the successor object.

## Inspect

- `uv run origo tree <ID>` for the object, its `parent` chain and its children
- `uv run origo list --affects <ID>` for the `open_question` objects that `affects` it; `origo tree` shows them only for a type other than story, requirement, test or section
- `implemented_by` paths and the tests that carry `verifies` markers for the ID
- `git log --grep "Refs:.*<ID>"`
- the ID's need on the site, `build/html/index.html#<ID>`, after `make docs`

## Workflow

Read-only. Find the object and its links with `uv run origo tree <ID>` and its fields with `uv run origo show <ID>`; find tests with `uv run python tools/markers.py <ID>` and findings with `uv run origo validate --format json`; commits come from `git log --grep "Refs:.*<ID>"`.

1. Locate the object and follow its links with `uv run origo tree <ID>`: it prints the vision sections, the story, the requirements, the tests and, for other types, the linked objects, one line each. `uv run origo show <ID>` prints the object's fields and `source`.
2. Read the vision section that the story's `vision` names with `uv run origo show <section ID>`, and the children and parents from the tree.
3. Check each `implemented_by` path exists, and find tests by their `verifies` marker.
4. List commits whose `Refs:` mention the ID.
5. List open questions whose `affects` names the ID with `uv run origo list --affects <ID>`.
6. Print:

```
REQ_EXAMPLE (req, approved) — spec/stories/STORY_EXAMPLE.yaml:12
  vision:    VISION_EXAMPLE (via STORY_EXAMPLE)
  parent:    STORY_EXAMPLE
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
