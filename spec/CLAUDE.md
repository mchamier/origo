# spec/ format cheat sheet

origo's own spec. YAML only; the model lives in `src/origo/` and is the authority. Use `origo-spec` to change anything here and `origo-decide` for questions.

## Placement

| File | Holds |
|---|---|
| `project.yaml` | Metadata mapping `{name, schema_version: 0, language}`, not objects |
| `vision.yaml` | `vision`; exactly one in the whole spec |
| `roles.yaml` | `role` |
| `screens.yaml` (optional) | `screen` |
| `questions.yaml` (optional) | `open_question` |
| `features/<feature id>.yaml` | Exactly one `feature` whose `id` equals the file stem. Also `story` and `req` objects whose `parent` chain reaches that feature, `test` objects with a `verifies` target in the same file, and `open_question` objects. |

- Object files are YAML lists of mappings.
- Other `.yaml` and `.yml` files produce a warning. Non-YAML files such as this one are ignored.
- Load order: `project`, `vision`, `roles`, `screens`, `questions`, then `features/*` sorted by name.

## IDs

Pattern: `^(VISION|ROLE|FEAT|STORY|SCREEN|REQ|TEST|OQ)_[A-Z0-9]+(_[A-Z0-9]+)*$`.

- The prefix is fixed per type: vision `VISION`, role `ROLE`, feature `FEAT`, story `STORY`, screen `SCREEN`, req `REQ`, test `TEST`, open_question `OQ`.
- origo uses semantic names.
- IDs ending in `_EXAMPLE` are placeholders in documentation and are never real objects.

## Attributes

- Common: `id`, `type`, `title`, `description?`, `status`, `source?`, `criticality?` (`low`, `medium` or `high`).
- `acceptance[]` of `{given, when, then}`, and `failure_cases[]`.
- Unknown keys are errors.

## Status and provenance

- Statuses: `draft`, `proposed_by_ai`, `approved`, `suspect`. Only a human sets `approved`.
- `source` holds the author's quote or a reference such as `origo_goal.md §4`.
- An object without `source` is AI-originated, and that stays visible after approval.
- `draft` requires `source`.

## open_question

- `status` is `open` or `resolved`; `resolved` requires `resolution`.
- Optional: `alternatives[]`, `rationale`, `affects[]`.
- Resolved questions are the decision records.

## Link table

| Field | Source types | Allowed targets | Cardinality |
|---|---|---|---|
| `parent` | feature | vision | 0..1 |
| `parent` | story | feature | 1 |
| `parent` | req | feature, story, req | 1 |
| `actor` | feature, story | role | 0..n |
| `uses_screen` | feature, story | screen | 0..n |
| `verifies` | test | req, story | 1..n |
| `affects` | open_question | any type | 0..n |
| `implemented_by` (not an ID link) | feature, story, req, test | `path[::symbol]` inside the project root, or a 7-40 character hex SHA | 0..n |

List-valued link fields also accept a single scalar.

## Example

```yaml
# spec/features/FEAT_THING_EXAMPLE.yaml
- id: FEAT_THING_EXAMPLE
  type: feature
  title: An example feature
  parent: VISION_ORIGO
  actor: [ROLE_AUTHOR]
  status: proposed_by_ai
  source: origo_goal.md §4 G1
  acceptance:
    - given: a precondition
      when: an action
      then: an observable result
- id: REQ_THING_EXAMPLE
  type: req
  title: One testable statement
  parent: FEAT_THING_EXAMPLE
  status: proposed_by_ai
  acceptance:
    - given: a precondition
      when: an action
      then: an observable result
  implemented_by: [src/origo/thing.py]   # added when the code lands
```

## How to check

Until `origo validate` exists, run `uv run pytest -q tests/test_spec_parses.py tests/test_model.py`. Once the PostToolUse validation hook exists, it runs `origo validate` after every spec edit and sends errors back to you.

Spec links: REQ_SPEC_LAYOUT, REQ_OBJECT_TYPES, REQ_ID_FORMAT, REQ_LINK_TYPES, REQ_STRICT_FIELDS, REQ_PROVENANCE, REQ_QUESTION_LIFECYCLE
