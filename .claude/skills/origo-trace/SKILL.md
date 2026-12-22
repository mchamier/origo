---
name: origo-trace
description: Use when asked about the state, coverage or history of a spec ID or story, or before changing an approved requirement.
---
# Trace a spec ID

## Goal

Show where one spec ID of any type stands: its parents, children, components, design units, code, tests, commits and questions.

## Completion

- The trace for each requested ID was printed in the shape below.

## Stop / Ask

- Stop when the ID does not exist; say so. Before suggesting close matches, run `git log --grep "Refs:.*<ID>"` and `grep -rn "<ID>" spec` (it finds "Formerly <ID>." notes and decision records), and print the commits and the successor object.

## Inspect

- `uv run origo tree <ID>` for the object, its `parent` chain and its children
- `uv run origo list --affects <ID>` for the `open_question` objects that `affects` it; `origo tree` shows them only for a type other than story, requirement, test or section
- `implemented_in` (the marked code of design units, `path:line`) and `verified_in` (the tests) in `uv run origo show <ID>`, and the `implemented_by` paths of M0 requirements
- for a requirement, the components that satisfy it and their units (`uv run origo tree <ID>`); for a component, its units
- `git log --grep "Refs:.*<ID>"`
- the ID's need on the site, `build/html/index.html#<ID>`, after `make docs`

## Workflow

Read-only. Find the object and its links with `uv run origo tree <ID>` and its fields with `uv run origo show <ID>`; find marked code in the `implemented_in` key and tests in the `verified_in` key of `uv run origo show <ID>` and findings with `uv run origo validate --format json`; commits come from `git log --grep "Refs:.*<ID>"`.

1. Locate the object and follow its links with `uv run origo tree <ID>`: it prints the vision sections, the story, the requirements, the tests and, for other types, the linked objects, one line each. `uv run origo show <ID>` prints the object's fields and `source`.
2. Read the vision section that the story's `vision` names with `uv run origo show <section ID>`, and the children and parents from the tree.
3. For a requirement, name the components that satisfy it and their units from the tree. For a component, name its units. Read `implemented_in` for the code of a unit, check each `implemented_by` path exists, and read `verified_in`.
4. List commits whose `Refs:` mention the ID.
5. List open questions whose `affects` names the ID with `uv run origo list --affects <ID>`.
6. Print:

```
REQ_EXAMPLE (req, approved) — spec/stories/STORY_EXAMPLE.yaml:12
  vision:    VISION_EXAMPLE (via STORY_EXAMPLE)
  parent:    STORY_EXAMPLE
  children:  —
  components: ARCH_EXAMPLE (approved)
  units:     DESIGN_EXAMPLE (approved) — src/x.py:3
  code:      src/origo/x.py ✓ (implemented_by)
  tests:     tests/test_x.py:12
  commits:   abc1234 feat(x): …
  questions: OQ_EXAMPLE (open)
```

## Do not

- Edit any file.
- Guess a link that the spec does not state.

Spec links: STORY_SEE_CODE_AND_TESTS, STORY_BROWSE_SPEC, STORY_MARK_CODE
